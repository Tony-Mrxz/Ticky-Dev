"""
Always-on wake-word ("Ticky ...") & hotkey push-to-command service.

Reuses DictationService's pre-warmed WhisperWorkerThread so zero duplicate Whisper
models are loaded into memory. Passive mode uses lightweight RMS energy gating with
a circular pre-roll buffer so CPU stays near 0% during silence and the initial
"Ticky" syllable is never clipped.
"""

from __future__ import annotations

import collections
import math
import random
import sys
import time
from typing import List, Optional

import numpy as np
from PySide6.QtCore import QObject, QTimer, Signal
from PySide6.QtMultimedia import QAudio, QAudioFormat, QAudioSource, QMediaDevices

from utils import config
from utils.dictation_service import (
    BAR_COUNT,
    DictationService,
    DictationState,
    MIC_PUMP_MS,
    SILENCE_RMS,
)
from utils.voice_command_parser import COMMAND_INITIAL_PROMPT, VoiceCommand, parse_voice_command


# RMS speech trigger threshold for passive wake-word listening.
# Higher than digital silence so room hum doesn't queue Whisper runs.
PASSIVE_SPEECH_RMS = 0.018
ACTIVE_SPEECH_RMS = 0.012
# Circular pre-roll duration so the start of "Ticky ..." is preserved
PREROLL_SECONDS = 0.45
# Silence gap after speech before flushing utterance to Whisper
SILENCE_FLUSH_S = 0.48
# Cap maximum passive utterance length so runaway noise doesn't buffer forever
MAX_UTTERANCE_S = 5.5
ACTIVE_IDLE_TIMEOUT_S = 4.0
COOLDOWN_AFTER_COMMAND_S = 0.65
# Adaptive gating: track the mic's quiet-level RMS and keep the effective speech
# threshold above it so room hum / HVAC / fan noise can't start a capture.
NOISE_FLOOR_ALPHA = 0.02
NOISE_FLOOR_MULTIPLIER = 4.0
NOISE_FLOOR_MARGIN = 0.006
# A single above-threshold 15ms window is usually a click or spike; require a few
# consecutive windows before treating it as speech onset.
SPEECH_ONSET_FRAMES = 3
# Suppress the same command firing repeatedly from a single hallucination burst.
COMMAND_DEDUPE_WINDOW_S = 3.0


class VoiceCommandService(QObject):
    """Coordinates background wake-word detection and hotkey voice commands."""

    command_recognized = Signal(object)      # VoiceCommand
    active_state_changed = Signal(str)       # 'idle' | 'listening' | 'transcribing'
    levels_updated = Signal(list)            # list[float] for HUD visualizer when active hotkey used
    wake_processing = Signal(bool)           # True while transcribing a wake-word utterance
    feedback_message = Signal(str)           # Status / unrecognized command feedback

    def __init__(self, dictation_service: DictationService, parent=None):
        super().__init__(parent)
        self._dictation = dictation_service
        self._worker = dictation_service.worker

        self._media_devices = QMediaDevices(self)
        self._audio_source: Optional[QAudioSource] = None
        self._audio_io = None
        self._wave_fmt: Optional[QAudioFormat] = None
        self._sample_rate = 16000

        self._session_id = 0
        self._active_mode = False        # True during push-to-command hotkey (Alt+V)
        self._passive_running = False
        self._external_mic_busy = False  # True while Dictation / AI Chat / Settings test uses mic
        self._in_flight_sessions = {}    # session_id -> require_wake_word (bool)
        self._last_command_ts = 0.0
        self._noise_floor = 0.0          # smoothed RMS during silence
        self._speech_frames = 0          # consecutive above-threshold pump windows
        self._last_emitted_key = None    # dedupe of emitted commands
        self._last_emitted_ts = 0.0

        # Speech segmentation buffers
        self._preroll: collections.deque[bytes] = collections.deque()
        self._preroll_bytes = 0
        self._pcm_buffer = bytearray()
        self._is_speaking = False
        self._saw_speech = False
        self._speech_start_ts = 0.0
        self._last_speech_ts = 0.0
        self._active_start_ts = 0.0
        self._current_level = 0.0

        # Visualizer smoothing for active hotkey mode
        self._bar_values: List[float] = [0.0] * BAR_COUNT
        self._bar_phases = [random.random() * math.tau for _ in range(BAR_COUNT)]

        self._pump_timer = QTimer(self)
        self._pump_timer.setInterval(MIC_PUMP_MS)
        self._pump_timer.timeout.connect(self._pump_audio)

        self._viz_timer = QTimer(self)
        self._viz_timer.setInterval(33)
        self._viz_timer.timeout.connect(self._tick_visualizer)

        self._resume_timer = QTimer(self)
        self._resume_timer.setSingleShot(True)
        self._resume_timer.timeout.connect(self._maybe_start_passive)

        # Wire shared worker & dictation arbitration
        self._worker.command_ready.connect(self._on_command_transcription_ready)
        self._dictation.state_changed.connect(self._on_dictation_state_changed)
        self._dictation.session_ended.connect(lambda _r: self._schedule_passive_resume(350))

        # Delay passive startup slightly so window init and Whisper warm-up settle cleanly
        QTimer.singleShot(1400, self.refresh_settings)

    @property
    def is_active_command(self) -> bool:
        return self._active_mode

    def set_external_mic_busy(self, busy: bool) -> None:
        """Pause passive wake-word capture when another Ticky module needs the microphone."""
        busy = bool(busy)
        if busy == self._external_mic_busy:
            return
        self._external_mic_busy = busy
        if busy:
            self._invalidate_in_flight()
            self._stop_stream()
        else:
            self._schedule_passive_resume(350)

    def refresh_settings(self) -> None:
        """Sync passive listener lifecycle with user config."""
        if sys.platform != "win32":
            return
        enabled = config.load_voice_commands_enabled(True)
        wake_enabled = config.load_voice_wake_word_enabled(True)
        if not enabled:
            self._invalidate_in_flight()
            self.cancel_active()
            self._stop_stream()
            return
        if wake_enabled and not self._active_mode and not self._external_mic_busy and not self._dictation.is_active:
            # Restart stream in case the preferred mic device changed in Settings
            self._stop_stream()
            self._maybe_start_passive()
        elif not wake_enabled and not self._active_mode:
            self._stop_stream()

    def toggle_active(self) -> None:
        """Hotkey entry point: toggle push-to-command listening."""
        if self._active_mode:
            self.cancel_active()
        else:
            self.start_active()

    def start_active(self) -> None:
        """Begin a foreground push-to-command listening session (Alt+V)."""
        if sys.platform != "win32":
            self.feedback_message.emit("Voice commands require Windows")
            return
        if not config.load_voice_commands_enabled(True):
            self.feedback_message.emit("Voice commands disabled in Settings")
            return
        if self._dictation.is_active or self._active_mode:
            return

        self._stop_stream()
        self._active_mode = True
        self._reset_capture_state()
        self._active_start_ts = time.monotonic()
        self._last_speech_ts = self._active_start_ts

        if not self._start_stream():
            self._active_mode = False
            self.active_state_changed.emit("idle")
            self.feedback_message.emit("Microphone unavailable")
            self._schedule_passive_resume(500)
            return

        self._viz_timer.start()
        self.active_state_changed.emit("listening")

    def cancel_active(self) -> None:
        """Abort push-to-command session."""
        if not self._active_mode:
            return
        self._invalidate_in_flight()
        self._active_mode = False
        self._viz_timer.stop()
        self._stop_stream()
        self._reset_capture_state()
        self.levels_updated.emit([0.0] * BAR_COUNT)
        self.active_state_changed.emit("idle")
        self._schedule_passive_resume(350)

    def shutdown(self) -> None:
        self._resume_timer.stop()
        self._viz_timer.stop()
        self._invalidate_in_flight()
        self._stop_stream()

    # ------------------------------------------------------------------
    # Stream Lifecycle & Audio Pump
    # ------------------------------------------------------------------
    def _invalidate_in_flight(self) -> None:
        """Discard queued transcription results so cancelled sessions can't fire commands."""
        if not self._in_flight_sessions:
            return
        self._in_flight_sessions.clear()
        self.wake_processing.emit(False)
        self.levels_updated.emit([0.0] * BAR_COUNT)

    def _on_dictation_state_changed(self, state: str) -> None:
        if state in (
            DictationState.STARTING.value,
            DictationState.LISTENING.value,
            DictationState.TRANSCRIBING.value,
            DictationState.STOPPING.value,
        ):
            self._invalidate_in_flight()
            self._active_mode = False
            self._viz_timer.stop()
            self._stop_stream()

    def _schedule_passive_resume(self, delay_ms: int = 350) -> None:
        self._resume_timer.start(delay_ms)

    def _maybe_start_passive(self) -> None:
        if sys.platform != "win32":
            return
        if self._active_mode or self._external_mic_busy or self._dictation.is_active:
            return
        if not config.load_voice_commands_enabled(True) or not config.load_voice_wake_word_enabled(True):
            return
        if self._audio_source is not None:
            return
        self._reset_capture_state()
        self._passive_running = self._start_stream()

    def _start_stream(self) -> bool:
        try:
            device = self._dictation._resolve_input_device()
            if device is None or device.isNull():
                return False
            fmt = DictationService._build_wave_format(device)
            self._sample_rate = fmt.sampleRate() or 16000
            if not self._worker.isRunning():
                self._worker.start()

            self._wave_fmt = fmt
            self._audio_source = QAudioSource(device, fmt, self)
            self._audio_io = self._audio_source.start()
            if self._audio_io is None:
                self._audio_source.deleteLater()
                self._audio_source = None
                return False

            self._pump_timer.start()
            return True
        except Exception:
            self._stop_stream()
            return False

    def _stop_stream(self) -> None:
        self._pump_timer.stop()
        self._passive_running = False
        if self._audio_source is not None:
            try:
                self._audio_source.stop()
            except Exception:
                pass
            self._audio_source.deleteLater()
            self._audio_source = None
        self._audio_io = None

    def _reset_capture_state(self) -> None:
        self._preroll.clear()
        self._preroll_bytes = 0
        self._pcm_buffer.clear()
        self._is_speaking = False
        self._saw_speech = False
        self._speech_start_ts = 0.0
        self._last_speech_ts = time.monotonic()
        self._current_level = 0.0
        self._noise_floor = 0.0
        self._speech_frames = 0

    def _push_preroll(self, data: bytes) -> None:
        max_bytes = int(self._sample_rate * 2 * PREROLL_SECONDS)
        self._preroll.append(data)
        self._preroll_bytes += len(data)
        while self._preroll and self._preroll_bytes > max_bytes:
            dropped = self._preroll.popleft()
            self._preroll_bytes -= len(dropped)

    @staticmethod
    def _raw_rms_16(data: bytes) -> float:
        n = len(data) // 2
        if n == 0:
            return 0.0
        arr = np.frombuffer(data[: n * 2], dtype=np.int16)
        step = max(1, n // 512)
        sub = arr[::step].astype(np.float32) / 32768.0
        return float(np.sqrt(np.mean(sub * sub)))

    def _pump_audio(self) -> None:
        io = self._audio_io
        if io is None:
            return
        src = self._audio_source
        if src is not None:
            try:
                if src.error().value != QAudio.Error.NoError.value and src.state().value != QAudio.State.ActiveState.value:
                    if self._active_mode:
                        self.cancel_active()
                    else:
                        self._stop_stream()
                        self._schedule_passive_resume(2000)
                    return
            except Exception:
                pass

        data = bytes(io.readAll())
        if not data:
            return

        if self._wave_fmt and self._wave_fmt.sampleFormat().value != QAudioFormat.SampleFormat.Int16.value:
            converted = DictationService._to_int16(data, self._wave_fmt)
            if converted is None:
                return
            data = converted

        rms = self._raw_rms_16(data)
        self._current_level = min(1.0, rms * 10.0)
        now = time.monotonic()

        base_threshold = ACTIVE_SPEECH_RMS if self._active_mode else PASSIVE_SPEECH_RMS
        threshold = max(base_threshold, self._noise_floor * NOISE_FLOOR_MULTIPLIER + NOISE_FLOOR_MARGIN)

        if rms >= threshold:
            self._speech_frames += 1
            if not self._is_speaking:
                # One loud pump window is usually a click/spike; wait for sustained speech.
                if self._speech_frames < SPEECH_ONSET_FRAMES:
                    self._push_preroll(data)
                    return
                # Don't trigger another passive capture right during cooldown
                if not self._active_mode and (now - self._last_command_ts) < COOLDOWN_AFTER_COMMAND_S:
                    self._push_preroll(data)
                    return
                self._is_speaking = True
                self._saw_speech = True
                self._speech_start_ts = now
                self._pcm_buffer.clear()
                for chunk in self._preroll:
                    self._pcm_buffer.extend(chunk)
                self._preroll.clear()
                self._preroll_bytes = 0
            self._pcm_buffer.extend(data)
            self._last_speech_ts = now

            if (now - self._speech_start_ts) >= MAX_UTTERANCE_S:
                self._flush_utterance()
        else:
            self._speech_frames = 0
            if not self._is_speaking:
                # Quiet frame: slowly learn the ambient noise floor for adaptive gating.
                self._noise_floor += (rms - self._noise_floor) * NOISE_FLOOR_ALPHA
            if self._is_speaking:
                self._pcm_buffer.extend(data)
                if (now - self._last_speech_ts) >= SILENCE_FLUSH_S:
                    self._flush_utterance()
            else:
                self._push_preroll(data)
                if self._active_mode and (now - self._active_start_ts) >= ACTIVE_IDLE_TIMEOUT_S:
                    self.cancel_active()

    def _flush_utterance(self) -> None:
        raw_pcm = bytes(self._pcm_buffer)
        self._pcm_buffer.clear()
        self._is_speaking = False
        was_active = self._active_mode

        min_bytes = int(self._sample_rate * 2 * 0.32)
        if len(raw_pcm) < min_bytes:
            if was_active:
                self.cancel_active()
            return

        # Convert int16 PCM at self._sample_rate -> float32 @ 16kHz
        audio_f32 = self._dictation._pcm_to_float32_16k_from_rate(raw_pcm, self._sample_rate) \
            if hasattr(self._dictation, "_pcm_to_float32_16k_from_rate") else self._to_f32_16k(raw_pcm)
        if len(audio_f32) < int(16000 * 0.30):
            if was_active:
                self.cancel_active()
            return

        self._session_id += 1
        sid = self._session_id
        self._in_flight_sessions[sid] = not was_active  # require_wake_word

        if was_active:
            # Stop capturing while transcribing active command
            self._viz_timer.stop()
            self._stop_stream()
            self._active_mode = False
            self.active_state_changed.emit("transcribing")
        else:
            self.wake_processing.emit(True)

        self._worker.enqueue(audio_f32, sid, kind="command", initial_prompt=COMMAND_INITIAL_PROMPT)

    def _to_f32_16k(self, raw_pcm: bytes) -> np.ndarray:
        n = len(raw_pcm) // 2
        if n == 0:
            return np.array([], dtype=np.float32)
        samples = np.frombuffer(raw_pcm[: n * 2], dtype=np.int16).astype(np.float32) / 32768.0
        sr = self._sample_rate or 16000
        if sr != 16000 and len(samples) > 0:
            orig_len = len(samples)
            target_len = int(orig_len * 16000 / sr)
            if target_len > 0:
                samples = np.interp(
                    np.linspace(0, orig_len, target_len, endpoint=False),
                    np.arange(orig_len),
                    samples,
                ).astype(np.float32)
        return samples

    def _on_command_transcription_ready(self, text: str, session_id: int) -> None:
        if session_id not in self._in_flight_sessions:
            return
        require_wake = self._in_flight_sessions.pop(session_id)

        if require_wake:
            self.wake_processing.emit(False)
        else:
            self.levels_updated.emit([0.0] * BAR_COUNT)
            self.active_state_changed.emit("idle")
            self._schedule_passive_resume(350)

        cleaned = (text or "").strip()
        if not cleaned:
            if not require_wake:
                self.feedback_message.emit("Didn't catch a command")
            return

        cmd: Optional[VoiceCommand] = parse_voice_command(cleaned, require_wake_word=require_wake)
        if cmd is not None:
            now = time.monotonic()
            key = (cmd.action, repr(sorted(cmd.params.items(), key=lambda kv: str(kv[0]))))
            if key == self._last_emitted_key and (now - self._last_emitted_ts) < COMMAND_DEDUPE_WINDOW_S:
                return
            self._last_emitted_key = key
            self._last_emitted_ts = now
            self._last_command_ts = now
            self.command_recognized.emit(cmd)
        elif not require_wake:
            self.feedback_message.emit(f"Unknown: {cleaned[:32]}")

    def _tick_visualizer(self) -> None:
        if not self._active_mode:
            return
        level = self._current_level
        t = time.monotonic()
        for i in range(BAR_COUNT):
            phase = self._bar_phases[i]
            center_weight = 1.0 - abs((i / max(1, BAR_COUNT - 1)) - 0.5) * 1.2
            wave = 0.55 + 0.45 * math.sin(t * (3.2 + i * 0.17) + phase)
            noise = 0.85 + 0.15 * math.sin(t * 7.0 + phase * 2.1)
            base = 0.04 + 0.08 * wave
            target = base + (level ** 0.85) * wave * noise * max(0.25, center_weight)
            self._bar_values[i] += (target - self._bar_values[i]) * 0.35
        self.levels_updated.emit(list(self._bar_values))
