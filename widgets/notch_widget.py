# widgets/notch_widget.py
"""
Plain Apple Mac-style Notch Widget for Ticky.
Anchored at the top center of the screen.
When idle: Displays cute, large theme-colored square eyes that follow mouse movements.
If mouse is idle for 3 seconds, eyes look straight ahead normally.
When hovered: As the notch smoothly expands, the eyes fade out, and once expanded,
the current time is displayed. When unhovered, reverses smoothly back to eyes.
"""

import os
import sys
import time
import random
import math
from PySide6.QtCore import Qt, QPoint, QPointF, QRect, QRectF, QPropertyAnimation, QEasingCurve, QTimer, QDateTime, QByteArray, Property, Signal, QUrl, QEvent
from PySide6.QtWidgets import QWidget, QApplication, QMenu, QLineEdit, QTextEdit
from PySide6.QtGui import QPainter, QColor, QPen, QBrush, QFont, QPainterPath, QCursor, QFontMetrics, QFontMetricsF, QTextCursor, QPixmap, QFontDatabase, QLinearGradient
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkRequest

from styles import theme
from utils import config
from widgets.task_card import get_task_color, FOCUS_SVG, STOP_SVG
from widgets.toolbar import PLAY_SVG, RESTART_SVG, STOP_SVG as TOOLBAR_STOP_SVG
from widgets.notch_sub_pill import NotchSubPill
from widgets.notch_ai_chat import NotchMiniAIChat
from widgets.notch_reminder import NotchReminderWidget
from widgets.notch_app_search import NotchAppSearchWidget
from widgets.notch_weather import (
    NotchWeatherWidget,
    WEATHER_NOTCH_WIDTH,
    WEATHER_NOTCH_HEIGHT,
)
from widgets.notch_hardware import (
    NotchHardwareWidget,
    HARDWARE_NOTCH_WIDTH,
    HARDWARE_NOTCH_HEIGHT,
    HARDWARE_NOTCH_COMPACT_HEIGHT,
)
from widgets.notch_calendar import (
    NotchCalendarWidget,
    NOTCH_WIDTH as CALENDAR_NOTCH_WIDTH,
    PANEL_W as CALENDAR_PANEL_W,
    NOTCH_PADDING_X as CALENDAR_PADDING_X,
    NOTCH_PADDING_Y as CALENDAR_PADDING_Y,
    CALENDAR_UNHOVER_TIMEOUT_MS,
)
from widgets.notch_dashboard import (
    NotchDashboardWidget,
    NOTCH_WIDTH as DASHBOARD_NOTCH_WIDTH,
    NOTCH_HEIGHT as DASHBOARD_NOTCH_HEIGHT,
    PANEL_W as DASHBOARD_PANEL_W,
    PANEL_H as DASHBOARD_PANEL_H,
    NOTCH_PADDING_X as DASHBOARD_PADDING_X,
    HEADER_ROW_H as DASHBOARD_HEADER_ROW_H,
    SCREEN_APP_ROWS as DASHBOARD_APP_ROWS,
)
from utils.dictation_service import DictationService, DictationState
from utils.voice_command_service import VoiceCommandService
from utils.device_monitor import DeviceNotificationMonitor
from utils.system_controls import VolumeKeyHookService
from utils.agent_bridge_service import AgentBridgeService
from utils.game_mode import GameModeMonitor, set_click_through
from utils.ticky_drop_service import TickyDropService
from widgets.notch_agent_alert import (
    NotchAgentAlertWidget,
    AGENT_ALERT_PADDING_X,
    AGENT_ALERT_PADDING_Y,
    preferred_alert_dimensions,
)
from widgets.notch_brightness import (
    NotchBrightnessWidget,
    SUN_SVG as BRIGHTNESS_SVG,
    BRIGHTNESS_NOTCH_WIDTH,
    BRIGHTNESS_NOTCH_HEIGHT,
    BRIGHTNESS_PADDING_X,
    BRIGHTNESS_PADDING_Y,
)
from widgets.notch_drop import (
    NotchDropWidget,
    DROP_NOTCH_WIDTH,
    DROP_NOTCH_HEIGHT,
    DROP_PADDING_X,
    DROP_PADDING_Y,
)
from utils import text_inject
from utils import bucket_service
from widgets.notch_bucket import (
    NotchBucketWidget,
    NOTCH_WIDTH as BUCKET_NOTCH_WIDTH,
    NOTCH_HEIGHT as BUCKET_NOTCH_HEIGHT,
    PANEL_W as BUCKET_PANEL_W,
    NOTCH_PADDING_X as BUCKET_PADDING_X,
    NOTCH_PADDING_Y as BUCKET_PADDING_Y,
    BUCKET_UNHOVER_TIMEOUT_MS,
)
from utils.screen_time import ScreenTimeService
from utils.lyrics_service import (
    LyricsService, find_lyric_window, has_non_latin_script,
    has_indic_script, transliterate_to_roman,
)
from utils.web_search import open_url
from utils.version import APP_VERSION

MEDIA_PREV_SVG = """<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" fill="COLOR_PLACEHOLDER" viewBox="0 0 24 24">
<path d="M17.46 6.11a1 1 0 0 0-1.04.08l-7 5c-.26.19-.42.49-.42.81s.16.63.42.81l7 5c.17.12.38.19.58.19.16 0 .31-.04.46-.11.33-.17.54-.51.54-.89V7c0-.37-.21-.72-.54-.89M6 6h2v12H6z"></path>
</svg>"""
MEDIA_PLAY_SVG = """<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" fill="COLOR_PLACEHOLDER" viewBox="0 0 24 24">
<path d="M6.51 18.87c.15.09.32.13.49.13s.36-.05.51-.14l10-6c.3-.18.49-.51.49-.86s-.18-.68-.49-.86l-10-6a.99.99 0 0 0-1.01-.01c-.31.18-.51.51-.51.87v12c0 .36.19.69.51.87Z"></path>
</svg>"""
MEDIA_PAUSE_SVG = """<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" fill="COLOR_PLACEHOLDER" viewBox="0 0 24 24">
<rect width="5" height="12" x="6" y="6" rx="1" ry="1"></rect><rect width="5" height="12" x="13" y="6" rx="1" ry="1"></rect>
</svg>"""
MEDIA_NEXT_SVG = """<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" fill="COLOR_PLACEHOLDER" viewBox="0 0 24 24">
<path d="m14.58 11.19-7-5c-.31-.22-.71-.25-1.04-.08S6 6.62 6 7v10c0 .37.21.72.54.89.14.07.3.11.46.11.21 0 .41-.06.58-.19l7-5c.26-.19.42-.49.42-.81s-.16-.63-.42-.81M16 6h2v12h-2z"></path>
</svg>"""
MEDIA_LYRICS_SVG = """<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" fill="COLOR_PLACEHOLDER" viewBox="0 0 24 24">
<path d="M20 4H4c-1.1 0-2 .9-2 2v12c0 1.1.9 2 2 2h16c1.1 0 2-.9 2-2V6c0-1.1-.9-2-2-2M4 18V6h16v12z"></path><path d="M6 10h3v2H6z"></path><path d="M11 10h7v2h-7z"></path><path d="M15 14h3v2h-3z"></path><path d="M6 14h7v2H6z"></path>
</svg>"""

BUCKET_SVG = """<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" fill="COLOR_PLACEHOLDER" viewBox="0 0 24 24">
<path d="M20 3H4c-1.1 0-2 .9-2 2v3c0 1.1.9 2 2 2v10c0 1.1.9 2 2 2h12c1.1 0 2-.9 2-2V10c1.1 0 2-.9 2-2V5c0-1.1-.9-2-2-2m-2 17H6V10h12zm1-12H4V5h16v3z"></path><path d="M9 12h6v2H9z"></path>
</svg>"""

SCREEN_CAPTURE_SVG = """<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" fill="COLOR_PLACEHOLDER" viewBox="0 0 24 24">
<path d="M5 5h4V3H5c-1.1 0-2 .9-2 2v4h2z"></path><path d="M19 3h-4v2h4v4h2V5c0-1.1-.9-2-2-2"></path><path d="M19 19h-4v2h4c1.1 0 2-.9 2-2v-4h-2z"></path><path d="M5 21h4v-2H5v-4H3v4c0 1.1.9 2 2 2"></path><path d="M17 12c0-2.76-2.24-5-5-5s-5 2.24-5 5 2.24 5 5 5 5-2.24 5-5m-5 3c-1.65 0-3-1.35-3-3s1.35-3 3-3 3 1.35 3 3-1.35 3-3 3"></path>
</svg>"""

GAME_MODE_SVG = """<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" fill="COLOR_PLACEHOLDER" viewBox="0 0 24 24">
<path d="M15 12.5a1 1 0 1 0 0 2 1 1 0 1 0 0-2z"></path><path d="M17 9.5a1 1 0 1 0 0 2 1 1 0 1 0 0-2z"></path><path d="M10 9H8v2H6v2h2v2h2v-2h2v-2h-2z"></path><path d="M15 5H9c-3.86 0-7 3.14-7 7s3.14 7 7 7h6c3.86 0 7-3.14 7-7s-3.14-7-7-7Zm0 12H9c-2.76 0-5-2.24-5-5s2.24-5 5-5h6c2.76 0 5 2.24 5 5s-2.24 5-5 5Z"></path>
</svg>"""

TICKY_DROP_SVG = """<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" fill="COLOR_PLACEHOLDER" viewBox="0 0 24 24">
<path d="M18.5 10.13C18.44 6.74 15.66 4 12.25 4 9.22 4 6.68 6.17 6.13 9.08A5.005 5.005 0 0 0 2 14c0 2.76 2.24 5 5 5v-2c-1.65 0-3-1.35-3-3s1.31-2.97 2.94-3h1.04l.05-.95C8.14 7.78 9.99 6 12.26 6s4.25 1.91 4.25 4.25c0 .19-.03.37-.07.61l-.17 1.17 1.18-.02h.11c1.35.02 2.44 1.13 2.44 2.49S18.88 17 17.5 17H17v2h.5c2.48 0 4.5-2.02 4.5-4.5 0-2.12-1.47-3.9-3.5-4.37"></path><path d="M13 19v-4h2.38c.43 0 .66-.51.37-.83L12 10l-3.75 4.17c-.29.32-.06.83.37.83H11v4z"></path>
</svg>"""

TICK_SVG = """<svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" fill="COLOR_PLACEHOLDER" viewBox="0 0 24 24">
<path d="m10 15.586-3.293-3.293-1.414 1.414L10 18.414l9.707-9.707-1.414-1.414z"></path>
</svg>"""

CROSS_SVG = """<svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" fill="COLOR_PLACEHOLDER" viewBox="0 0 24 24">
<path d="m16.192 6.344-4.243 4.242-4.242-4.242-1.414 1.414L10.535 12l-4.242 4.242 1.414 1.414 4.242-4.242 4.243 4.242 1.414-1.414L13.364 12l4.242-4.242z"></path>
</svg>"""

DICTATION_CROSS_SVG = """<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" fill="COLOR_PLACEHOLDER" viewBox="0 0 24 24">
<path d="m7.76 14.83-2.83 2.83 1.41 1.41 2.83-2.83 2.12-2.12.71-.71.71.71 1.41 1.42 3.54 3.53 1.41-1.41-3.53-3.54-1.42-1.41-.71-.71 5.66-5.66-1.41-1.41L12 10.59 6.34 4.93 4.93 6.34 10.59 12l-.71.71z"></path>
</svg>"""

DICTATION_MIC_SVG = """<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" fill="COLOR_PLACEHOLDER" viewBox="0 0 24 24">
<path d="M12 20c-4.41 0-8-3.59-8-8H2c0 5.51 4.49 10 10 10s10-4.49 10-10h-2c0 4.41-3.59 8-8 8"></path><path d="M12 2C8.69 2 6 4.69 6 8v4c0 3.31 2.69 6 6 6s6-2.69 6-6V8c0-3.31-2.69-6-6-6m4 10c0 2.21-1.79 4-4 4s-4-1.79-4-4V8c0-2.21 1.79-4 4-4s4 1.79 4 4z"></path>
</svg>"""

NOTE_DELETE_SVG = """<svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" fill="COLOR_PLACEHOLDER" viewBox="0 0 24 24">
<path d="M17 6V4c0-1.1-.9-2-2-2H9c-1.1 0-2 .9-2 2v2H2v2h2v12c0 1.1.9 2 2 2h12c1.1 0 2-.9 2-2V8h2V6zM9 4h6v2H9zM6 20V8h12v12z"></path>
<path d="M9 10h2v8H9zm4 0h2v8h-2z"></path>
</svg>"""

NOTE_COPY_SVG = """<svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" fill="COLOR_PLACEHOLDER" viewBox="0 0 24 24">
<path d="M20 2H10c-1.1 0-2 .9-2 2v10c0 1.1.9 2 2 2h10c1.1 0 2-.9 2-2V4c0-1.1-.9-2-2-2m0 12H10V4h10z"></path>
<path d="M14 20H4V10h2V8H4c-1.1 0-2 .9-2 2v10c0 1.1.9 2 2 2h10c1.1 0 2-.9 2-2v-2h-2z"></path>
</svg>"""

NOTCH_NOTES_SVG = """<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" fill="COLOR_PLACEHOLDER" viewBox="0 0 24 24">
<path d="M19 3H5c-1.1 0-2 .9-2 2v14c0 1.1.9 2 2 2h8c.13 0 .26-.03.38-.08s.23-.12.33-.22l7-7c.09-.09.15-.19.2-.29l.03-.09c.03-.08.05-.17.05-.26 0-.02.01-.04.01-.06V5c0-1.1-.9-2-2-2M5 5h14v7h-6c-.55 0-1 .45-1 1v6H5z"></path>
</svg>"""

REMINDER_ALERT_BELL_SVG = """<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" fill="COLOR_PLACEHOLDER" viewBox="0 0 24 24">
<path d="M19 12.59V10c0-3.22-2.18-5.93-5.14-6.74C13.57 2.52 12.85 2 12 2s-1.56.52-1.86 1.26C7.18 4.08 5 6.79 5 10v2.59L3.29 14.3a1 1 0 0 0-.29.71v2c0 .55.45 1 1 1h16c.55 0 1-.45 1-1v-2c0-.27-.11-.52-.29-.71zM19 16H5v-.59l1.71-1.71a1 1 0 0 0 .29-.71v-3c0-2.76 2.24-5 5-5s5 2.24 5 5v3c0 .27.11.52.29.71L19 15.41zM5.64 3.3 4.23 1.89A10.9 10.9 0 0 0 1 9.67h2c0-2.4.94-4.66 2.64-6.36Zm12.72 0C20.06 5 21 7.26 21 9.66h2c0-2.94-1.14-5.7-3.22-7.78l-1.41 1.41ZM12 22c1.31 0 2.41-.83 2.82-2H9.18c.41 1.17 1.51 2 2.82 2"></path>
</svg>"""

UPDATE_ALERT_DOWNLOAD_SVG = """<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" fill="COLOR_PLACEHOLDER" viewBox="0 0 24 24">
<path d="M11 3h2v8h3l-4 4.5L8 11h3z"></path><path d="M4 17.5h16V20H4z"></path>
</svg>"""

# Windows API for system-wide zero-latency keystroke detection
try:
    import ctypes
    user32 = ctypes.windll.user32
except Exception:
    user32 = None

# Keys that produce text characters: Letters, Digits, Numpad digits, Punctuation/Symbols, Space, Backspace
# Excludes Enter, Up/Down/Left/Right arrows, Tab, Esc, Ctrl, Alt, Win, Function keys, etc.
LETTERS = list(range(0x41, 0x5B))          # A-Z (0x41 - 0x5A)
DIGITS = list(range(0x30, 0x3A))           # 0-9 (0x30 - 0x39)
NUMPAD_DIGITS = list(range(0x60, 0x6A))    # Numpad 0-9 (0x60 - 0x69)
NUMPAD_OPERATORS = [0x6A, 0x6B, 0x6D, 0x6E, 0x6F]  # * + - . /
OEM_SYMBOLS = (
    list(range(0xBA, 0xC1))                # ;=,-./`
    + list(range(0xDB, 0xDF))              # [\]'
)
SPACE_KEY = 0x20
BACKSPACE_KEY = 0x08

TYPING_KEYS = tuple(
    LETTERS
    + DIGITS
    + NUMPAD_DIGITS
    + NUMPAD_OPERATORS
    + OEM_SYMBOLS
    + [SPACE_KEY, BACKSPACE_KEY]
)


class TaskInputLineEdit(QLineEdit):
    """Clean borderless line edit for inline task creation in notch."""
    escape_pressed = Signal()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.escape_pressed.emit()
            return
        super().keyPressEvent(event)


class NoteInputTextEdit(QTextEdit):
    """Clean borderless multiline text edit for inline note creation in notch."""
    save_pressed = Signal()
    escape_pressed = Signal()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.escape_pressed.emit()
            return
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
                self.save_pressed.emit()
                return
        super().keyPressEvent(event)


class NotchWidget(QWidget):
    """
    Plain Apple Mac-style Notch Widget with interactive cute square eyes.
    Eyes track mouse cursor in real-time, reset to looking straight after 3s idle.
    When typing letters, numbers, or symbols, displays the active typed text (up to 6 chars).
    When typing stops, immediately restores the cute square eyes.
    On hover, expands smoothly to display: Time | [+] Add Button | [ ] Random Task.
    """

    update_now_requested = Signal()
    gaming_mode_changed = Signal(bool)

    def __init__(self, main_window=None):
        super().__init__()
        self.main_window = main_window

        # Geometry dimensions
        self.idle_w = 120
        self.idle_h = 32
        self.hover_w = 320
        self.hover_h = 64

        # State 2 Multi-page navigation (0: Normal Tasks/Time, 1: Weather, 2: System Stats)
        self.notch_page = 0
        self.page_dot_rects = []

        self._is_hovered = False
        self.anim = None

        # Eye tracking state
        self.pupil_x = 0.0
        self.pupil_y = 0.0
        self.last_mouse_pos = QCursor.pos()
        self.last_mouse_move_time = time.time()

        # Blinking animation state
        self.is_blinking = False
        self.blink_progress = 0.0
        self.blink_direction = 1

        # Live typed text state (max 6 characters, only letters, numbers, symbols)
        self.is_typing = False
        self.typed_text = ""
        self.last_key_time = 0.0
        self.last_repeat_time = 0.0
        self.key_states = {}
        self.key_down_time = {}

        # Silky smooth typing animation states
        self.typing_blend = 0.0        # 0.0 = eyes, 1.0 = typed text (smooth crossfade)
        self.scroll_x = 0.0            # Smooth horizontal ribbon scrolling
        self.smooth_cursor_x = 80.0    # Smooth gliding caret interpolation

        # Expanded state: Time+Date, Add Button, Task Card & Focus interaction
        self.current_random_task = None
        self.hover_add_btn = False
        self.hover_card = False
        self.hover_cb = False
        self.hover_play = False
        self.hover_time_box = False
        self.hover_bucket_btn = False
        self.hover_game_btn = False
        self.hover_brightness_btn = False
        self.hover_capture_btn = False
        self.hover_drop_btn = False
        self.is_active_focus = False
        self.task_completed_anim = False

        self.time_box_rect = QRect()
        self.add_btn_rect = QRect()
        self.bucket_btn_rect = QRect()
        self.game_btn_rect = QRect()
        self.brightness_btn_rect = QRect()
        self.capture_btn_rect = QRect()
        self.drop_btn_rect = QRect()
        self._capture_overlay = None
        self.task_card_rect = QRect()
        self.task_cb_rect = QRect()
        self.task_play_rect = QRect()

        # Add button capsule and task creation states
        self.add_expanded = False
        self._add_expand_progress = 0.0
        self.is_creating_task = False
        self.hover_sub_task = False
        self.hover_sub_note = False
        self.hover_sub_reminder = False
        self.sub_task_rect = QRect()
        self.sub_note_rect = QRect()
        self.sub_reminder_rect = QRect()
        self.add_toggle_rect = QRect()

        # Tasks list expanded state (clicking task card in notch expands to show all tasks)
        self.tasks_in_notch = False
        self.notch_task_scroll = 0.0        # pixel offset into the tasks list
        self.notch_task_rects = []           # list of (QRect, idx, task_text)
        self.notch_task_cb_rects = []        # list of (QRect, idx, task_text) for checkboxes only
        self.notch_task_play_rects = []      # list of (QRect, idx, task_text) for play buttons
        self.hovered_task_idx = None
        self.hovered_task_cb_idx = None
        self.hovered_task_play_idx = None

        # Mini AI chat in notch
        self.ai_chat_in_notch = False
        self.voice_answer_in_notch = False
        self.ai_is_thinking = False
        self.ai_is_listening = False
        self.notch_ai_close_rect = QRect()
        self.notch_ai_task_cb_rect = QRect()
        self.hover_ai_close = False
        self.hover_ai_task_cb = False
        self._ai_thinking_wander_dir = -1.0

        # Media player in notch
        self.media_in_notch = False
        self.media_manager = None
        self._active_media_workers = []
        self.media_title = "Not Playing"
        self.media_artist = "Windows Media"
        self.media_album = ""
        self.media_is_playing = False
        self.media_progress_ms = 0
        self.media_duration_ms = 0
        self.media_can_prev = True
        self.media_can_next = True
        self.media_can_play = True
        self.media_album_pixmap = None
        self.media_current_track_id = None
        self.hover_media_prev = False
        self.hover_media_play = False
        self.hover_media_next = False
        self.hover_media_lyrics = False
        self.hover_media_art = False
        self.hover_media_script = False
        self.hover_media_close = False
        self.media_prev_rect = QRect()
        self.media_play_rect = QRect()
        self.media_next_rect = QRect()
        self.media_lyrics_rect = QRect()
        self.media_art_rect = QRect()
        self.media_script_rect = QRect()
        self.media_close_rect = QRect()
        self.media_block_rect = QRect()
        self._media_row_left_x = 0.0
        self.media_suspended = False
        self.media_lyrics_active = False
        self.media_lyrics_romanize = True  # Spotify-style Tenglish/Romanized lyrics by default
        self._media_last_tick_ts = 0.0
        self._lyrics_track_key = ""
        self._lyrics_loading = False
        self._lyrics_data = None
        self.lyrics_service = LyricsService(self)
        self.lyrics_service.lyrics_loaded.connect(self._on_lyrics_loaded)

        # Smooth vertical glide & crossfade animation when lyric line changes
        self._lyrics_slide_progress = 1.0
        self._lyrics_anim_last_idx = None
        self._lyrics_anim_last_key = ""
        self._lyrics_anim_dir = 1
        self._lyrics_out_top_line = ""
        self._lyrics_slide_anim = QPropertyAnimation(self, b"lyrics_slide_progress", self)
        self._lyrics_slide_anim.setDuration(280)
        self._lyrics_slide_anim.setEasingCurve(QEasingCurve.Type.OutCubic)

        self.media_poll_timer = QTimer(self)
        self.media_poll_timer.setInterval(2500)
        self.media_poll_timer.timeout.connect(self.poll_notch_media)

        self.media_timeline_timer = QTimer(self)
        self.media_timeline_timer.setInterval(1000)
        self.media_timeline_timer.timeout.connect(self._on_notch_media_timeline_tick)

        self.media_network_manager = QNetworkAccessManager(self)
        self.media_network_manager.finished.connect(self._on_notch_media_image_downloaded)

        # System-wide smart voice dictation in notch
        self.dictation_in_notch = False
        self.dictation_levels = []
        self.dictation_partial = ""
        self.dictation_cancel_rect = QRect()
        self.hover_dictation_cancel = False
        self.dictation_service = DictationService(self)
        self.dictation_service.state_changed.connect(self._on_dictation_state_changed)
        self.dictation_service.levels_updated.connect(self._on_dictation_levels)
        self.dictation_service.partial_updated.connect(self._on_dictation_partial)
        self.dictation_service.error_occurred.connect(self._on_dictation_error)
        self.dictation_service.session_ended.connect(self._on_dictation_session_ended)

        # Voice dictation silence abort timer (reverts to ground state if no input for a few seconds)
        self.dictation_abort_timer = QTimer(self)
        self.dictation_abort_timer.setSingleShot(True)
        self.dictation_abort_timer.setInterval(3500)
        self.dictation_abort_timer.timeout.connect(self._on_dictation_timeout_abort)

        # Voice commands ("Ticky ..." wake-word & push-to-command hotkey)
        self.voice_command_in_notch = False
        self._voice_wake_processing = False
        self._voice_restore_snapshot = None
        self._voice_auto_return_active = False
        self._voice_auto_return_timer = QTimer(self)
        self._voice_auto_return_timer.setSingleShot(True)
        self._voice_auto_return_timer.timeout.connect(self._on_voice_auto_return_timeout)

        self.voice_command_service = VoiceCommandService(self.dictation_service, parent=self)
        self.voice_command_service.command_recognized.connect(self.execute_voice_command)
        self.voice_command_service.active_state_changed.connect(self._on_voice_cmd_state_changed)
        self.voice_command_service.levels_updated.connect(self._on_voice_cmd_levels)
        self.voice_command_service.wake_processing.connect(self._on_voice_wake_processing)
        self.voice_command_service.feedback_message.connect(self._on_voice_cmd_feedback)

        # Bluetooth & Charger notification toasts
        self.status_toast_active = False
        self.status_toast_data = None
        self.status_toast_val = 0.0
        self._status_toast_snapshot = None
        self.status_toast_restore_timer = QTimer(self)
        self.status_toast_restore_timer.setSingleShot(True)
        self.status_toast_restore_timer.timeout.connect(self.end_status_toast)

        self.device_monitor = DeviceNotificationMonitor(poll_interval_s=1.2, parent=self)
        self.device_monitor.bluetooth_connected.connect(self._on_bluetooth_connected)
        self.device_monitor.bluetooth_updated.connect(self._on_bluetooth_battery_updated)
        self.device_monitor.charger_connected.connect(self._on_charger_connected)
        if sys.platform == "win32":
            QTimer.singleShot(1600, self.device_monitor.start)

        # Volume key hook: replace default Windows volume flyout with Notch OSD
        self.volume_hook_service = VolumeKeyHookService(
            enabled=config.load_volume_hud_enabled(True),
            parent=self,
        )
        self.volume_hook_service.volume_changed.connect(self._on_system_volume_changed)
        if sys.platform == "win32":
            QTimer.singleShot(900, self.volume_hook_service.start)

        # Idle typing echo preference & Gaming Mode state
        self.idle_typing_echo_enabled = config.load_idle_typing_echo_enabled(True)
        self.gaming_mode_manual = config.load_gaming_mode_enabled(False)
        self.gaming_mode_auto_active = False
        self.gaming_mode_active = False
        self._pre_game_snapshot = None
        self._gaming_hud_worker = None
        self.gaming_hud_stats = {"cpu": "--", "gpu": "--", "ram": "--"}

        self.game_mode_monitor = GameModeMonitor(poll_interval_s=1.5, parent=self)
        self.game_mode_monitor.fullscreen_changed.connect(self._on_fullscreen_game_changed)
        if sys.platform == "win32":
            QTimer.singleShot(2200, self.game_mode_monitor.start)
        if self.gaming_mode_manual:
            QTimer.singleShot(700, self.refresh_gaming_mode_state)

        self.add_expand_anim = QPropertyAnimation(self, b"add_expand_progress", self)
        self.add_expand_anim.setDuration(220)
        self.add_expand_anim.setEasingCurve(QEasingCurve.Type.OutCubic)

        # Tick-off animation for a row in the expanded tasks list
        self.completing_task_text = None
        self._complete_row_progress = 0.0
        self.complete_row_anim = QPropertyAnimation(self, b"complete_row_progress", self)
        self.complete_row_anim.setDuration(320)
        self.complete_row_anim.setStartValue(0.0)
        self.complete_row_anim.setEndValue(1.0)
        self.complete_row_anim.setEasingCurve(QEasingCurve.Type.OutCubic)

        # Unhover 5-second grace period timer after clicking Add button
        self.unhover_collapse_timer = QTimer(self)
        self.unhover_collapse_timer.setSingleShot(True)
        self.unhover_collapse_timer.setInterval(5000)
        self.unhover_collapse_timer.timeout.connect(self._on_unhover_timeout)

        # Sub-pill (secondary state showing Toolbar buttons below hovered notch after 0.5s)
        self.sub_pill = NotchSubPill(self)
        self.sub_pill_hover_timer = QTimer(self)
        self.sub_pill_hover_timer.setSingleShot(True)
        self.sub_pill_hover_timer.setInterval(500)   # 0.5s hover delay
        self.sub_pill_hover_timer.timeout.connect(self._on_sub_pill_hover_trigger)

        self.sub_pill_leave_timer = QTimer(self)
        self.sub_pill_leave_timer.setSingleShot(True)
        self.sub_pill_leave_timer.setInterval(450)   # 450ms grace period between notch and sub-pill
        self.sub_pill_leave_timer.timeout.connect(self._on_sub_pill_leave_timeout)

        # Notch Timer State (Stopwatch / Focus timer in the notch)
        self.timer_in_notch = False
        self.timer_is_running = False
        self.timer_ms = 0
        self.timer_task_title = None
        self.timer_time_peek_active = False
        self.timer_hover_play = False
        self.timer_hover_restart = False
        self.timer_play_rect = QRect()
        self.timer_restart_rect = QRect()
        self.timer_display_rect = QRect()
        self.timer_card_rect = QRect()

        self.notch_stopwatch_timer = QTimer(self)
        self.notch_stopwatch_timer.setInterval(1000)
        self.notch_stopwatch_timer.timeout.connect(self._on_notch_stopwatch_tick)

        self.timer_peek_scheduler = QTimer(self)
        self.timer_peek_scheduler.timeout.connect(self._on_timer_time_peek_trigger)

        self.timer_peek_restore_timer = QTimer(self)
        self.timer_peek_restore_timer.setSingleShot(True)
        self.timer_peek_restore_timer.setInterval(3500)
        self.timer_peek_restore_timer.timeout.connect(self._on_timer_time_peek_end)

        self.timer_stopped_collapse_timer = QTimer(self)
        self.timer_stopped_collapse_timer.setSingleShot(True)
        self.timer_stopped_collapse_timer.timeout.connect(self._on_timer_stopped_collapse_timeout)
        self._cursor_outside_start_time = None

        # Embedded QLineEdit for task creation in the extended notch area
        self.task_input_edit = TaskInputLineEdit(self)
        self.task_input_edit.setPlaceholderText("What needs to be done?")
        self.task_input_edit.returnPressed.connect(self.submit_notch_task)
        self.task_input_edit.escape_pressed.connect(self.cancel_notch_task)
        font_family = config.load_font_family("DM Sans")
        self.task_input_edit.setStyleSheet(f"""
            QLineEdit {{
                color: {theme.TEXT_PRIMARY};
                font-family: '{font_family}', 'Segoe UI', sans-serif;
                font-size: 13px;
                font-weight: 500;
                background: transparent;
                border: none;
                padding: 0px;
                selection-background-color: {theme.ACCENT_COLOR};
            }}
        """)
        self.task_input_edit.hide()

        # Note creation & editing state & embedded QTextEdit in notch
        self.is_creating_note = False
        self.editing_note_index = None
        self.hover_note_tick = False
        self.hover_note_cross = False
        self.hover_note_delete = False
        self.note_tick_rect = QRect()
        self.note_cross_rect = QRect()
        self.note_delete_rect = QRect()
        self.note_input_edit = NoteInputTextEdit(self)
        self.note_input_edit.setPlaceholderText("Write your note here... (Ctrl+Enter to save)")
        self.note_input_edit.save_pressed.connect(self.submit_notch_note)
        self.note_input_edit.escape_pressed.connect(self.cancel_notch_note)
        self.note_input_edit.setStyleSheet(f"""
            QTextEdit {{
                color: {theme.TEXT_PRIMARY};
                font-family: '{font_family}', 'Segoe UI', sans-serif;
                font-size: 11px;
                background: transparent;
                border: none;
                padding: 0px;
                selection-background-color: {theme.ACCENT_COLOR};
            }}
        """)
        self.note_input_edit.hide()

        # Mini AI chat widget embedded in notch
        self.ai_chat_widget = NotchMiniAIChat(self, parent=self)
        self.ai_chat_widget.hide()

        # Compact voice-answer widget: spoken query + Ticky reply, no eyes/mode header
        self.voice_answer_widget = NotchMiniAIChat(self, parent=self, compact_voice=True)
        self.voice_answer_widget.hide()

        # Reminders widget embedded in notch
        self.reminders_in_notch = False
        self.is_creating_reminder = False
        self.empty_reminders_showing = False
        self.empty_reminders_restore_timer = QTimer(self)
        self.empty_reminders_restore_timer.setSingleShot(True)
        self.empty_reminders_restore_timer.timeout.connect(self._restore_from_empty_reminders)
        self.reminder_widget = NotchReminderWidget(self, parent=self)
        self.reminder_widget.hide()
        self.reminder_widget.closed.connect(self.collapse_reminders)

        # Embedded QLineEdit for reminder title beside time in the top header
        self.reminder_title_edit = QLineEdit(self)
        self.reminder_title_edit.setFixedHeight(36)
        self.reminder_title_edit.setPlaceholderText("What would you like to be reminded of?")
        self.reminder_title_edit.returnPressed.connect(self._on_reminder_title_return)
        accent_hex = config.load_accent_color(theme.ACCENT_COLOR)
        self.reminder_title_edit.setStyleSheet(f"""
            QLineEdit {{
                background-color: rgba(255, 255, 255, 14);
                border: 1px solid rgba(255, 255, 255, 22);
                border-radius: 10px;
                color: #FFFFFF;
                font-family: '{font_family}', 'Segoe UI', sans-serif;
                font-size: 11.5px;
                padding: 4px 10px;
                selection-background-color: {accent_hex};
            }}
            QLineEdit:focus {{
                background-color: rgba(255, 255, 255, 20);
                border: 1px solid {accent_hex};
            }}
        """)
        self.reminder_title_edit.hide()

        # System-Wide App & Software Search in Notch (Alt + W)
        self.app_search_in_notch = False
        self._notch_had_activation = False
        self.app_search_widget = NotchAppSearchWidget(self, parent=self)
        self.app_search_widget.hide()
        self.app_search_widget.request_geometry_update.connect(self._on_app_search_geometry_requested)
        self.app_search_widget.app_launched.connect(self._on_app_search_launched)
        self.app_search_widget.closed.connect(self.collapse_app_search)

        # Weather stage embedded in notch
        self.weather_in_notch = False
        self.weather_widget = NotchWeatherWidget(self, parent=self)
        self.weather_widget.hide()
        self.weather_widget.closed.connect(self.collapse_weather)
        self.weather_collapse_timer = QTimer(self)
        self.weather_collapse_timer.setSingleShot(True)
        self.weather_collapse_timer.timeout.connect(self._on_weather_unhover_timeout)

        # Hardware monitor stage embedded in notch
        self.hardware_in_notch = False
        self.hardware_widget = NotchHardwareWidget(self, parent=self)
        self.hardware_widget.hide()
        self.hardware_widget.closed.connect(self.collapse_hardware)
        self.hardware_collapse_timer = QTimer(self)
        self.hardware_collapse_timer.setSingleShot(True)
        self.hardware_collapse_timer.timeout.connect(self._on_hardware_unhover_timeout)

        # Calendar stage embedded in notch
        self.calendar_in_notch = False
        self.calendar_widget = NotchCalendarWidget(self, parent=self)
        self.calendar_widget.hide()
        self.calendar_widget.closed.connect(self.collapse_calendar)
        self.calendar_widget.height_changed.connect(self._on_calendar_height_changed)
        self.calendar_collapse_timer = QTimer(self)
        self.calendar_collapse_timer.setSingleShot(True)
        self.calendar_collapse_timer.setInterval(CALENDAR_UNHOVER_TIMEOUT_MS)
        self.calendar_collapse_timer.timeout.connect(self._on_calendar_unhover_timeout)

        # Dashboard blocks under the State 2 header row
        self.dashboard_widget = NotchDashboardWidget(self, provider=self._dashboard_snapshot, parent=self)
        self.dashboard_widget.hide()
        self.dashboard_widget.shortcut_activated.connect(self._open_dashboard_shortcut)
        self.screen_time = ScreenTimeService.get_instance()
        self.screen_time.start()

        # Bucket stage: the drop target for files, links and text dragged onto the notch
        self.bucket_in_notch = False
        self._drag_over = False
        self.bucket_widget = NotchBucketWidget(self, parent=self)
        self.bucket_widget.hide()
        self.bucket_widget.item_activated.connect(self._open_bucket_item)
        self.bucket_widget.ticky_drop_requested.connect(lambda: self.show_ticky_drop_in_notch(import_bucket=True))
        self.bucket_collapse_timer = QTimer(self)
        self.bucket_collapse_timer.setSingleShot(True)
        self.bucket_collapse_timer.setInterval(BUCKET_UNHOVER_TIMEOUT_MS)
        self.bucket_collapse_timer.timeout.connect(self._on_bucket_unhover_timeout)
        self.setAcceptDrops(True)

        # Ticky Drop stage: zero-app LAN file & text transfer
        self.ticky_drop_in_notch = False
        self.ticky_drop_service = TickyDropService(parent=self)
        self.ticky_drop_widget = NotchDropWidget(self, self.ticky_drop_service, parent=self)
        self.ticky_drop_widget.hide()
        self.ticky_drop_widget.close_requested.connect(self.collapse_ticky_drop)

        # Display Brightness subpage stage
        self.brightness_in_notch = False
        self.brightness_widget = NotchBrightnessWidget(parent=self)
        self.brightness_widget.hide()
        self.brightness_widget.close_requested.connect(self._on_brightness_back)
        self.brightness_collapse_timer = QTimer(self)
        self.brightness_collapse_timer.setSingleShot(True)
        self.brightness_collapse_timer.setInterval(BUCKET_UNHOVER_TIMEOUT_MS)
        self.brightness_collapse_timer.timeout.connect(self._on_brightness_unhover_timeout)

        # Agent Bridge HUD stage (background AI tasks, permissions & input prompts)
        self.agent_alert_in_notch = False
        self._active_agent_alert = None
        self._agent_alert_queue = []
        self._unread_agent_alert = None
        self._agent_alert_snapshot = None
        self.agent_alert_restore_timer = QTimer(self)
        self.agent_alert_restore_timer.setSingleShot(True)
        self.agent_alert_restore_timer.timeout.connect(self._on_agent_alert_auto_timeout)

        self.agent_alert_widget = NotchAgentAlertWidget(parent=self)
        self.agent_alert_widget.hide()
        self.agent_alert_widget.decision_made.connect(self._on_agent_decision_made)
        self.agent_alert_widget.switch_requested.connect(self._on_agent_switch_requested)
        self.agent_alert_widget.dismissed.connect(self._on_agent_dismissed)

        self.agent_bridge_service = AgentBridgeService(parent=self)
        self.agent_bridge_service.event_received.connect(self._on_agent_bridge_event)
        self.agent_bridge_service.event_expired.connect(self._on_agent_bridge_expired)
        if config.load_agent_bridge_enabled(True):
            QTimer.singleShot(1100, self.agent_bridge_service.start)

        # Reminder due alert HUD state
        self.active_reminder_alert = None
        self.reminder_dismiss_rect = QRect()
        self.reminder_snooze_rect = QRect()
        self.reminder_done_rect = QRect()
        self.hover_reminder_dismiss = False
        self.hover_reminder_snooze = False
        self.hover_reminder_done = False

        # Software update alert HUD state
        self.active_update_alert = None
        self.update_alert_status = "available"
        self.update_alert_detail = ""
        self.update_now_rect = QRect()
        self.update_later_rect = QRect()
        self.hover_update_now = False
        self.hover_update_later = False

        # Periodic check for due reminders (every 3 seconds for timely alerts)
        self.reminder_check_timer = QTimer(self)
        self.reminder_check_timer.setInterval(3000)
        self.reminder_check_timer.timeout.connect(self._check_due_reminders)
        self.reminder_check_timer.start()

        # Notes Grid display state in notch (3 in a row)
        self.notes_in_notch = False
        self.empty_notes_showing = False
        self.empty_notes_restore_timer = QTimer(self)
        self.empty_notes_restore_timer.setSingleShot(True)
        self.empty_notes_restore_timer.timeout.connect(self._restore_from_empty_notes)
        self.notch_notes_page = 0
        self.copied_note_idx = None
        self.hovered_note_card_idx = None
        self.hovered_note_copy_idx = None
        self.notch_note_rects = []
        self.notch_note_copy_rects = []

        self.pick_random_task()

        # Frameless, stays on top, tool window with transparent background
        flags = (
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setWindowFlags(flags)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        # Avoid stealing keyboard focus from the app the user is dictating into
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setCursor(Qt.CursorShape.ArrowCursor)
        self.setMouseTracking(True)

        self.resize(self.idle_w, self.idle_h)
        self.reposition_notch()

        # Timer 1: Eye tracking & mouse idle check (~60 fps)
        self.eye_timer = QTimer(self)
        self.eye_timer.timeout.connect(self.update_eye_tracking)
        self.eye_timer.start(16)

        # Timer 2: Occasional cute blink trigger (every 4-7 seconds)
        self.blink_timer = QTimer(self)
        self.blink_timer.setInterval(4500)
        self.blink_timer.timeout.connect(self.trigger_blink)
        self.blink_timer.start()

        # Timer 3: Blink squash animation step
        self.blink_anim_timer = QTimer(self)
        self.blink_anim_timer.setInterval(16)
        self.blink_anim_timer.timeout.connect(self.animate_blink)

        # -------------------------------------------------------------
        # Living Idle Animations (Time peek, Expressions, Task peek)
        # -------------------------------------------------------------
        self.target_left_eye_scale_x = 1.0
        self.target_left_eye_scale_y = 1.0
        self.current_left_eye_scale_x = 1.0
        self.current_left_eye_scale_y = 1.0

        self.target_right_eye_scale_x = 1.0
        self.target_right_eye_scale_y = 1.0
        self.current_right_eye_scale_x = 1.0
        self.current_right_eye_scale_y = 1.0

        self.target_flat_eyes = 0.0      # 0.0 = square eyes, 1.0 = flat slit line "- -"
        self.current_flat_eyes = 0.0

        self.target_half_closed = 0.0    # 0.0 = normal open eyes, 1.0 = half closed eyes
        self.current_half_closed = 0.0

        self.override_pupil = False
        self.override_pupil_x = 0.0
        self.override_pupil_y = 0.0

        self.target_eyes_offset_x = 0.0  # Horizontal shift for task peek
        self.eyes_offset_x = 0.0

        startup_hello_on = config.load_startup_hello_enabled(True)
        self.target_eyes_scroll_y = 38.0 if startup_hello_on else 0.0  # Start tucked away until startup Hello finishes
        self.eyes_scroll_y = 38.0 if startup_hello_on else 0.0

        # Startup Greeting Peek ("Hello" in Freehand font with slow reveal)
        self.hello_peek_active = startup_hello_on
        self.hello_startup_played = not startup_hello_on
        self.hello_start_ts = 0.0
        self.hello_opacity = 0.0
        self.hello_reveal = 0.0
        self.hello_y_offset = 5.0
        self._hello_font_family = None
        self.hello_peek_restore_timer = QTimer(self)
        self.hello_peek_restore_timer.setSingleShot(True)
        self.hello_peek_restore_timer.timeout.connect(self.end_startup_hello)

        # Mode 1: Random Time & Date display peek
        self.time_peek_active = False
        self.time_peek_val = 0.0         # 0.0 = eyes, 1.0 = time & date visible
        self.time_peek_restore_timer = QTimer(self)
        self.time_peek_restore_timer.setSingleShot(True)
        self.time_peek_restore_timer.timeout.connect(self.end_time_peek)

        # Mode 2: Random Expression reset timer
        self.expression_active = False
        self.idle_expression_triggered = False
        self.expression_restore_timer = QTimer(self)
        self.expression_restore_timer.setSingleShot(True)
        self.expression_restore_timer.timeout.connect(self.reset_expression)

        # Mode 3: Random Task Peek (Smooth 60fps Synchronized State)
        self.task_peek_active = False
        self.task_collapsing = False
        self.task_peek_title = ""
        self.task_peek_side = "right"     # "right" or "left"
        self.task_peek_opacity = 0.0
        self.task_peek_target_w = 380
        self.task_peek_card_w = 200
        self.task_peek_elided_title = ""
        self.task_focus_renderer = None
        self.cached_font_task = None
        self.cached_fm_task = None
        self.task_peek_restore_timer = QTimer(self)
        self.task_peek_restore_timer.setSingleShot(True)
        self.task_peek_restore_timer.timeout.connect(self.end_task_peek)

        # Idle scheduler timer (triggers random idle behaviors)
        self.last_idle_mode = None
        self.idle_cycle_timer = QTimer(self)
        self.idle_cycle_timer.setInterval(5000)
        self.idle_cycle_timer.timeout.connect(self.trigger_random_idle_behavior)
        self.idle_cycle_timer.start()

        # Idle Translucency State (fades to translucent after timeout without notch interaction)
        self.TRANSLUCENT_IDLE_TIMEOUT = float(config.load_idle_translucent_timeout(60))
        self.TRANSLUCENT_TARGET_OPACITY = 0.25
        self._idle_translucent_opacity = 1.0
        self.is_translucent = False
        self.last_notch_interaction_time = time.time()
        self._was_translucent_before_peek = False

        self.translucent_check_timer = QTimer(self)
        self.translucent_check_timer.setInterval(1000)
        self.translucent_check_timer.timeout.connect(self._check_idle_translucency)
        self.translucent_check_timer.start()

    @Property(float)
    def idle_translucent_opacity(self):
        return self._idle_translucent_opacity

    @idle_translucent_opacity.setter
    def idle_translucent_opacity(self, val):
        self._idle_translucent_opacity = max(0.0, min(1.0, float(val)))
        self.update()

    def is_notch_in_ground_state(self) -> bool:
        """True if notch is collapsed in State 1 idle ground state (not hovered, no peek, no modal mode)."""
        if self._is_hovered:
            return False
        if getattr(self, "hello_peek_active", False) or getattr(self, "status_toast_active", False) or getattr(self, "time_peek_active", False) or getattr(self, "task_peek_active", False) or getattr(self, "task_collapsing", False):
            return False
        if getattr(self, "is_creating_task", False) or getattr(self, "is_creating_note", False) or getattr(self, "notes_in_notch", False) or getattr(self, "tasks_in_notch", False):
            return False
        if getattr(self, "timer_in_notch", False) or getattr(self, "timer_is_running", False) or getattr(self, "media_in_notch", False) or getattr(self, "ai_chat_in_notch", False):
            return False
        if getattr(self, "dictation_in_notch", False) or getattr(self, "app_search_in_notch", False) or getattr(self, "calendar_in_notch", False) or getattr(self, "bucket_in_notch", False) or getattr(self, "ticky_drop_in_notch", False) or getattr(self, "brightness_in_notch", False) or getattr(self, "agent_alert_in_notch", False):
            return False
        if getattr(self, "weather_in_notch", False) or getattr(self, "hardware_in_notch", False) or getattr(self, "reminders_in_notch", False):
            return False
        if getattr(self, "is_creating_reminder", False) or getattr(self, "active_reminder_alert", None) is not None or getattr(self, "active_update_alert", None) is not None:
            return False
        if self.height() > 44:
            return False
        return True

    def set_idle_translucent_timeout(self, timeout_secs: int):
        """Update inactivity fade timeout (in seconds). 0 disables the feature."""
        config.save_idle_translucent_timeout(timeout_secs)
        self.TRANSLUCENT_IDLE_TIMEOUT = float(timeout_secs)
        if timeout_secs <= 0 and getattr(self, "is_translucent", False):
            self.wake_to_opaque(duration=200)

    def _check_idle_translucency(self):
        """Called every second by translucent_check_timer to enter translucent mode after timeout without notch interaction."""
        timeout = float(getattr(self, "TRANSLUCENT_IDLE_TIMEOUT", 60.0))
        if timeout <= 0:
            if getattr(self, "is_translucent", False):
                self.wake_to_opaque(duration=200)
            return

        now = time.time()
        if not self.is_notch_in_ground_state():
            if self._is_hovered:
                self.last_notch_interaction_time = now
            return

        if self.is_translucent:
            return

        idle_duration = now - getattr(self, "last_notch_interaction_time", now)
        if idle_duration >= timeout:
            self.fade_to_translucent()

    def fade_to_translucent(self, duration=1000):
        """Smoothly transitions notch to translucent/transparent idle state."""
        if self._is_hovered:
            return
        if getattr(self, "is_creating_task", False) or getattr(self, "is_creating_note", False) or getattr(self, "notes_in_notch", False) or getattr(self, "tasks_in_notch", False):
            return
        if getattr(self, "timer_in_notch", False) or getattr(self, "timer_is_running", False) or getattr(self, "media_in_notch", False) or getattr(self, "ai_chat_in_notch", False):
            return
        if getattr(self, "dictation_in_notch", False) or getattr(self, "app_search_in_notch", False) or getattr(self, "calendar_in_notch", False):
            return
        if getattr(self, "weather_in_notch", False) or getattr(self, "hardware_in_notch", False) or getattr(self, "reminders_in_notch", False):
            return
        if getattr(self, "is_creating_reminder", False) or getattr(self, "active_reminder_alert", None) is not None or getattr(self, "active_update_alert", None) is not None:
            return

        self.is_translucent = True
        if hasattr(self, "translucent_anim") and self.translucent_anim.state() == QPropertyAnimation.State.Running:
            self.translucent_anim.stop()
        if duration <= 0:
            self._idle_translucent_opacity = self.TRANSLUCENT_TARGET_OPACITY
            self.update()
            return
        self.translucent_anim = QPropertyAnimation(self, b"idle_translucent_opacity", self)
        self.translucent_anim.setDuration(duration)
        self.translucent_anim.setStartValue(self._idle_translucent_opacity)
        self.translucent_anim.setEndValue(self.TRANSLUCENT_TARGET_OPACITY)
        self.translucent_anim.setEasingCurve(QEasingCurve.Type.InOutQuad)
        self.translucent_anim.start()

    def wake_to_opaque(self, duration=220):
        """Smoothly transitions notch back to 100% full opacity."""
        self.is_translucent = False
        if hasattr(self, "eye_timer") and not getattr(self, "gaming_mode_active", False):
            if self.eye_timer.interval() != 16:
                self.eye_timer.setInterval(16)
            if not self.eye_timer.isActive():
                self.eye_timer.start()
        if hasattr(self, "translucent_anim") and self.translucent_anim.state() == QPropertyAnimation.State.Running:
            self.translucent_anim.stop()
        if self._idle_translucent_opacity >= 0.999:
            self._idle_translucent_opacity = 1.0
            self.update()
            return
        if duration <= 0:
            self._idle_translucent_opacity = 1.0
            self.update()
            return
        self.translucent_anim = QPropertyAnimation(self, b"idle_translucent_opacity", self)
        self.translucent_anim.setDuration(duration)
        self.translucent_anim.setStartValue(self._idle_translucent_opacity)
        self.translucent_anim.setEndValue(1.0)
        self.translucent_anim.setEasingCurve(QEasingCurve.Type.OutQuad)
        self.translucent_anim.start()

    @Property(float)
    def add_expand_progress(self):
        return self._add_expand_progress

    @add_expand_progress.setter
    def add_expand_progress(self, val):
        self._add_expand_progress = val
        self.update()

    @Property(float)
    def complete_row_progress(self):
        return self._complete_row_progress

    @complete_row_progress.setter
    def complete_row_progress(self, val):
        self._complete_row_progress = val
        self.update()

    @Property(float)
    def lyrics_slide_progress(self):
        return getattr(self, "_lyrics_slide_progress", 1.0)

    @lyrics_slide_progress.setter
    def lyrics_slide_progress(self, val):
        self._lyrics_slide_progress = max(0.0, min(1.0, float(val)))
        self.update()

    def apply_notch_style(self):
        """Called by main window when themes or settings refresh."""
        self.hover_w = self.calc_expanded_width()
        font_family = config.load_font_family("DM Sans")
        self.task_input_edit.setStyleSheet(f"""
            QLineEdit {{
                color: {theme.TEXT_PRIMARY};
                font-family: '{font_family}', 'Segoe UI', sans-serif;
                font-size: 13px;
                font-weight: 500;
                background: transparent;
                border: none;
                padding: 0px;
                selection-background-color: {theme.ACCENT_COLOR};
            }}
        """)
        self.note_input_edit.setStyleSheet(f"""
            QTextEdit {{
                color: {theme.TEXT_PRIMARY};
                font-family: '{font_family}', 'Segoe UI', sans-serif;
                font-size: 11px;
                background: transparent;
                border: none;
                padding: 0px;
                selection-background-color: {theme.ACCENT_COLOR};
            }}
        """)
        if hasattr(self, "sub_pill") and self.sub_pill:
            self.sub_pill.refresh_theme()
        if self._is_hovered and not self.is_creating_task and not self.is_creating_note and not self.notes_in_notch:
            if self.timer_in_notch:
                self.update_notch_timer_geometry()
            elif self.add_expanded:
                self.animate_to(self.calc_add_expanded_width(), self.expanded_row_height())
            else:
                self.animate_to(self.hover_w, self.hover_h)
        self.update()

    def ensure_stays_on_top(self):
        """Reinforce window topmost z-order on Windows so notch never drops behind applications or onto desktop."""
        self.raise_()
        if user32 and sys.platform == "win32":
            try:
                HWND_TOPMOST = -1
                SWP_NOSIZE = 0x0001
                SWP_NOMOVE = 0x0002
                SWP_NOACTIVATE = 0x0010
                SWP_SHOWWINDOW = 0x0040
                user32.SetWindowPos(
                    int(self.winId()),
                    HWND_TOPMOST,
                    0, 0, 0, 0,
                    SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE | SWP_SHOWWINDOW,
                )
            except Exception:
                pass

    def event(self, event):
        if event.type() == QEvent.Type.WindowActivate:
            self._notch_had_activation = True
        elif (
            event.type() == QEvent.Type.WindowDeactivate
            and getattr(self, "app_search_in_notch", False)
        ):
            # Losing activation we never had is not the user clicking away: Windows can
            # refuse SetForegroundWindow for a Tool window and still deliver a deactivate.
            if getattr(self, "_notch_had_activation", False):
                self.collapse_app_search()
            self._notch_had_activation = False
        return super().event(event)

    def showEvent(self, event):
        super().showEvent(event)
        self.ensure_stays_on_top()
        if sys.platform == "win32":
            from utils.window_capture import set_window_capture_exclusion
            set_window_capture_exclusion(int(self.winId()), config.load_hide_while_streaming())
        if not getattr(self, "hello_startup_played", False) and not getattr(self, "gaming_mode_active", False):
            self.hello_startup_played = True
            self.start_startup_hello(from_startup=True)

    def get_notch_top_offset(self) -> int:
        """Returns vertical offset from screen top (0 for Top Notch, default 14px for Dynamic Island)."""
        pos = config.load_notch_position("dynamic_island")
        if pos == "dynamic_island":
            return config.load_dynamic_island_offset(14)
        return 0

    def set_notch_position(self, pos_name: str):
        """Update notch position: 'dynamic_island' (floating) or 'top_notch' (flush to top)."""
        config.save_notch_position(pos_name)
        if self._is_hovered or self.height() > 38:
            self.animate_to(self.width(), self.height(), duration=200)
        else:
            self.reposition_notch()
        if hasattr(self, "sub_pill") and self.sub_pill and self.sub_pill.isVisible():
            self.sub_pill.recenter_under_notch()
        self.update()

    def reposition_notch(self):
        """Center the notch horizontally at the top edge of the primary screen, applying position offset."""
        screen = self.screen() or QApplication.primaryScreen()
        if not screen:
            return
        screen_geo = screen.geometry()
        target_x = screen_geo.x() + (screen_geo.width() - self.width()) // 2
        target_y = screen_geo.y() + self.get_notch_top_offset()
        self.move(target_x, target_y)
        self.ensure_stays_on_top()
        if hasattr(self, "sub_pill") and self.sub_pill:
            self.sub_pill.recenter_under_notch()

    def trigger_blink(self):
        if not self.is_blinking:
            self.is_blinking = True
            self.blink_progress = 0.0
            self.blink_direction = 1
            self.blink_anim_timer.start()
            self.blink_timer.setInterval(random.randint(3500, 6500))

    def animate_blink(self):
        if self.blink_direction == 1:
            self.blink_progress += 0.28
            if self.blink_progress >= 1.0:
                self.blink_progress = 1.0
                self.blink_direction = -1
        else:
            self.blink_progress -= 0.28
            if self.blink_progress <= 0.0:
                self.blink_progress = 0.0
                self.is_blinking = False
                self.blink_anim_timer.stop()
        self.update()

    def get_char_for_vk(self, vk):
        """Translate virtual key code into character taking Shift and CapsLock into account."""
        if not user32:
            return None
        if vk == 0x20:
            return " "
        if 0x60 <= vk <= 0x69:
            return str(vk - 0x60)
        if vk == 0x6A: return "*"
        if vk == 0x6B: return "+"
        if vk == 0x6D: return "-"
        if vk == 0x6E: return "."
        if vk == 0x6F: return "/"

        kb = (ctypes.c_ubyte * 256)()
        shift_down = bool(user32.GetKeyState(0x10) & 0x8000)
        caps_lock = bool(user32.GetKeyState(0x14) & 1)
        if shift_down:
            kb[0x10] = 0x80
        if caps_lock:
            kb[0x14] = 0x01

        buf = (ctypes.c_wchar * 4)()
        res = user32.ToUnicode(vk, 0, kb, buf, 4, 0)
        if res > 0 and buf.value:
            return buf.value
        return None

    def update_eye_tracking(self):
        if getattr(self, "gaming_mode_active", False):
            return
        current_pos = QCursor.pos()
        now = time.time()

        # Safety unhover watchdog: recover if cursor left notch/sub-pill but leaveEvent was dropped or missed
        notch_contains = self.geometry().contains(current_pos)
        sub_pill_contains = self.sub_pill.geometry().contains(current_pos) if (hasattr(self, "sub_pill") and self.sub_pill and self.sub_pill.isVisible()) else False

        if notch_contains or sub_pill_contains:
            self._cursor_outside_start_time = None
            self.last_notch_interaction_time = now
        else:
            if self._cursor_outside_start_time is None:
                self._cursor_outside_start_time = now
            elif (now - self._cursor_outside_start_time) > 0.45:
                # Cursor has been outside for >450ms
                if (self._is_hovered or (self.height() > 44 and not getattr(self, "task_peek_active", False))) and not (
                    getattr(self, "is_creating_task", False)
                    or getattr(self, "is_creating_note", False)
                    or getattr(self, "ai_chat_in_notch", False)
                    or getattr(self, "media_in_notch", False)
                    or getattr(self, "dictation_in_notch", False)
                    or getattr(self, "app_search_in_notch", False)
                    or getattr(self, "weather_in_notch", False)
                    or getattr(self, "hardware_in_notch", False)
                    or getattr(self, "calendar_in_notch", False)
                    or getattr(self, "bucket_in_notch", False)
                    or getattr(self, "ticky_drop_in_notch", False)
                    or getattr(self, "brightness_in_notch", False)
                    or getattr(self, "agent_alert_in_notch", False)
                    or getattr(self, "empty_notes_showing", False)
                    or getattr(self, "timer_is_running", False)
                    or getattr(self, "add_expanded", False)
                    or getattr(self, "task_peek_active", False)
                    or getattr(self, "time_peek_active", False)
                    or getattr(self, "hello_peek_active", False)
                    or getattr(self, "status_toast_active", False)
                    or getattr(self, "task_collapsing", False)
                    or getattr(self, "active_reminder_alert", None) is not None
                    or getattr(self, "active_update_alert", None) is not None
                    or getattr(self, "_voice_auto_return_active", False)
                    or getattr(self, "voice_command_in_notch", False)
                    or (hasattr(self, "task_peek_restore_timer") and self.task_peek_restore_timer.isActive())
                    or (hasattr(self, "time_peek_restore_timer") and self.time_peek_restore_timer.isActive())
                    or (hasattr(self, "sub_pill_leave_timer") and self.sub_pill_leave_timer.isActive())
                    or (hasattr(self, "unhover_collapse_timer") and self.unhover_collapse_timer.isActive())
                    or (hasattr(self, "timer_stopped_collapse_timer") and self.timer_stopped_collapse_timer.isActive())
                ):
                    self._cursor_outside_start_time = None
                    self.collapse_to_idle()

        # Keystroke polling for live typed character capture (only when echo enabled and notch is awake)
        ghost_sleeping = (
            getattr(self, "is_translucent", False)
            and not self._is_hovered
            and not self.is_typing
            and not self.is_blinking
            and self.is_notch_in_ground_state()
        )
        if user32 and getattr(self, "idle_typing_echo_enabled", True) and not ghost_sleeping:
            ctrl_down = bool(user32.GetAsyncKeyState(0x11) & 0x8000)
            alt_down = bool(user32.GetAsyncKeyState(0x12) & 0x8000)
            win_down = bool((user32.GetAsyncKeyState(0x5B) & 0x8000) or (user32.GetAsyncKeyState(0x5C) & 0x8000))

            any_key_down = False

            block_typing_echo = (
                self._is_hovered
                or self.is_creating_task
                or self.timer_in_notch
                or getattr(self, "ai_chat_in_notch", False)
                or getattr(self, "media_in_notch", False)
                or getattr(self, "dictation_in_notch", False)
                or getattr(self, "app_search_in_notch", False)
                or getattr(self, "weather_in_notch", False)
                or getattr(self, "hardware_in_notch", False)
                or getattr(self, "calendar_in_notch", False)
                or getattr(self, "bucket_in_notch", False)
                or getattr(self, "ticky_drop_in_notch", False)
                or getattr(self, "brightness_in_notch", False)
                or getattr(self, "agent_alert_in_notch", False)
                or getattr(self, "status_toast_active", False)
                or getattr(self, "active_reminder_alert", None) is not None
                or getattr(self, "active_update_alert", None) is not None
            )

            if not block_typing_echo and not (ctrl_down or alt_down or win_down):
                for vk in TYPING_KEYS:
                    is_down = bool(user32.GetAsyncKeyState(vk) & 0x8000)
                    was_down = self.key_states.get(vk, False)

                    if is_down:
                        any_key_down = True
                        is_new_press = not was_down
                        is_repeat = (
                            was_down
                            and (now - self.key_down_time.get(vk, now) > 0.45)
                            and (now - self.last_repeat_time > 0.08)
                        )

                        if is_new_press or is_repeat:
                            if (self.hello_peek_active or self.time_peek_active or self.task_peek_active or 
                                self.expression_active or self.target_flat_eyes > 0 or 
                                self.target_half_closed > 0 or self.override_pupil or 
                                abs(self.target_eyes_offset_x) > 0.1):
                                self.cancel_idle_animations()
                                if (self.width() != self.idle_w or self.height() != self.idle_h) and not self._is_hovered:
                                    self.animate_to(self.idle_w, self.idle_h)

                            self.last_key_time = now
                            self.is_typing = True
                            if is_new_press:
                                self.key_down_time[vk] = now
                            if is_repeat:
                                self.last_repeat_time = now

                            # Process key effect: Backspace or Character
                            if vk == 0x08:  # Backspace
                                self.typed_text = self.typed_text[:-1]
                            else:
                                ch = self.get_char_for_vk(vk)
                                if ch:
                                    self.typed_text = (self.typed_text + ch)[-16:]
                    else:
                        if vk in self.key_down_time:
                            del self.key_down_time[vk]

                    self.key_states[vk] = is_down

            if any_key_down:
                self.last_key_time = now
            elif self.is_typing:
                # Stop typing after brief typing pause (>0.40s)
                if now - self.last_key_time > 0.40:
                    self.is_typing = False
                    self.key_states.clear()
                    self.key_down_time.clear()

        # Smoothly update typing transition blend
        if self.is_typing:
            self.typing_blend = min(1.0, self.typing_blend + 0.18)
        else:
            self.typing_blend = max(0.0, self.typing_blend - 0.14)
            if self.typing_blend <= 0.0:
                self.typed_text = ""
                self.scroll_x = 0.0

        # Update smooth idle animation transitions (tuned for 60 fps)
        if self.time_peek_active:
            self.time_peek_val = min(1.0, self.time_peek_val + 0.08)
        else:
            self.time_peek_val = max(0.0, self.time_peek_val - 0.08)

        if self.status_toast_active:
            self.status_toast_val = min(1.0, self.status_toast_val + 0.10)
        else:
            self.status_toast_val = max(0.0, self.status_toast_val - 0.10)

        # Smooth slow startup "Hello" greeting envelope (~4.35s total)
        if self.hello_peek_active:
            if self.hello_start_ts <= 0.0:
                self.hello_reveal = 0.0
                self.hello_opacity = 0.0
                self.hello_y_offset = 5.0
            else:
                elapsed = max(0.0, time.monotonic() - self.hello_start_ts)
                if elapsed < 1.75:
                    t_rev = elapsed / 1.75
                    self.hello_reveal = 1.0 - (1.0 - t_rev) ** 3
                    t_fade = min(1.0, elapsed / 1.05)
                    self.hello_opacity = t_fade * t_fade * (3.0 - 2.0 * t_fade)
                    t_rise = min(1.0, elapsed / 1.35)
                    self.hello_y_offset = 5.0 * ((1.0 - t_rise) ** 3)
                elif elapsed < 3.35:
                    self.hello_reveal = 1.0
                    self.hello_opacity = 1.0
                    self.hello_y_offset = 0.0
                else:
                    t_out = min(1.0, (elapsed - 3.35) / 1.00)
                    ease_out = t_out * t_out * (3.0 - 2.0 * t_out)
                    self.hello_reveal = 1.0
                    self.hello_opacity = max(0.0, 1.0 - ease_out)
                    self.hello_y_offset = -5.0 * ease_out
        else:
            self.hello_opacity = max(0.0, self.hello_opacity - 0.10)
            if self.hello_opacity <= 0.0:
                self.hello_reveal = 0.0
                self.hello_y_offset = 0.0

        # Smooth lerp interpolation of eye expression and position parameters (tuned for 60 fps)
        self.current_left_eye_scale_x += (self.target_left_eye_scale_x - self.current_left_eye_scale_x) * 0.14
        self.current_left_eye_scale_y += (self.target_left_eye_scale_y - self.current_left_eye_scale_y) * 0.14
        self.current_right_eye_scale_x += (self.target_right_eye_scale_x - self.current_right_eye_scale_x) * 0.14
        self.current_right_eye_scale_y += (self.target_right_eye_scale_y - self.current_right_eye_scale_y) * 0.14
        self.current_flat_eyes += (self.target_flat_eyes - self.current_flat_eyes) * 0.16
        self.current_half_closed += (self.target_half_closed - self.current_half_closed) * 0.14
        if not self.task_peek_active:
            self.eyes_offset_x += (self.target_eyes_offset_x - self.eyes_offset_x) * 0.14
            self.task_peek_opacity = max(0.0, self.task_peek_opacity - 0.12)
        self.eyes_scroll_y += (self.target_eyes_scroll_y - self.eyes_scroll_y) * 0.14

        # Check mouse motion
        dx_mouse = current_pos.x() - self.last_mouse_pos.x()
        dy_mouse = current_pos.y() - self.last_mouse_pos.y()
        mouse_moved = (dx_mouse * dx_mouse + dy_mouse * dy_mouse) >= 4  # >= 2px threshold

        if mouse_moved:
            self.last_mouse_pos = current_pos
            self.last_mouse_move_time = now
            self.idle_expression_triggered = False

            # Eye movement with mouse movement animation takes priority over eye expressions!
            # If an eye expression was active (semi-closed, looking here and there, etc.),
            # immediately cancel it so the eyes follow the cursor without interruption.
            if self.expression_active:
                self.expression_restore_timer.stop()
                self.reset_expression()

        idle_duration = now - self.last_mouse_move_time

        # Prioritize eye expressions AFTER the eye movement with mouse movement animation:
        # When mouse has settled (idle >= 1.8s) and notch is in ground state, trigger eye expressions!
        if idle_duration >= 1.8 and not getattr(self, "idle_expression_triggered", False):
            self.idle_expression_triggered = True
            if not (ghost_sleeping or self._is_hovered or self.is_typing or self.is_creating_task or 
                    self.hello_peek_active or self.status_toast_active or self.time_peek_active or self.task_peek_active or self.expression_active or
                    self.timer_in_notch or self.timer_is_running):
                self.trigger_random_expression()

        # Target pupil position
        if self.override_pupil:
            target_x = self.override_pupil_x
            target_y = self.override_pupil_y
        elif idle_duration >= 3.0:
            target_x = 0.0
            target_y = 0.0
        else:
            # Target direction towards mouse cursor
            notch_center = self.mapToGlobal(QPoint(self.width() // 2, self.height() // 2))
            dx = current_pos.x() - notch_center.x()
            dy = current_pos.y() - notch_center.y()
            dist = (dx * dx + dy * dy) ** 0.5

            if dist < 2.0:
                target_x = 0.0
                target_y = 0.0
            else:
                max_shift = 3.2
                factor = min(1.0, dist / 350.0)
                target_x = (dx / dist) * max_shift * factor
                target_y = (dy / dist) * max_shift * factor

        # Smooth lerp interpolation towards target (tuned for 60 fps)
        self.pupil_x += (target_x - self.pupil_x) * 0.16
        self.pupil_y += (target_y - self.pupil_y) * 0.16

        # Throttle eye_timer in Ghost Island sleep to cut idle CPU & battery drain
        settled_ghost = ghost_sleeping and idle_duration >= 1.8 and (abs(self.pupil_x) + abs(self.pupil_y) < 0.02)
        if settled_ghost:
            if self.eye_timer.interval() != 140:
                self.eye_timer.setInterval(140)
            return
        elif self.eye_timer.interval() != 16:
            self.eye_timer.setInterval(16)

        self.update()

    def get_formatted_timer_time(self) -> str:
        """Format timer_ms into HH:MM:SS string."""
        hours = self.timer_ms // 3600000
        mins = (self.timer_ms % 3600000) // 60000
        secs = (self.timer_ms % 60000) // 1000
        return f"{hours:02d}:{mins:02d}:{secs:02d}"

    def _on_notch_stopwatch_tick(self):
        """Called every second while timer is running."""
        if self.timer_is_running:
            self.timer_ms += 1000
            self.ensure_stays_on_top()
            self.update()

    def _on_timer_time_peek_trigger(self):
        """Periodically triggers a brief peek of current time/date alongside the running timer."""
        if not self.timer_is_running or self.timer_time_peek_active:
            return
        if getattr(self, "is_creating_reminder", False):
            return
        self.timer_time_peek_active = True
        self.update_notch_timer_geometry()
        self.timer_peek_restore_timer.start(3500)

    def _on_timer_time_peek_end(self):
        """Hides the time/date peek again to restore pure focus on the timer."""
        self.timer_time_peek_active = False
        if not getattr(self, "is_creating_reminder", False):
            self.update_notch_timer_geometry()
        if self.timer_is_running and not getattr(self, "is_creating_reminder", False):
            self.timer_peek_scheduler.setInterval(random.randint(12000, 20000))
            self.timer_peek_scheduler.start()

    def _on_timer_stopped_collapse_timeout(self):
        """Called after timer was stopped to return back to ground stage and reset."""
        if not self.timer_is_running:
            cursor_pos = QCursor.pos()
            notch_contains = self.geometry().contains(cursor_pos)
            sub_pill_contains = self.sub_pill.geometry().contains(cursor_pos) if (hasattr(self, "sub_pill") and self.sub_pill.isVisible()) else False
            if not (notch_contains or sub_pill_contains):
                if getattr(self, "media_in_notch", False):
                    # The player stays open; only the timer row folds away
                    self.drop_timer_row()
                else:
                    self.collapse_to_idle()

    def _suspend_media_for_creation(self):
        """Hide the media row while the user creates a task/note/reminder; it returns after."""
        if not getattr(self, "media_in_notch", False):
            return
        self._clear_media_in_notch()
        self.media_suspended = True
        if hasattr(self, "sub_pill") and self.sub_pill and hasattr(self.sub_pill.toolbar, "btn_music"):
            # Highlight stays on so the player reads as paused-behind, not closed
            self.sub_pill.toolbar.btn_music.setActive(True)

    def _resume_suspended_media(self):
        """Called when a creation flow ends: re-open the media player if it was open before."""
        if not getattr(self, "media_suspended", False):
            return
        if self.is_creating_task or self.is_creating_note or getattr(self, "is_creating_reminder", False):
            return
        self.media_suspended = False
        QTimer.singleShot(0, self._reopen_suspended_media)

    def _reopen_suspended_media(self):
        if getattr(self, "active_reminder_alert", None) is not None:
            return
        if getattr(self, "active_update_alert", None) is not None:
            return
        self.show_media_in_notch()

    def _clear_media_in_notch(self):
        """Stop the media player row: polling, timeline, hit rects and sub-pill highlight."""
        self.media_in_notch = False
        self.media_suspended = False
        self.media_lyrics_active = False
        self._media_row_left_x = 0.0
        self._media_last_tick_ts = 0.0
        self._lyrics_loading = False
        self._lyrics_data = None
        self._lyrics_track_key = ""
        # Reset smooth lyric animation state on track change or clear
        self._lyrics_anim_last_idx = None
        self._lyrics_anim_last_key = ""
        self._lyrics_out_top_line = ""
        self._lyrics_slide_progress = 1.0
        if hasattr(self, "_lyrics_slide_anim"):
            self._lyrics_slide_anim.stop()
        self.notch_page = 0
        self.page_dot_rects = []
        if hasattr(self, "weather_widget") and self.weather_widget:
            self.weather_widget.hide()
        if hasattr(self, "hardware_widget") and self.hardware_widget:
            self.hardware_widget.hide()
        if hasattr(self, "media_poll_timer"):
            self.media_poll_timer.stop()
        if hasattr(self, "media_timeline_timer"):
            self.media_timeline_timer.stop()
            self.media_timeline_timer.setInterval(1000)
        self.hover_media_prev = False
        self.hover_media_play = False
        self.hover_media_next = False
        self.hover_media_lyrics = False
        self.hover_media_art = False
        self.hover_media_script = False
        self.hover_media_close = False
        self.media_prev_rect = QRect()
        self.media_play_rect = QRect()
        self.media_next_rect = QRect()
        self.media_lyrics_rect = QRect()
        self.media_art_rect = QRect()
        self.media_script_rect = QRect()
        self.media_close_rect = QRect()
        self.media_block_rect = QRect()
        if hasattr(self, "sub_pill") and self.sub_pill and hasattr(self.sub_pill.toolbar, "btn_music"):
            self.sub_pill.toolbar.btn_music.setActive(False)

    def _exit_conflicting_modes(self, entering_mode: str):
        """
        Cleanly exits any currently active conflicting notch mode
        before transitioning into entering_mode
        ('ai_chat', 'notes', 'timer', 'tasks', 'creation', 'dictation', 'idle').
        """
        # 0. Exit voice dictation or voice-command HUD mode
        if getattr(self, "dictation_in_notch", False) and entering_mode != "dictation":
            self.dictation_in_notch = False
            self.voice_command_in_notch = False
            self.dictation_levels = []
            self.dictation_partial = ""
            self.hover_dictation_cancel = False
            self.dictation_cancel_rect = QRect()
            if hasattr(self, "dictation_service") and self.dictation_service.is_active:
                self.dictation_service.cancel()
            if hasattr(self, "voice_command_service") and self.voice_command_service.is_active_command:
                self.voice_command_service.cancel_active()

        # 1. Exit AI chat mode (also exits the compact voice-answer variant)
        if getattr(self, "ai_chat_in_notch", False) and (
            entering_mode != "ai_chat" or getattr(self, "voice_answer_in_notch", False)
        ):
            self.ai_chat_in_notch = False
            self.voice_answer_in_notch = False
            self.ai_is_thinking = False
            self.ai_is_listening = False
            self.hover_ai_close = False
            self.hover_ai_task_cb = False
            self.notch_ai_close_rect = QRect()
            self.notch_ai_task_cb_rect = QRect()
            if hasattr(self, "_ai_thinking_timer"):
                self._ai_thinking_timer.stop()
            if hasattr(self, "_ai_response_reset_timer"):
                self._ai_response_reset_timer.stop()
            self.override_pupil = False
            self.override_pupil_x = 0.0
            self.override_pupil_y = 0.0
            self.target_half_closed = 0.0
            self.target_flat_eyes = 0.0
            self.target_left_eye_scale_x = 1.0
            self.target_left_eye_scale_y = 1.0
            self.target_right_eye_scale_x = 1.0
            self.target_right_eye_scale_y = 1.0
            if hasattr(self, "ai_chat_widget") and self.ai_chat_widget:
                if hasattr(self.ai_chat_widget, "is_recording") and self.ai_chat_widget.is_recording:
                    self.ai_chat_widget.stop_voice_recording()
                self.ai_chat_widget.hide()
            if hasattr(self, "voice_answer_widget") and self.voice_answer_widget:
                if hasattr(self.voice_answer_widget, "is_recording") and self.voice_answer_widget.is_recording:
                    self.voice_answer_widget.stop_voice_recording()
                self.voice_answer_widget.hide()

        # 2. Exit Notes Grid mode
        if getattr(self, "notes_in_notch", False) and entering_mode != "notes":
            self.notes_in_notch = False
            self.empty_notes_showing = False
            if hasattr(self, "empty_notes_restore_timer"):
                self.empty_notes_restore_timer.stop()
            self.notch_note_rects = []
            self.notch_note_copy_rects = []
            self.copied_note_idx = None
            self.hovered_note_card_idx = None
            self.hovered_note_copy_idx = None

        # 3. Exit Tasks List mode
        if getattr(self, "tasks_in_notch", False) and entering_mode != "tasks":
            self.tasks_in_notch = False
            self.notch_task_scroll = 0.0
            self.notch_task_rects = []
            self.notch_task_cb_rects = []
            self.notch_task_play_rects = []
            self.hovered_task_idx = None
            self.hovered_task_cb_idx = None
            self.hovered_task_play_idx = None

        # 4. Exit Creation mode
        if (getattr(self, "is_creating_task", False) or getattr(self, "is_creating_note", False)) and entering_mode != "creation":
            self.is_creating_task = False
            self.is_creating_note = False
            if hasattr(self, "task_input_edit"):
                self.task_input_edit.hide()
                self.task_input_edit.clear()
            if hasattr(self, "note_input_edit"):
                self.note_input_edit.hide()
                self.note_input_edit.clear()

        # 5. Exit Timer mode (if not running) — the media player keeps a timer row open
        if getattr(self, "timer_in_notch", False) and entering_mode not in ("timer", "media"):
            if not self.timer_is_running:
                self.timer_in_notch = False
                self.timer_task_title = None
                self.timer_ms = 0
                if hasattr(self, "timer_stopped_collapse_timer"):
                    self.timer_stopped_collapse_timer.stop()

        # 6. Exit Media Player mode — coexists with the timer row, exits every other mode
        if getattr(self, "media_in_notch", False) and entering_mode not in ("media", "timer"):
            self._clear_media_in_notch()

        # 7. Exit Reminders mode
        if getattr(self, "reminders_in_notch", False) and entering_mode != "reminders":
            self.reminders_in_notch = False
            self.is_creating_reminder = False
            self.empty_reminders_showing = False
            if hasattr(self, "empty_reminders_restore_timer"):
                self.empty_reminders_restore_timer.stop()
            if hasattr(self, "reminder_title_edit"):
                self.reminder_title_edit.hide()
                self.reminder_title_edit.clear()
            if hasattr(self, "reminder_widget") and self.reminder_widget:
                self.reminder_widget.hide()
            if hasattr(self, "sub_pill") and self.sub_pill and hasattr(self.sub_pill, "btn_reminders"):
                self.sub_pill.btn_reminders.setActive(False)

        # 8. Exit App Search mode
        if getattr(self, "app_search_in_notch", False) and entering_mode != "app_search":
            self.app_search_in_notch = False
            if hasattr(self, "app_search_widget") and self.app_search_widget:
                self.app_search_widget.hide()
                self.app_search_widget.reset_state()

        # 8b. Exit Weather mode
        if (getattr(self, "weather_in_notch", False) or entering_mode == "media") and entering_mode != "weather":
            self.weather_in_notch = False
            if hasattr(self, "weather_widget") and self.weather_widget:
                self.weather_widget.hide()
            if hasattr(self, "weather_collapse_timer"):
                self.weather_collapse_timer.stop()
            if hasattr(self, "sub_pill") and self.sub_pill and hasattr(self.sub_pill, "btn_weather"):
                self.sub_pill.btn_weather.setActive(False)

        # 8c. Exit Hardware Monitor mode
        if (getattr(self, "hardware_in_notch", False) or entering_mode == "media") and entering_mode != "hardware":
            self.hardware_in_notch = False
            if hasattr(self, "hardware_widget") and self.hardware_widget:
                self.hardware_widget.hide()
            if hasattr(self, "hardware_collapse_timer"):
                self.hardware_collapse_timer.stop()
            if hasattr(self, "sub_pill") and self.sub_pill and hasattr(self.sub_pill, "btn_hardware"):
                self.sub_pill.btn_hardware.setActive(False)

        # Pages belong to the plain State 2 hover only, so no stage may inherit
        # a Weather/Hardware page that was active before it took over.
        self.notch_page = 0
        self.page_dot_rects = []
        self._set_dashboard_visible(False)

        # 8d. Exit Calendar mode
        if getattr(self, "calendar_in_notch", False) and entering_mode != "calendar":
            self.calendar_in_notch = False
            if hasattr(self, "calendar_widget") and self.calendar_widget:
                self.calendar_widget.hide()
            if hasattr(self, "calendar_collapse_timer"):
                self.calendar_collapse_timer.stop()

        # 8e. Exit Bucket stage
        if getattr(self, "bucket_in_notch", False) and entering_mode != "bucket":
            self.bucket_in_notch = False
            self._drag_over = False
            if hasattr(self, "bucket_widget") and self.bucket_widget:
                self.bucket_widget.set_dragging(False)
                self.bucket_widget.hide()
            if hasattr(self, "bucket_collapse_timer"):
                self.bucket_collapse_timer.stop()

        # 8f. Exit Ticky Drop stage
        if getattr(self, "ticky_drop_in_notch", False) and entering_mode != "ticky_drop":
            self.ticky_drop_in_notch = False
            if hasattr(self, "ticky_drop_widget") and self.ticky_drop_widget:
                self.ticky_drop_widget.hide()
            if hasattr(self, "ticky_drop_service") and self.ticky_drop_service:
                self.ticky_drop_service.stop_server()

        # 8g. Exit Brightness stage
        if getattr(self, "brightness_in_notch", False) and entering_mode != "brightness":
            self.brightness_in_notch = False
            if hasattr(self, "brightness_widget") and self.brightness_widget:
                self.brightness_widget.hide()
            if hasattr(self, "brightness_collapse_timer"):
                self.brightness_collapse_timer.stop()

        # 8h. Exit Agent Alert stage
        if getattr(self, "agent_alert_in_notch", False) and entering_mode != "agent_alert":
            self.agent_alert_in_notch = False
            if hasattr(self, "agent_alert_widget") and self.agent_alert_widget:
                self.agent_alert_widget.hide()
            if hasattr(self, "agent_alert_restore_timer"):
                self.agent_alert_restore_timer.stop()

        # 0. High priority exit for reminder alert (takes priority over everything)
        if entering_mode == "reminder_alert":
            if getattr(self, "timer_in_notch", False):
                self.timer_in_notch = False
                self.timer_is_running = False
                if hasattr(self, "notch_stopwatch_timer"):
                    self.notch_stopwatch_timer.stop()
                if hasattr(self, "timer_stopped_collapse_timer"):
                    self.timer_stopped_collapse_timer.stop()
            if getattr(self, "dictation_in_notch", False):
                self.dictation_in_notch = False
                if hasattr(self, "dictation_abort_timer"):
                    self.dictation_abort_timer.stop()

        # 8. Exit Reminder Alert mode
        if getattr(self, "active_reminder_alert", None) is not None and entering_mode != "reminder_alert":
            self.active_reminder_alert = None
            self.reminder_dismiss_rect = QRect()
            self.reminder_snooze_rect = QRect()
            self.reminder_done_rect = QRect()
            self.hover_reminder_dismiss = False
            self.hover_reminder_snooze = False
            self.hover_reminder_done = False

        # 9. Exit Update Alert mode (a due reminder outranks an available update)
        if getattr(self, "active_update_alert", None) is not None and entering_mode != "update_alert":
            self._clear_update_alert_state()

    def _clear_update_alert_state(self):
        """Resets update alert presentation without touching geometry."""
        self.active_update_alert = None
        self.update_alert_status = "available"
        self.update_alert_detail = ""
        self.update_now_rect = QRect()
        self.update_later_rect = QRect()
        self.hover_update_now = False
        self.hover_update_later = False

    def toggle_notch_timer_standalone(self):
        """Spawns standalone timer in the notch (replacing task if present). Does NOT auto-start."""
        self._exit_conflicting_modes("timer")
        if self.timer_in_notch and self.timer_task_title is None and not self.timer_is_running:
            if getattr(self, "media_in_notch", False):
                self.drop_timer_row()
                return
            self.collapse_to_idle(force=True)
            return

        if hasattr(self, "sub_pill") and self.sub_pill:
            self.sub_pill.set_vertical_mode(False)

        self.timer_in_notch = True
        self.timer_task_title = None
        self.timer_is_running = False
        self.timer_ms = 0
        self.timer_time_peek_active = False
        self.notch_stopwatch_timer.stop()
        self.timer_peek_scheduler.stop()
        self.timer_peek_restore_timer.stop()
        if hasattr(self, "timer_stopped_collapse_timer"):
            self.timer_stopped_collapse_timer.start(5000)
        self._is_hovered = True
        self.cancel_idle_animations()
        self.update_notch_timer_geometry()
        self.ensure_stays_on_top()
        self.update()

    def toggle_notch_timer_playback(self):
        """Toggle play/pause for active timer in notch."""
        self.timer_is_running = not self.timer_is_running
        if self.timer_is_running:
            if hasattr(self, "timer_stopped_collapse_timer"):
                self.timer_stopped_collapse_timer.stop()
            self.notch_stopwatch_timer.start(1000)
            self.timer_peek_scheduler.start(random.randint(12000, 20000))
        else:
            self.notch_stopwatch_timer.stop()
            self.timer_peek_scheduler.stop()
            self.timer_peek_restore_timer.stop()
            self.timer_time_peek_active = False
            # When stopped, return back to ground stage after 2.5s delay resetting the timer
            if hasattr(self, "timer_stopped_collapse_timer"):
                self.timer_stopped_collapse_timer.start(2500)

        if self.timer_task_title:
            self.is_active_focus = self.timer_is_running
            if self.main_window and hasattr(self.main_window, "toolbar") and self.main_window.toolbar:
                if self.timer_is_running:
                    self.main_window.toolbar.start_stopwatch_for_task()
                else:
                    self.main_window.toolbar.stop_stopwatch()

        self.update_notch_timer_geometry()
        self.ensure_stays_on_top()
        self.update()

    def restart_notch_timer(self):
        """Restart timer back to 00:00:00."""
        self.timer_ms = 0
        if not self.timer_is_running:
            if hasattr(self, "timer_stopped_collapse_timer"):
                self.timer_stopped_collapse_timer.start(2500)
        self.ensure_stays_on_top()
        self.update()

    def update_notch_timer_geometry(self):
        """Resize notch to fit active timer and controls smoothly."""
        if getattr(self, "is_creating_reminder", False) and getattr(self, "reminders_in_notch", False):
            # Reminder creation owns the geometry while it is open
            self.ensure_stays_on_top()
            return
        target_w = self.calc_notch_timer_width()
        target_h = self.expanded_row_height()
        if self.is_creating_task:
            target_h = max(104, target_h)
        self.animate_to(target_w, target_h)
        if hasattr(self, "sub_pill") and self.sub_pill:
            self.sub_pill._refresh_active_highlights()
        self.ensure_stays_on_top()

    # ------------------------------------------------------------------
    # Clock style (classic / casio / minimal / neon)
    # ------------------------------------------------------------------
    CLOCK_STYLE_SPECS = {
        "classic": {},
        "casio":   {"time_family": "DSEG7 Classic", "time_weight": QFont.Weight.Normal,
                    "time_scale": 0.78, "accent": True, "date_spacing": 2.0,
                    "date_format": "ddd  MMM d"},
        "minimal": {"show_date": False},
        "neon":    {"accent": True},
    }

    def clock_style_spec(self):
        """Resolve the selected clock style into drawing attributes."""
        spec = {
            "time_family": config.load_font_family("DM Sans"),
            "time_weight": QFont.Weight.Bold,
            "time_scale": 1.0,
            "accent": False,
            "show_date": True,
            "date_format": "ddd, MMM d",
            "date_spacing": 0.5,
        }
        spec.update(self.CLOCK_STYLE_SPECS.get(theme.CLOCK_STYLE, {}))
        return spec

    def make_clock_fonts(self, time_pt, date_pt):
        """Time and date fonts for the current clock style."""
        spec = self.clock_style_spec()
        family = config.load_font_family("DM Sans")

        font_time = QFont()
        font_time.setFamilies([spec["time_family"], family, "Segoe UI", "Arial", "sans-serif"])
        font_time.setPointSizeF(time_pt * spec["time_scale"])
        font_time.setWeight(spec["time_weight"])

        font_date = QFont()
        font_date.setFamilies([family, "Segoe UI", "Arial", "sans-serif"])
        font_date.setPointSizeF(date_pt)
        font_date.setWeight(QFont.Weight.Medium)
        font_date.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, spec["date_spacing"])
        return font_time, font_date

    def clock_time_string(self, now, use_24h, show_sec):
        if show_sec:
            return now.toString("HH:mm:ss" if use_24h else "hh:mm:ss AP")
        return now.toString("HH:mm" if use_24h else "hh:mm AP")

    def clock_date_visible(self, spec=None):
        return (spec or self.clock_style_spec())["show_date"] and config.load_show_date(True)

    def clock_date_string(self, now, spec=None):
        return now.toString((spec or self.clock_style_spec())["date_format"]).upper()

    def clock_time_color(self, accent_color, opacity=None, spec=None):
        color = QColor(accent_color) if (spec or self.clock_style_spec())["accent"] else QColor(theme.TEXT_PRIMARY)
        if opacity is not None:
            color.setAlphaF(opacity)
        return color

    def calc_time_box_width(self):
        """Calculates width of the [Time + Date Box] widget."""
        font_time, font_date = self.make_clock_fonts(10, 8)
        spec = self.clock_style_spec()

        now = QDateTime.currentDateTime()
        use_24h = config.load_use_24h(True)
        show_sec = config.load_show_seconds(True)
        show_date = self.clock_date_visible(spec)

        time_str = self.clock_time_string(now, use_24h, show_sec)
        full_date = self.clock_date_string(now, spec)

        fm_time = QFontMetrics(font_time)
        w_time = float(fm_time.horizontalAdvance(time_str))
        fm_date = QFontMetrics(font_date)
        w_date = float(fm_date.horizontalAdvance(full_date)) if show_date else 0.0

        show_box = theme.CLOCK_BOX_BG
        time_content_w = max(w_time, w_date)
        return (time_content_w + 16.0) if show_box else time_content_w

    def calc_notch_timer_width(self):
        """Calculate dynamic width for notch when timer is displayed."""
        show_time = ((not self.timer_is_running) or self.timer_time_peek_active) and not getattr(self, "is_creating_reminder", False)
        time_box_w = self.calc_time_box_width() if show_time else 0.0

        gap_elements = 10.0
        margin_x = 15.0

        font_family = config.load_font_family("DM Sans")
        font_time, _ = self.make_clock_fonts(10, 8)
        fm_timer = QFontMetrics(font_time)
        timer_time_str = self.get_formatted_timer_time()
        w_timer_text = float(fm_timer.horizontalAdvance(timer_time_str))

        if self.timer_task_title:
            font_task = QFont()
            font_task.setFamilies([font_family, "Segoe UI", "Arial", "sans-serif"])
            font_task.setPointSize(9)
            font_task.setWeight(QFont.Weight.Medium)
            fm_task = QFontMetrics(font_task)
            max_task_text_w = 180.0
            elided = fm_task.elidedText(self.timer_task_title, Qt.TextElideMode.ElideRight, int(max_task_text_w))
            w_task_text = float(fm_task.horizontalAdvance(elided))

            cb_size = 18.0
            cb_gap = 10.0
            play_size = 20.0
            restart_size = 18.0
            card_pad_h = 11.0
            card_w = card_pad_h + cb_size + cb_gap + w_task_text + 8.0 + w_timer_text + 6.0 + restart_size + 6.0 + play_size + card_pad_h
        else:
            play_size = 20.0
            restart_size = 18.0
            card_pad_h = 11.0
            card_w = card_pad_h + play_size + 6.0 + restart_size + 8.0 + w_timer_text + card_pad_h

        capsule_w = 184.0
        add_btn_size = 28.0

        add_w = capsule_w if self.add_expanded else add_btn_size
        total_content_w = (time_box_w + gap_elements if show_time else 0.0) + card_w + gap_elements + add_w
        total_w = int(total_content_w + (margin_x * 2.0))

        if self.notes_in_notch and not getattr(self, "empty_notes_showing", False):
            return int(max(570, total_w + 40))
        if self.is_creating_note:
            return int(max(480, total_w + 50))

        min_w = 330 if self.add_expanded else 160
        if getattr(self, "media_in_notch", False):
            # [15] timer row [16] media block [20] — mirrors the combined row painting
            return int(total_content_w + margin_x + self.MEDIA_TIMER_GAP + self.media_block_width() + self.MEDIA_EDGE_MARGIN)
        return int(max(min_w, total_w))

    def calc_expanded_width(self):
        """Calculates dynamic notch width based on the active task title and clock style."""
        if self.notes_in_notch and not getattr(self, "empty_notes_showing", False):
            return 570
        if self.is_creating_note:
            return 480
        if self.timer_in_notch:
            return self.calc_notch_timer_width()

        font_family = config.load_font_family("DM Sans")

        font_time, font_date = self.make_clock_fonts(10, 8)

        font_task = QFont()
        font_task.setFamilies([font_family, "Segoe UI", "Arial", "sans-serif"])
        font_task.setPointSize(9)
        font_task.setWeight(QFont.Weight.Medium)

        now = QDateTime.currentDateTime()
        use_24h = config.load_use_24h(True)
        show_sec = config.load_show_seconds(True)
        show_date = self.clock_date_visible()

        time_str = self.clock_time_string(now, use_24h, show_sec)
        full_date = self.clock_date_string(now)

        fm_time = QFontMetrics(font_time)
        w_time = float(fm_time.horizontalAdvance(time_str))

        fm_date = QFontMetrics(font_date)
        w_date = float(fm_date.horizontalAdvance(full_date)) if show_date else 0.0

        show_box = theme.CLOCK_BOX_BG
        time_content_w = max(w_time, w_date)
        time_box_w = (time_content_w + 16.0) if show_box else time_content_w

        add_btn_size = 28.0
        margin_x = 15.0
        gap_elements = 10.0

        if self.current_random_task:
            fm_task = QFontMetrics(font_task)
            display_task = self.current_random_task
            max_task_text_w = 220.0
            elided_task = fm_task.elidedText(display_task, Qt.TextElideMode.ElideRight, int(max_task_text_w))
            w_task_text = float(fm_task.horizontalAdvance(elided_task))

            cb_size = 18.0
            cb_gap = 10.0
            play_size = 20.0
            play_gap = 10.0
            card_pad_h = 11.0

            task_card_w = card_pad_h + cb_size + cb_gap + w_task_text + play_gap + play_size + card_pad_h
            total_content_w = time_box_w + gap_elements + task_card_w + gap_elements + add_btn_size
            target_w = int(total_content_w + (margin_x * 2.0))
            return max(200, target_w)
        else:
            total_content_w = time_box_w + gap_elements + add_btn_size
            target_w = int(total_content_w + (margin_x * 2.0))
            return max(160, target_w)

    def _on_reminder_title_return(self):
        if hasattr(self, "reminder_widget") and self.reminder_widget and hasattr(self.reminder_widget, "creator"):
            self.reminder_widget.creator._on_confirm()

    def calc_add_expanded_width(self):
        """Calculates notch width when Add button is expanded into capsule [Task] [Note] [Reminder] [x]."""
        if getattr(self, "empty_reminders_showing", False):
            return max(260, self.calc_expanded_width())
        if self.notes_in_notch:
            if getattr(self, "empty_notes_showing", False):
                return max(260, self.calc_expanded_width())
            return 570
        if self.is_creating_note:
            return 480
        if self.timer_in_notch:
            return self.calc_notch_timer_width()

        font_time, font_date = self.make_clock_fonts(10, 8)

        now = QDateTime.currentDateTime()
        use_24h = config.load_use_24h(True)
        show_sec = config.load_show_seconds(True)
        show_date = self.clock_date_visible()

        time_str = self.clock_time_string(now, use_24h, show_sec)
        full_date = self.clock_date_string(now)

        fm_time = QFontMetrics(font_time)
        w_time = float(fm_time.horizontalAdvance(time_str))
        fm_date = QFontMetrics(font_date)
        w_date = float(fm_date.horizontalAdvance(full_date)) if show_date else 0.0

        show_box = theme.CLOCK_BOX_BG
        time_content_w = max(w_time, w_date)
        time_box_w = (time_content_w + 16.0) if show_box else time_content_w

        capsule_w = 184.0
        gap_elements = 12.0
        margin_x = 15.0

        total_content_w = time_box_w + gap_elements + capsule_w
        target_w = int(total_content_w + (margin_x * 2.0))
        return max(280, target_w)

    def update_task_input_geometry(self):
        margin_x = 22
        input_card_w = self.width() - (margin_x * 2)
        cb_x = margin_x + 14
        edit_x = cb_x + 18 + 10
        edit_w = input_card_w - (edit_x - margin_x) - 14
        self.task_input_edit.setGeometry(edit_x, 60, max(50, edit_w), 28)

    def update_note_input_geometry(self):
        margin_x = 22
        card_w = self.width() - (margin_x * 2)
        edit_x = margin_x + 12
        edit_w = card_w - 24
        edit_y = 56
        edit_h = max(30, self.height() - edit_y - 16)
        self.note_input_edit.setGeometry(edit_x, edit_y, max(50, edit_w), edit_h)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.is_creating_task:
            self.update_task_input_geometry()
        if self.is_creating_note:
            self.update_note_input_geometry()
        if getattr(self, "ai_chat_in_notch", False):
            self.update_ai_chat_geometry()
        if getattr(self, "reminders_in_notch", False):
            self.update_reminder_geometry()
        if getattr(self, "media_in_notch", False):
            if hasattr(self, "weather_widget") and self.weather_widget:
                self.weather_widget.hide()
            if hasattr(self, "hardware_widget") and self.hardware_widget:
                self.hardware_widget.hide()
        else:
            if getattr(self, "notch_page", 0) == 1 and hasattr(self, "weather_widget") and self.weather_widget.isVisible():
                self.update_weather_geometry()
            if getattr(self, "notch_page", 0) == 2 and hasattr(self, "hardware_widget") and self.hardware_widget.isVisible():
                self.update_hardware_geometry()
        if getattr(self, "calendar_in_notch", False) and hasattr(self, "calendar_widget") and self.calendar_widget.isVisible():
            self.update_calendar_geometry()
        if hasattr(self, "dashboard_widget") and self.dashboard_widget and self.dashboard_widget.isVisible():
            self.update_dashboard_geometry()
        if getattr(self, "bucket_in_notch", False) and hasattr(self, "bucket_widget") and self.bucket_widget.isVisible():
            self.update_bucket_geometry()
        if getattr(self, "ticky_drop_in_notch", False) and hasattr(self, "ticky_drop_widget") and self.ticky_drop_widget.isVisible():
            self.update_ticky_drop_geometry()
        if getattr(self, "brightness_in_notch", False) and hasattr(self, "brightness_widget") and self.brightness_widget.isVisible():
            self.update_brightness_geometry()
        if getattr(self, "agent_alert_in_notch", False) and hasattr(self, "agent_alert_widget") and self.agent_alert_widget.isVisible():
            self.update_agent_alert_geometry()

    def _suspend_reminders_list_for_creation(self):
        """Hide the reminders list child while a task/note editor owns the extended area."""
        if getattr(self, "reminders_in_notch", False) and not getattr(self, "is_creating_reminder", False) \
                and not getattr(self, "empty_reminders_showing", False):
            self._reminders_list_suspended = True
            if hasattr(self, "reminder_widget") and self.reminder_widget:
                self.reminder_widget.hide()

    def _restore_reminders_list(self):
        """Put the reminders list back after a creation flow opened over it."""
        if not getattr(self, "_reminders_list_suspended", False):
            return
        self._reminders_list_suspended = False
        if not getattr(self, "reminders_in_notch", False) or getattr(self, "is_creating_reminder", False) \
                or getattr(self, "empty_reminders_showing", False):
            return
        if hasattr(self, "reminder_widget") and self.reminder_widget:
            self.reminder_widget.show()
            self.reminder_widget.show_list()
        self.update_reminder_geometry()

    def _open_list_stage_size(self):
        """Size of an open tasks/reminders list when the add capsule overlays the header row.

        Returns None when no list stage needs its height preserved.
        """
        if getattr(self, "reminders_in_notch", False) and not getattr(self, "is_creating_reminder", False):
            if getattr(self, "empty_reminders_showing", False):
                # Keep the "No reminders available" line visible under the capsule
                return (max(self.calc_add_expanded_width(), self.calc_expanded_width()), 84)
            return (max(self.calc_add_expanded_width(), self.calc_expanded_width(), 380),
                    self._calc_reminders_notch_height())
        if self.tasks_in_notch and not (self.is_creating_task or self.is_creating_note):
            return (max(self.calc_add_expanded_width(), self.calc_expanded_width(), 380),
                    self._calc_tasks_notch_height())
        return None

    def _route_add_click(self, pos):
        """Handle a click on the add button or the expanded capsule. True when consumed."""
        if self.add_expanded:
            if self.add_toggle_rect.contains(pos):
                self.collapse_add_mode()
                return True
            if self.sub_task_rect.contains(pos):
                self.start_notch_task_creation()
                return True
            if self.sub_note_rect.contains(pos):
                self.start_notch_note_creation()
                return True
            if self.sub_reminder_rect.contains(pos):
                self.start_notch_reminder_creation()
                return True
            return False
        if self.add_btn_rect.contains(pos):
            self.expand_add_mode()
            return True
        return False

    def _add_capsule_hover(self, pos):
        """Hover flags for the add button and its capsule; True when a control is under the cursor."""
        if not self.add_expanded:
            in_add = self.add_btn_rect.contains(pos)
            if in_add != self.hover_add_btn:
                self.hover_add_btn = in_add
                self.update()
            return in_add

        new_sub_task = self.sub_task_rect.contains(pos)
        new_sub_note = self.sub_note_rect.contains(pos)
        new_sub_reminder = self.sub_reminder_rect.contains(pos)
        new_toggle = self.add_toggle_rect.contains(pos)
        if (new_sub_task != self.hover_sub_task or new_sub_note != self.hover_sub_note or
                new_sub_reminder != self.hover_sub_reminder or new_toggle != self.hover_add_btn):
            self.hover_sub_task = new_sub_task
            self.hover_sub_note = new_sub_note
            self.hover_sub_reminder = new_sub_reminder
            self.hover_add_btn = new_toggle
            self.update()
        return new_sub_task or new_sub_note or new_sub_reminder or new_toggle

    def expand_add_mode(self):
        self.unhover_collapse_timer.stop()
        if getattr(self, "notch_page", 0) != 0:
            # The capsule is State-2 page 0 content: drop out of Weather/Hardware first
            self.set_notch_page(0)
        self.add_expanded = True
        self._set_dashboard_visible(False)
        self.add_expand_anim.stop()
        self.add_expand_anim.setStartValue(self._add_expand_progress)
        self.add_expand_anim.setEndValue(1.0)
        self.add_expand_anim.start()
        stage = None if self.timer_in_notch else self._open_list_stage_size()
        if stage:
            self.animate_to(stage[0], stage[1])
            return
        target_w = self.calc_notch_timer_width() if self.timer_in_notch else self.calc_add_expanded_width()
        self.animate_to(target_w, self.expanded_row_height())

    def collapse_add_mode(self):
        self.unhover_collapse_timer.stop()
        self.add_expanded = False
        self.is_creating_task = False
        self.is_creating_note = False
        self.hover_sub_reminder = False
        self.sub_reminder_rect = QRect()
        self.editing_note_index = None
        self.hover_note_tick = False
        self.hover_note_cross = False
        self.hover_note_delete = False
        self.note_tick_rect = QRect()
        self.note_cross_rect = QRect()
        self.note_delete_rect = QRect()
        self.task_input_edit.hide()
        self.task_input_edit.clear()
        self.note_input_edit.hide()
        self.note_input_edit.clear()
        self.add_expand_anim.stop()
        self.add_expand_anim.setStartValue(self._add_expand_progress)
        self.add_expand_anim.setEndValue(0.0)
        self.add_expand_anim.start()
        self._restore_reminders_list()
        stage = None if self.timer_in_notch else self._open_list_stage_size()
        if stage:
            # Back to the list the capsule was opened over; show the newest rows first
            self.notch_task_scroll = 0.0
            self.animate_to(stage[0], stage[1])
        elif self.timer_in_notch:
            self.animate_to(self.calc_notch_timer_width(), self.expanded_row_height())
        else:
            # Plain State 2 again, which now means the dashboard returns with it
            self.set_notch_page(0)
        self._resume_suspended_media()

    def start_notch_task_creation(self):
        self.unhover_collapse_timer.stop()
        self._suspend_media_for_creation()
        self._suspend_reminders_list_for_creation()
        self.is_creating_task = True
        self.is_creating_note = False
        self.notes_in_notch = False
        self.note_input_edit.hide()
        target_h = 104
        base_w = self.calc_notch_timer_width() if self.timer_in_notch else self.calc_add_expanded_width()
        target_w = max(420, base_w)
        self.animate_to(target_w, target_h)
        self.update_task_input_geometry()
        self.task_input_edit.show()
        self.task_input_edit.setFocus()

    def submit_notch_task(self):
        self.unhover_collapse_timer.stop()
        text = self.task_input_edit.text().strip()
        if text:
            if self.main_window and hasattr(self.main_window, "tasks"):
                if text not in self.main_window.tasks:
                    self.main_window.tasks.insert(0, text)
                    config.save_tasks(self.main_window.tasks)
                    self.main_window.update_tasks_view()
            else:
                tasks = config.load_tasks()
                if text not in tasks:
                    tasks.insert(0, text)
                    config.save_tasks(tasks)
            self.current_random_task = text
        self.collapse_add_mode()

    def cancel_notch_task(self):
        self.collapse_add_mode()

    def start_notch_note_creation(self):
        """Expand notch vertically and horizontally for inline note creation with combined tick/cross pill."""
        self.unhover_collapse_timer.stop()
        self._suspend_media_for_creation()
        self._suspend_reminders_list_for_creation()
        self.is_creating_task = False
        self.is_creating_note = True
        self.editing_note_index = None
        self.notes_in_notch = False
        self.task_input_edit.hide()
        self.note_input_edit.clear()
        self.note_input_edit.setPlaceholderText("Write your note here... (Ctrl+Enter to save)")
        target_h = 154
        base_w = self.calc_notch_timer_width() if self.timer_in_notch else self.calc_add_expanded_width()
        target_w = max(480, base_w + 50)
        self.animate_to(target_w, target_h)
        self.update_note_input_geometry()
        self.note_input_edit.show()
        self.note_input_edit.setFocus()

    def start_notch_note_editing(self, index, text):
        """Expand notch vertically and horizontally to edit existing note inline with combined tick/cross pill."""
        self.unhover_collapse_timer.stop()
        self.is_creating_task = False
        self.is_creating_note = True
        self.editing_note_index = index
        self.notes_in_notch = False
        self.task_input_edit.hide()
        self.note_input_edit.setPlaceholderText("Edit your note... (Ctrl+Enter to save)")
        self.note_input_edit.setPlainText(text)
        cursor = self.note_input_edit.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.End)
        self.note_input_edit.setTextCursor(cursor)
        target_h = 154
        base_w = self.calc_notch_timer_width() if self.timer_in_notch else self.calc_add_expanded_width()
        target_w = max(480, base_w + 50)
        self.animate_to(target_w, target_h)
        self.update_note_input_geometry()
        self.note_input_edit.show()
        self.note_input_edit.setFocus()

    def submit_notch_note(self):
        """Save active note from notch inline editor (new or edited) to config/main_window."""
        self.unhover_collapse_timer.stop()
        text = self.note_input_edit.toPlainText().strip()
        editing_idx = getattr(self, "editing_note_index", None)

        if text:
            if editing_idx is not None:
                # Update existing note at editing_idx
                if self.main_window and hasattr(self.main_window, "notes"):
                    if 0 <= editing_idx < len(self.main_window.notes):
                        self.main_window.notes[editing_idx] = text
                        config.save_notes(self.main_window.notes)
                        if hasattr(self.main_window, "update_tasks_view"):
                            self.main_window.update_tasks_view()
                        elif hasattr(self.main_window, "update_pagination"):
                            self.main_window.update_pagination()
                else:
                    notes = config.load_notes()
                    if 0 <= editing_idx < len(notes):
                        notes[editing_idx] = text
                        config.save_notes(notes)
            else:
                # Add new note
                if self.main_window and hasattr(self.main_window, "notes"):
                    if text not in self.main_window.notes:
                        self.main_window.notes.insert(0, text)
                        config.save_notes(self.main_window.notes)
                        if hasattr(self.main_window, "update_tasks_view"):
                            self.main_window.update_tasks_view()
                        elif hasattr(self.main_window, "update_pagination"):
                            self.main_window.update_pagination()
                else:
                    notes = config.load_notes()
                    if text not in notes:
                        notes.insert(0, text)
                        config.save_notes(notes)

        self.editing_note_index = None
        self.hover_note_tick = False
        self.hover_note_cross = False
        self.hover_note_delete = False
        self.note_tick_rect = QRect()
        self.note_cross_rect = QRect()
        self.note_delete_rect = QRect()
        self.note_input_edit.hide()
        self.note_input_edit.clear()

        if editing_idx is not None:
            self.show_notes_in_notch()
        else:
            self.collapse_add_mode()

    def cancel_notch_note(self):
        """Cancel inline note creation or editing without saving."""
        editing_idx = getattr(self, "editing_note_index", None)
        self.editing_note_index = None
        self.hover_note_tick = False
        self.hover_note_cross = False
        self.hover_note_delete = False
        self.note_tick_rect = QRect()
        self.note_cross_rect = QRect()
        self.note_delete_rect = QRect()
        self.note_input_edit.hide()
        self.note_input_edit.clear()

        if editing_idx is not None:
            self.show_notes_in_notch()
        else:
            self.collapse_add_mode()

    def delete_notch_note(self):
        """Delete currently edited note from storage and return to notes view in notch."""
        self.unhover_collapse_timer.stop()
        editing_idx = getattr(self, "editing_note_index", None)
        if editing_idx is not None:
            if self.main_window and hasattr(self.main_window, "notes"):
                if 0 <= editing_idx < len(self.main_window.notes):
                    self.main_window.notes.pop(editing_idx)
                    config.save_notes(self.main_window.notes)
                    if hasattr(self.main_window, "update_tasks_view"):
                        self.main_window.update_tasks_view()
                    elif hasattr(self.main_window, "update_pagination"):
                        self.main_window.update_pagination()
            else:
                notes = config.load_notes()
                if 0 <= editing_idx < len(notes):
                    notes.pop(editing_idx)
                    config.save_notes(notes)

        self.editing_note_index = None
        self.hover_note_tick = False
        self.hover_note_cross = False
        self.hover_note_delete = False
        self.note_tick_rect = QRect()
        self.note_cross_rect = QRect()
        self.note_delete_rect = QRect()
        self.note_input_edit.hide()
        self.note_input_edit.clear()
        self.show_notes_in_notch()

    # Fixed layout constants for tasks-in-notch
    TASK_VISIBLE_ROWS = 3
    TASK_ITEM_H = 38.0
    TASK_GAP = 6.0
    TASK_EXT_TOP = 58.0
    TASK_ROW_TOP = TASK_EXT_TOP + 5.0

    def _tasks_pitch(self):
        return self.TASK_ITEM_H + self.TASK_GAP

    def _tasks_viewport_height(self):
        """Height of the always-visible scroll window — exactly TASK_VISIBLE_ROWS rows."""
        n = self.TASK_VISIBLE_ROWS
        return n * self.TASK_ITEM_H + (n - 1) * self.TASK_GAP

    def _tasks_content_height(self, count):
        if count <= 0:
            return 0.0
        return count * self.TASK_ITEM_H + (count - 1) * self.TASK_GAP

    def _tasks_max_scroll(self, all_tasks=None):
        if all_tasks is None:
            all_tasks = self._get_tasks_list()
        return max(0.0, self._tasks_content_height(len(all_tasks)) - self._tasks_viewport_height())

    def _calc_tasks_notch_height(self, all_tasks=None):
        """Notch height for the tasks stage — fixed at three visible rows, extras scroll."""
        if all_tasks is None:
            all_tasks = self._get_tasks_list()
        if not all_tasks:
            return int(self.TASK_EXT_TOP + 42.0)
        return int(self.TASK_ROW_TOP + self._tasks_viewport_height() + 14.0)

    def _update_tasks_notch_geometry(self, all_tasks=None):
        target_h = self._calc_tasks_notch_height(all_tasks)
        target_w = max(self.calc_expanded_width(), 380)
        self.animate_to(target_w, target_h)

    def _scroll_tasks_notch(self, delta_px):
        """Slide the tasks list by delta_px; positive scrolls toward the older tasks below."""
        max_scroll = self._tasks_max_scroll()
        new_scroll = max(0.0, min(max_scroll, self.notch_task_scroll + delta_px))
        if abs(new_scroll - self.notch_task_scroll) < 0.01:
            return
        self.notch_task_scroll = new_scroll
        self.update()

    def show_tasks_in_notch(self):
        """Expands notch to show tasks below the header in a fixed three-row window; extra tasks scroll."""
        self._exit_conflicting_modes("tasks")
        self.unhover_collapse_timer.stop()
        self.is_creating_task = False
        self.is_creating_note = False
        self.task_input_edit.hide()
        self.note_input_edit.hide()
        self._is_hovered = True
        self.cancel_idle_animations()
        self.tasks_in_notch = True
        self.notch_task_scroll = 0.0
        self.notch_task_rects = []
        self.notch_task_cb_rects = []
        self.hovered_task_idx = None
        self.hovered_task_cb_idx = None

        all_tasks = self._get_tasks_list()
        self._update_tasks_notch_geometry(all_tasks)
        if hasattr(self, "sub_pill") and self.sub_pill:
            self.sub_pill.set_vertical_mode(False)
            self.sub_pill.show()
            self.sub_pill.recenter_under_notch()
        self.update()

    def _get_tasks_list(self):
        if self.main_window and hasattr(self.main_window, "tasks"):
            return list(self.main_window.tasks)
        return config.load_tasks()

    def show_notes_in_notch(self):
        """Expands notch to show notes 3 in a row below the header elements, or a slight vertical extension if no notes."""
        self._exit_conflicting_modes("notes")
        self.unhover_collapse_timer.stop()
        if hasattr(self, "empty_notes_restore_timer"):
            self.empty_notes_restore_timer.stop()

        all_notes = self.get_notes_list()
        self.is_creating_task = False
        self.is_creating_note = False
        self.task_input_edit.hide()
        self.note_input_edit.hide()
        self.notch_notes_page = 0
        self.copied_note_idx = None
        self._is_hovered = True
        self.cancel_idle_animations()

        base_w = self.calc_notch_timer_width() if self.timer_in_notch else self.calc_expanded_width()
        self.notes_in_notch = True

        if len(all_notes) == 0:
            # If no saved notes: don't expand completely! Just extend vertically a little (h=84)
            # and show plain "No notes available", then return back to hover state after 2.2 seconds.
            self.empty_notes_showing = True
            target_h = 84
            target_w = max(260, base_w)
            self.animate_to(target_w, target_h)
            self.empty_notes_restore_timer.start(2200)
        else:
            self.empty_notes_showing = False
            target_h = 176
            target_w = max(570, base_w + 40)
            self.animate_to(target_w, target_h)
            if hasattr(self, "sub_pill") and self.sub_pill:
                self.sub_pill.set_vertical_mode(False)
                self.sub_pill.show()
                self.sub_pill.recenter_under_notch()

        self.update()

    def _restore_from_empty_notes(self):
        """Restores notch back to hover state (if cursor is still hovering) or idle ground state (if cursor is outside)."""
        self.empty_notes_showing = False
        self.notes_in_notch = False
        if hasattr(self, "sub_pill") and self.sub_pill:
            self.sub_pill.set_vertical_mode(False)
        cursor_pos = QCursor.pos()
        notch_contains = self.geometry().contains(cursor_pos)
        sub_pill_contains = self.sub_pill.geometry().contains(cursor_pos) if (hasattr(self, "sub_pill") and self.sub_pill.isVisible()) else False
        if notch_contains or sub_pill_contains:
            self._is_hovered = True
            target_w = self.calc_notch_timer_width() if self.timer_in_notch else self.calc_expanded_width()
            self.animate_to(target_w, self.expanded_row_height())
            self.update()
        else:
            self._is_hovered = False
            if hasattr(self, "sub_pill") and self.sub_pill and self.sub_pill.isVisible():
                self.sub_pill.hide_animated()
            self.collapse_to_idle(force=True)

    def show_voice_answer_in_notch(self, query=""):
        """Compact voice-answer state: spoken query + Ticky reply, no eyes/mode header."""
        self._exit_conflicting_modes("ai_chat")
        self.unhover_collapse_timer.stop()
        if hasattr(self, "sub_pill_hover_timer"):
            self.sub_pill_hover_timer.stop()
        if hasattr(self, "sub_pill_leave_timer"):
            self.sub_pill_leave_timer.stop()
        self.cancel_idle_animations()
        self.is_creating_task = False
        self.is_creating_note = False
        self.task_input_edit.hide()
        self.note_input_edit.hide()
        self.tasks_in_notch = False
        self.notes_in_notch = False
        self.add_expanded = False
        self.ai_chat_in_notch = True
        self.voice_answer_in_notch = True
        self._is_hovered = True

        self.animate_to(480, 240)
        self.update_ai_chat_geometry()
        if hasattr(self, "ai_chat_widget") and self.ai_chat_widget:
            self.ai_chat_widget.hide()
        if hasattr(self, "voice_answer_widget") and self.voice_answer_widget:
            self.voice_answer_widget.show()
            self.voice_answer_widget.reset_conversation()
            if query:
                self.voice_answer_widget.input_field.setText(query)
                QTimer.singleShot(
                    80, lambda q=query: self.voice_answer_widget.send_message(q)
                )
            self.voice_answer_widget.input_field.setFocus()
        if hasattr(self, "sub_pill") and self.sub_pill:
            self.sub_pill.set_vertical_mode(False)
            self.sub_pill.hide()
        self.update()

    def collapse_voice_answer(self):
        """Close the compact voice-answer state and restore the pre-voice notch state."""
        if getattr(self, "_voice_restore_snapshot", None) is not None:
            self._on_voice_auto_return_timeout()
        else:
            self._exit_conflicting_modes("idle")
            self.collapse_to_idle(force=True)

    def show_ai_chat_in_notch(self):
        """Expands notch to show mini AI chat interface with eyes at center top and vertical sub-pill on right."""
        self._exit_conflicting_modes("ai_chat")
        self.unhover_collapse_timer.stop()
        if hasattr(self, "sub_pill_hover_timer"):
            self.sub_pill_hover_timer.stop()
        if hasattr(self, "sub_pill_leave_timer"):
            self.sub_pill_leave_timer.stop()
        self.cancel_idle_animations()
        self.is_creating_task = False
        self.is_creating_note = False
        self.task_input_edit.hide()
        self.note_input_edit.hide()
        self.tasks_in_notch = False
        self.notes_in_notch = False
        self.add_expanded = False
        self.ai_chat_in_notch = True
        self._is_hovered = True

        target_w = 480
        target_h = 240
        self.animate_to(target_w, target_h)
        self.update_ai_chat_geometry()
        if hasattr(self, "voice_answer_widget") and self.voice_answer_widget:
            self.voice_answer_widget.hide()
        if hasattr(self, "ai_chat_widget") and self.ai_chat_widget:
            self.ai_chat_widget.show()
            self.ai_chat_widget.input_field.setFocus()
        if hasattr(self, "sub_pill") and self.sub_pill:
            self.sub_pill.set_vertical_mode(True)
            self.sub_pill.show()
            self.sub_pill.recenter_under_notch()
        self.update()

    def toggle_ai_chat_in_notch(self):
        """Toggle mini AI chat expansion."""
        if getattr(self, "ai_chat_in_notch", False):
            self.collapse_ai_chat()
        else:
            self.show_ai_chat_in_notch()

    def collapse_ai_chat(self):
        """Collapse mini AI chat and restore idle state."""
        self._exit_conflicting_modes("idle")
        if hasattr(self, "sub_pill") and self.sub_pill:
            self.sub_pill.set_vertical_mode(False)
            self.sub_pill.hide_animated()
        self.collapse_to_idle(force=True)

    def start_notch_reminder_creation(self):
        """Called when user clicks [Reminder] in the add expanded capsule."""
        self._suspend_media_for_creation()
        self._exit_conflicting_modes("reminders")
        self.unhover_collapse_timer.stop()
        if hasattr(self, "sub_pill_hover_timer"):
            self.sub_pill_hover_timer.stop()
        if hasattr(self, "sub_pill_leave_timer"):
            self.sub_pill_leave_timer.stop()
        if hasattr(self, "empty_reminders_restore_timer"):
            self.empty_reminders_restore_timer.stop()
        # Freeze timer peek/collapse relayouts so the notch stays fully open
        # at the creation size until the user saves or cancels
        if hasattr(self, "timer_peek_scheduler"):
            self.timer_peek_scheduler.stop()
        if hasattr(self, "timer_peek_restore_timer"):
            self.timer_peek_restore_timer.stop()
        if hasattr(self, "timer_stopped_collapse_timer"):
            self.timer_stopped_collapse_timer.stop()
        self.timer_time_peek_active = False
        self.cancel_idle_animations()
        self.empty_reminders_showing = False
        self.is_creating_task = False
        self.is_creating_note = False
        self.is_creating_reminder = True
        self.tasks_in_notch = False
        self.notes_in_notch = False
        self.task_input_edit.hide()
        self.note_input_edit.hide()
        self.add_expanded = False
        self._reminders_list_suspended = False

        self.reminders_in_notch = True
        self._is_hovered = True

        target_w = 380
        target_h = 148
        self.animate_to(target_w, target_h)
        if hasattr(self, "reminder_widget") and self.reminder_widget:
            self.reminder_widget.show()
            self.reminder_widget.show_creator()
        # Synchronous repaint so reminder_title_area_x (set in paintEvent when a
        # timer is in the notch) is fresh before sizing/positioning the title input
        self.repaint()
        if getattr(self, "timer_in_notch", False):
            area_x = getattr(self, "reminder_title_area_x", 0)
            if area_x > 0:
                # Wide enough for the timer card on the left plus a usable title input
                target_w = max(380, int(area_x) + 220)
                self.animate_to(target_w, target_h)
        self.update_reminder_geometry()
        if hasattr(self, "reminder_title_edit"):
            self.reminder_title_edit.show()
            self.reminder_title_edit.setFocus()
        if hasattr(self, "sub_pill") and self.sub_pill:
            self.sub_pill.set_vertical_mode(False)
            self.sub_pill.show()
            self.sub_pill.recenter_under_notch()
            if hasattr(self.sub_pill, "btn_reminders"):
                self.sub_pill.btn_reminders.setActive(True)
        self.update()

    def _calc_reminders_notch_height(self, active_reminders=None):
        """Calculates dynamic height of the notch based on the number of active reminders."""
        if active_reminders is None:
            active_reminders = [r for r in config.load_reminders() if not r.get("completed", False)]
        if not active_reminders:
            return 84
        k = min(4, len(active_reminders))
        header_h = 58.0
        title_h = 24.0   # "Upcoming reminders" title
        items_h = (k * 34.0) + max(0, (k - 1) * 6.0)
        bottom_pad = 14.0
        return int(header_h + title_h + items_h + bottom_pad)

    def _update_reminders_notch_geometry(self):
        """Dynamically adjusts notch height as reminders are completed or deleted."""
        if not getattr(self, "reminders_in_notch", False) or getattr(self, "is_creating_reminder", False):
            return
        active_reminders = [r for r in config.load_reminders() if not r.get("completed", False)]
        base_w = self.calc_notch_timer_width() if self.timer_in_notch else self.calc_expanded_width()
        if not active_reminders:
            self.empty_reminders_showing = True
            if hasattr(self, "reminder_widget") and self.reminder_widget:
                self.reminder_widget.hide()
            target_h = 84
            target_w = base_w
            self.animate_to(target_w, target_h)
            self.empty_reminders_restore_timer.start(2200)
            if hasattr(self, "sub_pill") and self.sub_pill:
                self.sub_pill.set_vertical_mode(False)
                self.sub_pill.show()
                self.sub_pill.recenter_under_notch()
                if hasattr(self.sub_pill, "btn_reminders"):
                    self.sub_pill.btn_reminders.setActive(True)
        else:
            target_h = self._calc_reminders_notch_height(active_reminders)
            target_w = max(base_w, 380)
            self.animate_to(target_w, target_h)
            self.update_reminder_geometry()

    def show_reminders_in_notch(self):
        """Expands notch to show active reminders list below second hover header, or slightly increases height if none."""
        self._exit_conflicting_modes("reminders")
        self.unhover_collapse_timer.stop()
        if hasattr(self, "sub_pill_hover_timer"):
            self.sub_pill_hover_timer.stop()
        if hasattr(self, "sub_pill_leave_timer"):
            self.sub_pill_leave_timer.stop()
        if hasattr(self, "empty_reminders_restore_timer"):
            self.empty_reminders_restore_timer.stop()
        self.cancel_idle_animations()
        self.is_creating_task = False
        self.is_creating_note = False
        self.is_creating_reminder = False
        self.tasks_in_notch = False
        self.notes_in_notch = False
        self.task_input_edit.hide()
        self.note_input_edit.hide()
        self.add_expanded = False
        if hasattr(self, "reminder_title_edit"):
            self.reminder_title_edit.hide()

        base_w = self.calc_notch_timer_width() if self.timer_in_notch else self.calc_expanded_width()
        self.reminders_in_notch = True
        self._reminders_list_suspended = False
        self._is_hovered = True

        all_reminders = config.load_reminders()
        active_reminders = [r for r in all_reminders if not r.get("completed", False)]

        if len(active_reminders) == 0:
            # From second hovered state: slightly increase notch height (h=84), keep same width, show "No reminders available"
            self.empty_reminders_showing = True
            if hasattr(self, "reminder_widget") and self.reminder_widget:
                self.reminder_widget.hide()
            target_h = 84
            target_w = base_w
            self.animate_to(target_w, target_h)
            self.empty_reminders_restore_timer.start(2200)
            if hasattr(self, "sub_pill") and self.sub_pill:
                self.sub_pill.set_vertical_mode(False)
                self.sub_pill.show()
                self.sub_pill.recenter_under_notch()
                if hasattr(self.sub_pill, "btn_reminders"):
                    self.sub_pill.btn_reminders.setActive(True)
        else:
            self.empty_reminders_showing = False
            target_h = self._calc_reminders_notch_height(active_reminders)
            target_w = max(base_w, 380)
            self.animate_to(target_w, target_h)
            if hasattr(self, "reminder_widget") and self.reminder_widget:
                self.reminder_widget.show()
                self.reminder_widget.show_list()
            self.update_reminder_geometry()
            if hasattr(self, "sub_pill") and self.sub_pill:
                self.sub_pill.set_vertical_mode(False)
                self.sub_pill.show()
                self.sub_pill.recenter_under_notch()
                if hasattr(self.sub_pill, "btn_reminders"):
                    self.sub_pill.btn_reminders.setActive(True)

        self.update()

    def _restore_from_empty_reminders(self):
        """Restores notch after showing 'No reminders available'."""
        if getattr(self, "active_reminder_alert", None) is not None:
            return
        self.empty_reminders_showing = False
        self.reminders_in_notch = False
        self.is_creating_reminder = False
        if hasattr(self, "sub_pill") and self.sub_pill:
            self.sub_pill.set_vertical_mode(False)
            if hasattr(self.sub_pill, "btn_reminders"):
                self.sub_pill.btn_reminders.setActive(False)
        cursor_pos = QCursor.pos()
        notch_contains = self.geometry().contains(cursor_pos)
        sub_pill_contains = self.sub_pill.geometry().contains(cursor_pos) if (hasattr(self, "sub_pill") and self.sub_pill.isVisible()) else False
        if notch_contains or sub_pill_contains:
            self._is_hovered = True
            target_w = self.calc_notch_timer_width() if self.timer_in_notch else self.calc_expanded_width()
            self.animate_to(target_w, self.expanded_row_height())
            self.update()
        else:
            self._is_hovered = False
            if hasattr(self, "sub_pill") and self.sub_pill and self.sub_pill.isVisible():
                self.sub_pill.hide_animated()
            self.collapse_to_idle(force=True)

    def toggle_reminders_in_notch(self):
        if getattr(self, "reminders_in_notch", False):
            self.collapse_reminders()
        else:
            self.show_reminders_in_notch()

    def collapse_reminders(self):
        self.reminders_in_notch = False
        self.is_creating_reminder = False
        self.empty_reminders_showing = False
        if hasattr(self, "empty_reminders_restore_timer"):
            self.empty_reminders_restore_timer.stop()
        if hasattr(self, "reminder_title_edit"):
            self.reminder_title_edit.hide()
            self.reminder_title_edit.clear()
        if hasattr(self, "reminder_widget") and self.reminder_widget:
            self.reminder_widget.hide()
        if hasattr(self, "sub_pill") and self.sub_pill:
            self.sub_pill.set_vertical_mode(False)
            if hasattr(self.sub_pill, "btn_reminders"):
                self.sub_pill.btn_reminders.setActive(False)
        if getattr(self, "timer_in_notch", False) or getattr(self, "timer_is_running", False):
            # A live timer outlives the reminder stage: shrink to the timer row, not to idle
            self.timer_in_notch = True
            self.update_notch_timer_geometry()
        else:
            self.collapse_to_idle(force=True)

        # Reminder creation is over: let a still-running timer resume its peek cycle
        if getattr(self, "timer_is_running", False) and self.timer_in_notch:
            if hasattr(self, "timer_peek_scheduler") and not self.timer_peek_scheduler.isActive():
                self.timer_peek_scheduler.start(random.randint(12000, 20000))

        self._resume_suspended_media()

    def finish_reminder_creation(self):
        """Called after a reminder is saved: exit reminders mode and return to
        ground state (hover state if the cursor is still over the notch/sub-pill)."""
        self.collapse_reminders()
        if getattr(self, "timer_in_notch", False):
            # A timer survives reminder creation: settle back into the timer layout
            self.update_notch_timer_geometry()
            return
        cursor_pos = QCursor.pos()
        notch_contains = self.geometry().contains(cursor_pos)
        sub_pill_contains = self.sub_pill.geometry().contains(cursor_pos) if (hasattr(self, "sub_pill") and self.sub_pill.isVisible()) else False
        if notch_contains or sub_pill_contains:
            self._is_hovered = True
            self.animate_to(self.calc_expanded_width(), self.expanded_row_height())
            self.update()

    def update_reminder_geometry(self):
        is_creating = getattr(self, "is_creating_reminder", False) and not getattr(self, "empty_reminders_showing", False)

        if getattr(self, "reminders_in_notch", False) and is_creating:
            margin_x = 20
            area_x = getattr(self, "reminder_title_area_x", 0)
            if getattr(self, "timer_in_notch", False) and area_x > 0:
                title_x = int(area_x)
            else:
                time_w = float(self.time_box_rect.width()) if (hasattr(self, "time_box_rect") and self.time_box_rect.isValid() and self.time_box_rect.width() > 0) else 75.0
                title_x = int(margin_x + time_w + 10)
            top_cy = 32.0 if self.height() >= 75.0 else 28.0
            title_y = int(top_cy - 18.0)
            title_w = max(100, int(self.width() - title_x - margin_x))
            title_h = 36
            if hasattr(self, "reminder_title_edit"):
                self.reminder_title_edit.setGeometry(title_x, title_y, title_w, title_h)
                self.reminder_title_edit.show()
            top_y = 52
            w = max(100, int(self.width() - (margin_x * 2)))
            h = max(30, int(self.height() - top_y - 10))
            if hasattr(self, "reminder_widget") and self.reminder_widget:
                self.reminder_widget.setGeometry(margin_x, top_y, w, h)
        else:
            if hasattr(self, "reminder_title_edit"):
                self.reminder_title_edit.hide()
            margin_x = 18
            top_y = 58
            w = max(100, int(self.width() - (margin_x * 2)))
            h = max(30, int(self.height() - top_y - 12))
            if hasattr(self, "reminder_widget") and self.reminder_widget:
                self.reminder_widget.setGeometry(margin_x, top_y, w, h)

    def _check_due_reminders(self):
        import datetime
        now = datetime.datetime.now()
        current_date = now.strftime("%Y-%m-%d")
        current_hour = now.hour
        current_minute = now.minute

        reminders = config.load_reminders()
        due_reminder = None
        for r in reminders:
            if not r.get("completed", False) and not r.get("notified", False):
                r_date = r.get("date", "")
                r_hr = r.get("hour", 0)
                r_min = r.get("minute", 0)
                if (r_date < current_date) or (r_date == current_date and (r_hr < current_hour or (r_hr == current_hour and r_min <= current_minute))):
                    due_reminder = r
                    break
        if due_reminder and getattr(self, "active_reminder_alert", None) is None:
            due_reminder["notified"] = True
            config.save_reminders(reminders)
            if hasattr(self, "reminder_widget") and self.reminder_widget:
                self.reminder_widget.reminder_list.reload_reminders()
            self._trigger_reminder_alert(due_reminder)

    def _trigger_reminder_alert(self, reminder_data):
        """Displays attention-grabbing alert in notch when a reminder is due with cover icon, time, title, and Snooze/Done buttons."""
        self._exit_conflicting_modes("reminder_alert")
        self.unhover_collapse_timer.stop()
        if hasattr(self, "sub_pill_hover_timer"):
            self.sub_pill_hover_timer.stop()
        if hasattr(self, "sub_pill_leave_timer"):
            self.sub_pill_leave_timer.stop()
        if hasattr(self, "empty_reminders_restore_timer"):
            self.empty_reminders_restore_timer.stop()
        if hasattr(self, "empty_notes_restore_timer"):
            self.empty_notes_restore_timer.stop()
        if hasattr(self, "timer_stopped_collapse_timer"):
            self.timer_stopped_collapse_timer.stop()
        self.empty_reminders_showing = False
        self.cancel_idle_animations()
        self.wake_to_opaque(duration=150)
        self.active_reminder_alert = reminder_data
        self._is_hovered = True

        # Attention blink animation
        self.blink_progress = 0.8
        QTimer.singleShot(250, lambda: setattr(self, "blink_progress", 0.0))

        # Alert sound
        import sys
        if sys.platform == "win32":
            try:
                import winsound
                winsound.MessageBeep(winsound.MB_ICONEXCLAMATION)
            except Exception:
                pass

        font_family = config.load_font_family("DM Sans")
        f = QFont(font_family, 12, QFont.Weight.Bold)
        rem_title = reminder_data.get("title", "").strip()
        fm = QFontMetrics(f)
        text_w = fm.horizontalAdvance(rem_title)

        needed_w = int(18 + 58 + 14 + text_w + 14 + 84 + 18)
        target_w = max(410, min(560, needed_w))
        target_h = 94
        self.animate_to(target_w, target_h)
        if hasattr(self, "sub_pill") and self.sub_pill:
            self.sub_pill.hide_animated()
        self.ensure_stays_on_top()
        self.update()

    def dismiss_reminder_alert(self):
        """Dismisses the active reminder alert from notch."""
        if self.active_reminder_alert:
            rid = self.active_reminder_alert.get("id")
            reminders = config.load_reminders()
            for r in reminders:
                if r.get("id") == rid:
                    r["notified"] = True
                    break
            config.save_reminders(reminders)
            if hasattr(self, "reminder_widget") and self.reminder_widget:
                self.reminder_widget.reminder_list.reload_reminders()
        self.active_reminder_alert = None
        self.reminder_dismiss_rect = QRect()
        self.reminder_snooze_rect = QRect()
        self.reminder_done_rect = QRect()
        self.hover_reminder_dismiss = False
        self.hover_reminder_snooze = False
        self.hover_reminder_done = False
        self.collapse_to_idle(force=True)

    def snooze_reminder_alert(self, minutes=5):
        """Snoozes the active reminder by 5 minutes and collapses notch to idle."""
        if self.active_reminder_alert:
            import datetime
            now = datetime.datetime.now()
            snooze_time = now + datetime.timedelta(minutes=minutes)
            rid = self.active_reminder_alert.get("id")
            reminders = config.load_reminders()
            for r in reminders:
                if r.get("id") == rid:
                    r["date"] = snooze_time.strftime("%Y-%m-%d")
                    r["date_display"] = "Today" if snooze_time.date() == now.date() else "Tomorrow"
                    r["hour"] = snooze_time.hour
                    r["minute"] = snooze_time.minute
                    r["notified"] = False
                    r["completed"] = False
                    break
            config.save_reminders(reminders)
            if hasattr(self, "reminder_widget") and self.reminder_widget:
                self.reminder_widget.reminder_list.reload_reminders()
        self.active_reminder_alert = None
        self.reminder_dismiss_rect = QRect()
        self.reminder_snooze_rect = QRect()
        self.reminder_done_rect = QRect()
        self.hover_reminder_dismiss = False
        self.hover_reminder_snooze = False
        self.hover_reminder_done = False
        self.collapse_to_idle(force=True)

    def complete_reminder_alert(self):
        """Marks the active reminder as Done, removes it from reminders storage, and collapses notch."""
        if self.active_reminder_alert:
            rid = self.active_reminder_alert.get("id")
            reminders = config.load_reminders()
            reminders = [r for r in reminders if r.get("id") != rid]
            config.save_reminders(reminders)
            if hasattr(self, "reminder_widget") and self.reminder_widget:
                self.reminder_widget.reminder_list.reload_reminders()
        self.active_reminder_alert = None
        self.reminder_dismiss_rect = QRect()
        self.reminder_snooze_rect = QRect()
        self.reminder_done_rect = QRect()
        self.hover_reminder_dismiss = False
        self.hover_reminder_snooze = False
        self.hover_reminder_done = False
        self.collapse_to_idle(force=True)

    # -------------------------------------------------------------
    # Software Update Alert Controls
    # -------------------------------------------------------------
    def show_update_alert(self, release):
        """Expands the notch with the newer release and Update now / Remind later actions."""
        if release is None:
            return False
        if getattr(self, "active_reminder_alert", None) is not None:
            return False

        # The player is put behind the pill, not closed, and returns when it retires
        self._suspend_media_for_creation()
        self._exit_conflicting_modes("update_alert")
        self.unhover_collapse_timer.stop()
        if hasattr(self, "sub_pill_hover_timer"):
            self.sub_pill_hover_timer.stop()
        if hasattr(self, "sub_pill_leave_timer"):
            self.sub_pill_leave_timer.stop()
        if hasattr(self, "empty_reminders_restore_timer"):
            self.empty_reminders_restore_timer.stop()
        if hasattr(self, "empty_notes_restore_timer"):
            self.empty_notes_restore_timer.stop()
        if hasattr(self, "timer_stopped_collapse_timer"):
            self.timer_stopped_collapse_timer.stop()
        self.empty_reminders_showing = False
        self.cancel_idle_animations()

        self.active_update_alert = release
        self.update_alert_status = "available"
        self.update_alert_detail = f"You're on {APP_VERSION}"
        self._is_hovered = True

        font_family = config.load_font_family("DM Sans")
        f = QFont(font_family, 12, QFont.Weight.Bold)
        fm = QFontMetrics(f)
        text_w = fm.horizontalAdvance(f"Ticky {getattr(release, 'version', '')}")

        needed_w = int(18 + 58 + 14 + text_w + 14 + 92 + 18)
        target_w = max(410, min(560, needed_w))
        target_h = 94
        self.animate_to(target_w, target_h)
        if hasattr(self, "sub_pill") and self.sub_pill:
            self.sub_pill.hide_animated()
        self.ensure_stays_on_top()
        self.update()
        return True

    def set_update_state(self, status, detail=""):
        """Mirrors download/installer progress onto the visible update alert."""
        if getattr(self, "active_update_alert", None) is None:
            return
        self.update_alert_status = status
        # A status change that carries no message must not blank the detail line out
        self.update_alert_detail = detail or {
            "available": f"You're on {APP_VERSION}",
            "downloading": "Downloading the new setup…",
            "failed": "Opened the release page - try again.",
        }.get(status, "")
        if status == "ready":
            # The installer is about to take over; drop the pill away again.
            self._retire_update_alert()
            return
        self.update()

    def dismiss_update_alert(self):
        """Hides the update alert. Suppression lasts only for this run."""
        self._retire_update_alert()

    def _retire_update_alert(self):
        """Clears the pill and hands the notch back to whatever stage it replaced."""
        self._clear_update_alert_state()
        self._resume_suspended_media()
        if not getattr(self, "media_in_notch", False) and not getattr(self, "timer_is_running", False):
            self.collapse_to_idle(force=True)

    def start_update_from_alert(self):
        """Hands the alert's release to the update service and shows progress."""
        if getattr(self, "active_update_alert", None) is None:
            return
        if self.update_alert_status not in ("available", "failed"):
            return
        self.update_alert_status = "downloading"
        self.update_alert_detail = "Downloading the new setup…"
        self.update()
        self.update_now_requested.emit()

    # -------------------------------------------------------------
    # Media Player in Notch Controls & Backend
    # -------------------------------------------------------------
    def get_media_manager(self):
        if not hasattr(self, "media_manager") or self.media_manager is None:
            if self.main_window and hasattr(self.main_window, "spotify_panel") and self.main_window.spotify_panel and hasattr(self.main_window.spotify_panel, "media_manager"):
                self.media_manager = self.main_window.spotify_panel.media_manager
            else:
                from utils.media_backend import MediaManager
                self.media_manager = MediaManager()
        return self.media_manager

    def spawn_notch_worker(self, worker):
        if not hasattr(self, "_active_media_workers"):
            self._active_media_workers = []
        self._active_media_workers.append(worker)
        worker.finished.connect(lambda: self._cleanup_notch_worker(worker))
        worker.start()

    def _cleanup_notch_worker(self, worker):
        if hasattr(self, "_active_media_workers") and worker in self._active_media_workers:
            self._active_media_workers.remove(worker)
            worker.deleteLater()

    # Media row geometry: standalone fills the notch, combined sits right of an active timer row
    MEDIA_EDGE_MARGIN = 20.0
    MEDIA_ART_SIZE = 56.0
    MEDIA_ART_GAP = 10.0
    MEDIA_STANDALONE_W = 300.0
    MEDIA_STANDALONE_H = 78.0
    MEDIA_LYRICS_W = 490.0
    MEDIA_LYRICS_H = 108.0
    MEDIA_TIMER_GAP = 16.0
    TIMER_NOTCH_HEIGHT = 50
    NOTCH_ROW_HEIGHT = 64  # one expanded row, the stage height before the dashboard blocks

    def expanded_row_height(self):
        """Height of the expanded row — the album art block needs the taller media stage, while timer uses compact height."""
        if getattr(self, "media_in_notch", False):
            if getattr(self, "media_lyrics_active", False):
                return int(self.MEDIA_LYRICS_H)
            return int(self.MEDIA_STANDALONE_H)
        if getattr(self, "timer_in_notch", False):
            return int(self.TIMER_NOTCH_HEIGHT)
        return self.NOTCH_ROW_HEIGHT

    def media_block_width(self):
        """Width of the [album art + info box] block reserved next to the timer row."""
        target_w = self.MEDIA_LYRICS_W if getattr(self, "media_lyrics_active", False) else self.MEDIA_STANDALONE_W
        return target_w - 2 * self.MEDIA_EDGE_MARGIN

    def media_timer_combined(self):
        """True when the media player and a timer share the expanded notch."""
        return getattr(self, "media_in_notch", False) and self.timer_in_notch

    def _block_owns_area_below_row(self):
        """True when an editor or list occupies the area under the header row.

        The row then anchors to the top instead of centring on the notch height,
        otherwise a timer row lands in the middle of the block it is paired with.
        """
        return bool(self.is_creating_task or self.is_creating_note or self.notes_in_notch
                    or self.tasks_in_notch or getattr(self, "reminders_in_notch", False))

    def show_media_in_notch(self):
        """Expands notch into media player controls with album art, song title, and playback buttons."""
        self._exit_conflicting_modes("media")
        self.unhover_collapse_timer.stop()
        if hasattr(self, "sub_pill_hover_timer"):
            self.sub_pill_hover_timer.stop()
        if hasattr(self, "sub_pill_leave_timer"):
            self.sub_pill_leave_timer.stop()
        self.cancel_idle_animations()
        self.is_creating_task = False
        self.is_creating_note = False
        self.task_input_edit.hide()
        self.note_input_edit.hide()
        self.tasks_in_notch = False
        self.notes_in_notch = False
        self.add_expanded = False
        self.notch_page = 0
        self.page_dot_rects = []
        if hasattr(self, "weather_widget") and self.weather_widget:
            self.weather_widget.hide()
        if hasattr(self, "hardware_widget") and self.hardware_widget:
            self.hardware_widget.hide()
        if hasattr(self, "weather_collapse_timer"):
            self.weather_collapse_timer.stop()
        if hasattr(self, "hardware_collapse_timer"):
            self.hardware_collapse_timer.stop()
        self.media_in_notch = True
        self._is_hovered = True

        if self.timer_in_notch:
            # Keep the paused timer open instead of letting it fold the notch away
            if hasattr(self, "timer_stopped_collapse_timer"):
                self.timer_stopped_collapse_timer.stop()
            self.update_notch_timer_geometry()
        else:
            target_w = int(self.MEDIA_LYRICS_W if getattr(self, "media_lyrics_active", False) else self.MEDIA_STANDALONE_W)
            target_h = int(self.MEDIA_LYRICS_H if getattr(self, "media_lyrics_active", False) else self.MEDIA_STANDALONE_H)
            self.animate_to(target_w, target_h)

        if hasattr(self, "sub_pill") and self.sub_pill:
            self.sub_pill.set_vertical_mode(False)
            if hasattr(self.sub_pill.toolbar, "btn_music"):
                self.sub_pill.toolbar.btn_music.setActive(True)
            self.sub_pill.hide_animated()

        self._media_last_tick_ts = time.monotonic()
        self.media_timeline_timer.setInterval(200 if getattr(self, "media_lyrics_active", False) else 1000)
        self.poll_notch_media()
        self.media_poll_timer.start()
        self.media_timeline_timer.start()
        self.update()

    def toggle_media_in_notch(self):
        if getattr(self, "media_in_notch", False):
            self.collapse_media_in_notch()
        else:
            self.show_media_in_notch()

    def toggle_media_lyrics(self):
        """Toggle live synced lyrics view inside the expanded media player."""
        if not getattr(self, "media_in_notch", False):
            return
        self.media_lyrics_active = not getattr(self, "media_lyrics_active", False)
        self.hover_media_prev = False
        self.hover_media_play = False
        self.hover_media_next = False
        self.hover_media_lyrics = False
        self.hover_media_art = False
        self._media_last_tick_ts = time.monotonic()
        if hasattr(self, "media_timeline_timer"):
            self.media_timeline_timer.setInterval(200 if self.media_lyrics_active else 1000)
        if self.media_lyrics_active:
            self._request_current_track_lyrics()
        self.update_media_geometry()
        self.update()

    def _request_current_track_lyrics(self):
        """Lookup or fetch synced lyrics for the active media track."""
        if not getattr(self, "media_in_notch", False) or not getattr(self, "media_lyrics_active", False):
            return
        title = (self.media_title or "").strip()
        artist = (self.media_artist or "").strip()
        album = (self.media_album or "").strip()
        key = self.lyrics_service.make_track_key(title, artist, album)
        self._lyrics_track_key = key
        if not title or title.lower() in ("no active playback", "not playing", "unknown track"):
            self._lyrics_loading = False
            self._lyrics_data = None
            return
        cached = self.lyrics_service.request_lyrics(title, artist, album, self.media_duration_ms)
        if cached is not None:
            self._lyrics_loading = False
            self._lyrics_data = cached
        else:
            self._lyrics_loading = True
            self._lyrics_data = None

    def _on_lyrics_loaded(self, track_key: str, result: object):
        if track_key == getattr(self, "_lyrics_track_key", ""):
            self._lyrics_loading = False
            self._lyrics_data = result
            self.update()

    def update_media_geometry(self):
        """Resize the notch for the media row, alone or beside an active timer."""
        if self.timer_in_notch:
            self.update_notch_timer_geometry()
            return
        target_w = int(self.MEDIA_LYRICS_W if getattr(self, "media_lyrics_active", False) else self.MEDIA_STANDALONE_W)
        target_h = int(self.MEDIA_LYRICS_H if getattr(self, "media_lyrics_active", False) else self.MEDIA_STANDALONE_H)
        self.animate_to(target_w, target_h)
        if hasattr(self, "sub_pill") and self.sub_pill:
            self.sub_pill._refresh_active_highlights()
        self.ensure_stays_on_top()

    def drop_timer_row(self):
        """Stop the timer and leave the notch showing the media player alone."""
        self.timer_in_notch = False
        self.timer_is_running = False
        self.timer_task_title = None
        self.timer_ms = 0
        self.timer_time_peek_active = False
        self.is_active_focus = False
        if hasattr(self, "notch_stopwatch_timer"):
            self.notch_stopwatch_timer.stop()
        if hasattr(self, "timer_peek_scheduler"):
            self.timer_peek_scheduler.stop()
        if hasattr(self, "timer_peek_restore_timer"):
            self.timer_peek_restore_timer.stop()
        if hasattr(self, "timer_stopped_collapse_timer"):
            self.timer_stopped_collapse_timer.stop()
        if self.main_window and hasattr(self.main_window, "toolbar") and self.main_window.toolbar:
            if hasattr(self.main_window.toolbar, "stop_stopwatch"):
                self.main_window.toolbar.stop_stopwatch()
        self.update_media_geometry()
        self.update()

    def collapse_media_in_notch(self):
        if self.media_timer_combined():
            self._clear_media_in_notch()
            if hasattr(self, "sub_pill") and self.sub_pill:
                self.sub_pill.set_vertical_mode(False)
                self.sub_pill.hide_animated()
            self.update_notch_timer_geometry()
            self.ensure_stays_on_top()
            self.update()
            return
        self._exit_conflicting_modes("idle")
        if hasattr(self, "sub_pill") and self.sub_pill:
            self.sub_pill.set_vertical_mode(False)
            if hasattr(self.sub_pill.toolbar, "btn_music"):
                self.sub_pill.toolbar.btn_music.setActive(False)
            self.sub_pill.hide_animated()
        self.collapse_to_idle(force=True)

    def poll_notch_media(self):
        if not getattr(self, "media_in_notch", False):
            return
        from utils.spotify import SpotifyWorker
        worker = SpotifyWorker("poll", self.get_media_manager(), self)
        worker.data_fetched.connect(self.on_notch_media_data)
        self.spawn_notch_worker(worker)

    def on_notch_media_data(self, data):
        if not getattr(self, "media_in_notch", False):
            return
        if not data:
            self.media_title = "No active playback"
            self.media_artist = "Play audio on Windows or Spotify"
            self.media_album = ""
            self.media_is_playing = False
            self.media_progress_ms = 0
            self.media_duration_ms = 0
            self.media_album_pixmap = None
            self.media_current_track_id = None
            self.update()
            return

        self.media_title = data.get("title", "No active playback") or "No active playback"
        self.media_artist = data.get("artist", "Windows Media") or "Windows Media"
        self.media_album = data.get("album", "")
        self.media_is_playing = data.get("is_playing", False)
        self.media_progress_ms = data.get("progress_ms", 0)
        self.media_duration_ms = data.get("duration_ms", 0)
        self._media_last_tick_ts = time.monotonic()
        self.media_can_prev = data.get("can_prev", True)
        self.media_can_next = data.get("can_next", True)
        self.media_can_play = data.get("can_play", True) or data.get("can_pause", True)

        if getattr(self, "media_lyrics_active", False):
            cur_key = self.lyrics_service.make_track_key(self.media_title, self.media_artist, self.media_album)
            if cur_key != getattr(self, "_lyrics_track_key", ""):
                self._request_current_track_lyrics()

        art_bytes = data.get("album_art_bytes")
        art_url = data.get("album_art_url")
        track_id = data.get("id")

        if art_bytes:
            if track_id != self.media_current_track_id or self.media_album_pixmap is None:
                self.media_current_track_id = track_id
                pm = QPixmap()
                if pm.loadFromData(art_bytes):
                    self.media_album_pixmap = pm
                else:
                    self.media_album_pixmap = None
        elif art_url:
            if art_url != self.media_current_track_id or self.media_album_pixmap is None:
                self.media_current_track_id = art_url
                if hasattr(self, "media_network_manager"):
                    self.media_network_manager.get(QNetworkRequest(QUrl(art_url)))
        else:
            self.media_current_track_id = None
            self.media_album_pixmap = None

        self.update()

    def _on_notch_media_image_downloaded(self, reply):
        if reply.error() == reply.NetworkError.NoError:
            data = reply.readAll()
            pm = QPixmap()
            if pm.loadFromData(data):
                self.media_album_pixmap = pm
                self.update()
        reply.deleteLater()

    def _on_notch_media_timeline_tick(self):
        if not getattr(self, "media_in_notch", False) or not self.media_is_playing:
            self._media_last_tick_ts = time.monotonic()
            return
        now = time.monotonic()
        last = getattr(self, "_media_last_tick_ts", 0.0)
        dt_ms = int((now - last) * 1000) if last > 0 else self.media_timeline_timer.interval()
        dt_ms = max(0, min(2500, dt_ms))
        self._media_last_tick_ts = now
        self.media_progress_ms += dt_ms
        if self.media_duration_ms > 0 and self.media_progress_ms >= self.media_duration_ms:
            self.media_progress_ms = 0
            self.poll_notch_media()
        self.update()

    def _media_button_hover_flags(self, pos):
        """Refresh prev/play/next/lyrics/art/script hover state; returns (any media button hovered, state changed)."""
        new_prev = hasattr(self, "media_prev_rect") and self.media_prev_rect.contains(pos)
        new_play = hasattr(self, "media_play_rect") and self.media_play_rect.contains(pos)
        new_next = hasattr(self, "media_next_rect") and self.media_next_rect.contains(pos)
        new_lyrics = hasattr(self, "media_lyrics_rect") and self.media_lyrics_rect.contains(pos)
        new_art = hasattr(self, "media_art_rect") and self.media_art_rect.contains(pos)
        new_script = hasattr(self, "media_script_rect") and self.media_script_rect.contains(pos)
        changed = (new_prev != self.hover_media_prev or
                   new_play != self.hover_media_play or
                   new_next != self.hover_media_next or
                   new_lyrics != getattr(self, "hover_media_lyrics", False) or
                   new_art != getattr(self, "hover_media_art", False) or
                   new_script != getattr(self, "hover_media_script", False))
        self.hover_media_prev = new_prev
        self.hover_media_play = new_play
        self.hover_media_next = new_next
        self.hover_media_lyrics = new_lyrics
        self.hover_media_art = new_art
        self.hover_media_script = new_script
        return (new_prev or new_play or new_next or new_lyrics or new_art or new_script), changed

    def notch_media_play_pause(self):
        from utils.spotify import SpotifyWorker
        self.media_is_playing = not self.media_is_playing
        self.update()
        worker = SpotifyWorker("toggle", self.get_media_manager(), self)
        worker.finished.connect(lambda: QTimer.singleShot(350, self.poll_notch_media))
        self.spawn_notch_worker(worker)

    def notch_media_prev(self):
        from utils.spotify import SpotifyWorker
        worker = SpotifyWorker("prev", self.get_media_manager(), self)
        worker.finished.connect(lambda: QTimer.singleShot(400, self.poll_notch_media))
        self.spawn_notch_worker(worker)

    def notch_media_next(self):
        from utils.spotify import SpotifyWorker
        worker = SpotifyWorker("next", self.get_media_manager(), self)
        worker.finished.connect(lambda: QTimer.singleShot(400, self.poll_notch_media))
        self.spawn_notch_worker(worker)

    def draw_media_in_notch(self, painter, w, h, opacity, accent_color, left_x=None):
        """Draws square album art on left, and styled container box on right (song controls or 3-line live lyrics)."""
        if opacity <= 0.001:
            return

        font_family = config.load_font_family("DM Sans")
        lyrics_mode = bool(getattr(self, "media_lyrics_active", False))

        # 1. Square Album Cover (56x56 with 8px rounded corners)
        art_size = self.MEDIA_ART_SIZE
        art_x = self.MEDIA_EDGE_MARGIN if left_x is None else float(left_x)
        if lyrics_mode:
            total_left_h = art_size + 4.0 + 20.0  # Album art + gap + prev/next buttons underneath
            art_y = max(8.0, (h - total_left_h) / 2.0)
        else:
            art_y = max(8.0, (h - art_size) / 2.0)
        art_rect = QRectF(art_x, art_y, art_size, art_size)

        if self.media_album_pixmap and not self.media_album_pixmap.isNull():
            painter.save()
            art_path = QPainterPath()
            art_path.addRoundedRect(art_rect, 8.0, 8.0)
            painter.setClipPath(art_path)

            scaled_pm = self.media_album_pixmap.scaled(
                int(art_size), int(art_size),
                Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                Qt.TransformationMode.SmoothTransformation
            )
            src_x = max(0, (scaled_pm.width() - int(art_size)) // 2)
            src_y = max(0, (scaled_pm.height() - int(art_size)) // 2)
            painter.drawPixmap(int(art_x), int(art_y), scaled_pm, src_x, src_y, int(art_size), int(art_size))
            painter.restore()

            # Specular rim around artwork
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(QColor(255, 255, 255, int(35 * opacity)), 1.0))
            painter.drawRoundedRect(art_rect, 8.0, 8.0)
        else:
            # Sleek placeholder card
            painter.setBrush(QBrush(QColor(theme.SEC_CARD_COLOR)))
            b_pen = QColor(theme.BORDER_COLOR)
            if not b_pen.isValid():
                b_pen = QColor(255, 255, 255, int(24 * opacity))
            painter.setPen(QPen(b_pen, 1.0))
            painter.drawRoundedRect(art_rect, 8.0, 8.0)

            font_icon = QFont()
            font_icon.setFamilies([font_family, "Segoe UI Emoji", "sans-serif"])
            font_icon.setPointSize(18)
            painter.setFont(font_icon)
            painter.setPen(QColor(accent_color))
            painter.drawText(art_rect, Qt.AlignmentFlag.AlignCenter, "🎵")

        if lyrics_mode:
            # Album cover becomes hover-to-play/pause in lyrics mode
            self.media_art_rect = QRect(int(art_x), int(art_y), int(art_size), int(art_size))
            self.media_play_rect = self.media_art_rect
            if getattr(self, "hover_media_art", False) or self.hover_media_play:
                painter.save()
                art_clip = QPainterPath()
                art_clip.addRoundedRect(art_rect, 8.0, 8.0)
                painter.setClipPath(art_clip)
                painter.fillRect(art_rect, QColor(0, 0, 0, int(145 * opacity)))
                ov_size = 24.0
                ov_rect = QRectF(
                    art_x + (art_size - ov_size) / 2.0,
                    art_y + (art_size - ov_size) / 2.0,
                    ov_size,
                    ov_size,
                )
                ov_svg = (MEDIA_PAUSE_SVG if self.media_is_playing else MEDIA_PLAY_SVG).replace(
                    "COLOR_PLACEHOLDER", "#FFFFFF"
                )
                QSvgRenderer(QByteArray(ov_svg.encode("utf-8"))).render(painter, ov_rect)
                painter.restore()

            # Two buttons directly below album cover matching its exact width (56px)
            ctrl_y = art_y + art_size + 4.0
            ctrl_h = 20.0
            btn_gap = 4.0
            btn_w = (art_size - btn_gap) / 2.0

            prev_btn_rect = QRectF(art_x, ctrl_y, btn_w, ctrl_h)
            next_btn_rect = QRectF(art_x + btn_w + btn_gap, ctrl_y, btn_w, ctrl_h)
            self.media_prev_rect = QRect(int(prev_btn_rect.x()), int(ctrl_y), int(btn_w), int(ctrl_h))
            self.media_next_rect = QRect(int(next_btn_rect.x()), int(ctrl_y), int(btn_w), int(ctrl_h))

            for b_rect, hovered, svg_tmpl in (
                (prev_btn_rect, self.hover_media_prev, MEDIA_PREV_SVG),
                (next_btn_rect, self.hover_media_next, MEDIA_NEXT_SVG),
            ):
                bg_c = QColor(255, 255, 255, int((44 if hovered else 18) * opacity))
                br_c = QColor(255, 255, 255, int((65 if hovered else 24) * opacity))
                painter.setBrush(QBrush(bg_c))
                painter.setPen(QPen(br_c, 0.8))
                painter.drawRoundedRect(b_rect, 5.0, 5.0)
                ic_s = 14.0
                ic_rect = QRectF(
                    b_rect.x() + (b_rect.width() - ic_s) / 2.0,
                    b_rect.y() + (b_rect.height() - ic_s) / 2.0,
                    ic_s,
                    ic_s,
                )
                ic_col = QColor(255, 255, 255, int((255 if hovered else 210) * opacity))
                svg_data = svg_tmpl.replace("COLOR_PLACEHOLDER", ic_col.name())
                QSvgRenderer(QByteArray(svg_data.encode("utf-8"))).render(painter, ic_rect)

            box_h = art_size + 4.0 + ctrl_h
        else:
            self.media_art_rect = QRect()
            box_h = art_size  # Same height as album cover!

        # Clear script-toggle hitbox unless lyrics mode is active and displays it
        self.media_script_rect = QRect()

        # 2. Styled Container Box for Right Stack
        box_x = art_x + art_size + self.MEDIA_ART_GAP
        box_y = art_y
        box_w = max(130.0, w - box_x - self.MEDIA_EDGE_MARGIN)
        box_rect = QRectF(box_x, box_y, box_w, box_h)
        self.media_block_rect = QRect(int(art_x), int(art_y), int(box_x + box_w - art_x), int(box_h))

        # Draw subtle styled card background for the box
        box_bg = QColor(theme.SEC_CARD_COLOR)
        box_bg.setAlpha(int(140 * opacity))
        painter.setBrush(QBrush(box_bg))

        box_border = QColor(theme.BORDER_COLOR)
        if not box_border.isValid():
            box_border = QColor(255, 255, 255, int(30 * opacity))
        else:
            box_border.setAlpha(int(min(255, int(box_border.alpha() * opacity))))
        painter.setPen(QPen(box_border, 1.0))
        painter.drawRoundedRect(box_rect, 8.0, 8.0)

        if lyrics_mode:
            self._draw_media_lyrics_box(painter, box_rect, opacity, accent_color, font_family)
            return

        # Inner dimensions (Normal track info + controls + lyrics toggle)
        pad_x = 10.0
        inner_x = box_x + pad_x
        inner_w = box_w - (2.0 * pad_x)

        # Title: 10 chars is enough and rest ...
        raw_title = (self.media_title or "Not Playing").strip()
        if len(raw_title) > 10:
            display_title = raw_title[:10] + "..."
        else:
            display_title = raw_title

        font_title = self._make_media_text_font(display_title, font_family, 9.5, QFont.Weight.Bold)
        painter.setFont(font_title)
        title_col = QColor(theme.TEXT_PRIMARY)
        title_col.setAlphaF(opacity)
        painter.setPen(title_col)
        painter.drawText(QPointF(inner_x, box_y + 15.0), display_title)

        # Author / Artist (readable crisp subtitle)
        raw_artist = (self.media_artist or "Unknown").strip()
        font_artist = self._make_media_text_font(raw_artist, font_family, 8.8, QFont.Weight.Medium)
        painter.setFont(font_artist)
        fm_artist = QFontMetrics(font_artist)
        display_artist = fm_artist.elidedText(raw_artist, Qt.TextElideMode.ElideRight, int(inner_w))
        artist_col = QColor(theme.TEXT_SECONDARY)
        artist_col.setAlphaF(opacity)
        painter.setPen(artist_col)
        painter.drawText(QPointF(inner_x, box_y + 26.5), display_artist)

        # Media Controls + Lyrics button on right side
        controls_cy = box_y + 41.0

        play_size = 23.0
        prev_size = 21.0
        next_size = 21.0
        lyrics_size = 21.0

        prev_cx = inner_x + inner_w * 0.14
        play_cx = inner_x + inner_w * 0.39
        next_cx = inner_x + inner_w * 0.64
        lyrics_cx = inner_x + inner_w * 0.89

        prev_rect = QRectF(prev_cx - (prev_size / 2.0), controls_cy - (prev_size / 2.0), prev_size, prev_size)
        play_rect = QRectF(play_cx - (play_size / 2.0), controls_cy - (play_size / 2.0), play_size, play_size)
        next_rect = QRectF(next_cx - (next_size / 2.0), controls_cy - (next_size / 2.0), next_size, next_size)
        lyrics_rect = QRectF(lyrics_cx - (lyrics_size / 2.0), controls_cy - (lyrics_size / 2.0), lyrics_size, lyrics_size)

        self.media_prev_rect = QRect(int(prev_cx - 15), int(controls_cy - 14), 30, 28)
        self.media_play_rect = QRect(int(play_cx - 15), int(controls_cy - 14), 30, 28)
        self.media_next_rect = QRect(int(next_cx - 15), int(controls_cy - 14), 30, 28)
        self.media_lyrics_rect = QRect(int(lyrics_cx - 15), int(controls_cy - 14), 30, 28)
        self.media_close_rect = QRect()

        prev_col = QColor(255, 255, 255, int(255 * opacity)) if self.hover_media_prev else QColor(200, 205, 215, int(210 * opacity))
        play_col = QColor(255, 255, 255, int(255 * opacity)) if self.hover_media_play else QColor(220, 225, 235, int(225 * opacity))
        next_col = QColor(255, 255, 255, int(255 * opacity)) if self.hover_media_next else QColor(200, 205, 215, int(210 * opacity))
        lyr_col = QColor(accent_color) if getattr(self, "hover_media_lyrics", False) else QColor(200, 205, 215, int(210 * opacity))
        lyr_col.setAlpha(int((255 if getattr(self, "hover_media_lyrics", False) else 210) * opacity))

        QSvgRenderer(QByteArray(MEDIA_PREV_SVG.replace("COLOR_PLACEHOLDER", prev_col.name()).encode("utf-8"))).render(painter, prev_rect)
        icon_svg = MEDIA_PAUSE_SVG if self.media_is_playing else MEDIA_PLAY_SVG
        QSvgRenderer(QByteArray(icon_svg.replace("COLOR_PLACEHOLDER", play_col.name()).encode("utf-8"))).render(painter, play_rect)
        QSvgRenderer(QByteArray(MEDIA_NEXT_SVG.replace("COLOR_PLACEHOLDER", next_col.name()).encode("utf-8"))).render(painter, next_rect)
        QSvgRenderer(QByteArray(MEDIA_LYRICS_SVG.replace("COLOR_PLACEHOLDER", lyr_col.name()).encode("utf-8"))).render(painter, lyrics_rect)

    @staticmethod
    def _make_media_text_font(text: str, base_family: str, point_size: float, weight: QFont.Weight) -> QFont:
        """Select Indic-capable OpenType font ('Nirmala UI') first when text contains non-Latin script."""
        f = QFont()
        if has_non_latin_script(text):
            f.setFamilies(["Nirmala UI", "Nirmala Text", "Segoe UI", base_family, "sans-serif"])
        else:
            f.setFamilies([base_family, "Nirmala UI", "Segoe UI", "Arial", "sans-serif"])
        f.setPointSizeF(point_size)
        f.setWeight(weight)
        return f

    def _fit_lyric_font(self, text: str, base_family: str, start_pt: float, min_pt: float, weight: QFont.Weight, max_w: float):
        """Scale lyric font down slightly for long lines so full lyrics display without awkward '...' truncation."""
        pt = start_pt
        while pt > min_pt:
            font = self._make_media_text_font(text, base_family, pt, weight)
            if QFontMetrics(font).horizontalAdvance(text) <= max_w:
                return font
            pt -= 0.4
        return self._make_media_text_font(text, base_family, min_pt, weight)

    def _draw_media_lyrics_box(self, painter, box_rect: QRectF, opacity: float, accent_color: QColor, font_family: str):
        """Render 3 synced lyric lines (Tenglish/Romanized by default, toggleable to Native) + lyrics toggle."""
        bx, by, bw, bh = box_rect.x(), box_rect.y(), box_rect.width(), box_rect.height()

        # Top-right lyrics toggle button (reverts back to track controls)
        lyr_icon_size = 15.0
        lyr_x = bx + bw - lyr_icon_size - 7.0
        lyr_y = by + 6.0
        lyr_rect = QRectF(lyr_x, lyr_y, lyr_icon_size, lyr_icon_size)
        self.media_lyrics_rect = QRect(int(lyr_x - 5), int(lyr_y - 4), int(lyr_icon_size + 10), int(lyr_icon_size + 8))
        self.media_close_rect = QRect()

        lyr_col = QColor(255, 255, 255) if getattr(self, "hover_media_lyrics", False) else QColor(accent_color)
        lyr_col.setAlpha(int((255 if getattr(self, "hover_media_lyrics", False) else 225) * opacity))
        QSvgRenderer(QByteArray(MEDIA_LYRICS_SVG.replace("COLOR_PLACEHOLDER", lyr_col.name()).encode("utf-8"))).render(painter, lyr_rect)

        # Resolve the 3 lyric lines + detect whether song has Indic script for En/Native toggle
        romanize = bool(getattr(self, "media_lyrics_romanize", True))
        prev_line, curr_line, next_line = "", "", ""
        track_has_indic = False
        cur_idx = None
        data = getattr(self, "_lyrics_data", None)
        cur_key = getattr(self, "_lyrics_track_key", "")
        if getattr(self, "_lyrics_loading", False):
            curr_line = "Fetching lyrics..."
        elif isinstance(data, dict) and data.get("found"):
            if data.get("synced") and data.get("lines"):
                lines = data["lines"]
                track_has_indic = any(has_indic_script(item[1]) for item in lines[:8])
                cur_idx, prev_line, curr_line, next_line = find_lyric_window(
                    lines, self.media_progress_ms, romanize=romanize
                )
            elif data.get("plain_lines"):
                plain = data["plain_lines"]
                track_has_indic = any(has_indic_script(ln) for ln in plain[:8])
                if self.media_duration_ms > 0:
                    ratio = max(0.0, min(0.999, float(self.media_progress_ms) / float(self.media_duration_ms)))
                    cur_idx = min(len(plain) - 1, int(ratio * len(plain)))
                else:
                    cur_idx = 0
                prev_line = plain[cur_idx - 1] if cur_idx - 1 >= 0 else ""
                curr_line = plain[cur_idx]
                next_line = plain[cur_idx + 1] if cur_idx + 1 < len(plain) else ""
                if romanize:
                    prev_line = transliterate_to_roman(prev_line)
                    curr_line = transliterate_to_roman(curr_line)
                    next_line = transliterate_to_roman(next_line)
        else:
            title_l = (self.media_title or "").strip().lower()
            if not title_l or title_l in ("no active playback", "not playing", "unknown track"):
                curr_line = "Play a song for live lyrics"
            else:
                curr_line = "No synced lyrics found"

        # Detect lyric index transition and trigger silky-smooth 280ms glide animation
        if cur_idx is not None:
            if cur_key != getattr(self, "_lyrics_anim_last_key", ""):
                self._lyrics_anim_last_key = cur_key
                self._lyrics_anim_last_idx = cur_idx
                self._lyrics_out_top_line = ""
                self._lyrics_slide_progress = 1.0
                self._lyrics_slide_anim.stop()
            elif cur_idx != getattr(self, "_lyrics_anim_last_idx", None):
                old_idx = self._lyrics_anim_last_idx
                self._lyrics_anim_dir = 1 if (old_idx is None or cur_idx > old_idx) else -1
                if old_idx is not None and isinstance(data, dict) and data.get("synced") and data.get("lines"):
                    old_prev = data["lines"][old_idx - 1][1] if old_idx - 1 >= 0 else ""
                    self._lyrics_out_top_line = transliterate_to_roman(old_prev) if romanize else old_prev
                else:
                    self._lyrics_out_top_line = ""
                self._lyrics_anim_last_idx = cur_idx
                self._lyrics_slide_anim.stop()
                self._lyrics_slide_anim.setStartValue(0.0)
                self._lyrics_slide_anim.setEndValue(1.0)
                self._lyrics_slide_anim.start()

        # Optional [En / Orig] pill next to top-right Lyrics icon when song uses Telugu/Hindi/Indic script
        right_top_reserved = 30.0
        if track_has_indic:
            pill_w = 28.0
            pill_h = 14.0
            pill_x = lyr_x - pill_w - 6.0
            pill_y = by + 6.5
            pill_rect = QRectF(pill_x, pill_y, pill_w, pill_h)
            self.media_script_rect = QRect(int(pill_x - 3), int(pill_y - 3), int(pill_w + 6), int(pill_h + 6))
            right_top_reserved = 66.0

            pill_hov = getattr(self, "hover_media_script", False)
            p_bg = QColor(accent_color) if romanize else QColor(255, 255, 255)
            p_bg.setAlpha(int((70 if pill_hov else 38) * opacity))
            painter.setBrush(QBrush(p_bg))
            painter.setPen(QPen(QColor(accent_color if romanize else "#FFFFFF"), 0.8))
            painter.drawRoundedRect(pill_rect, 4.0, 4.0)

            p_font = self._make_media_text_font("En", font_family, 7.0, QFont.Weight.Bold)
            painter.setFont(p_font)
            painter.setPen(QColor(255, 255, 255, int(235 * opacity)))
            painter.drawText(pill_rect, Qt.AlignmentFlag.AlignCenter, "EN" if romanize else "OR")
        else:
            self.media_script_rect = QRect()

        text_left = bx + 10.0
        top_text_w = max(80.0, bw - 14.0 - right_top_reserved)
        main_text_w = max(80.0, bw - 20.0)
        center_h = 28.0
        center_y = by + (bh - center_h) / 2.0
        top_y = by + 6.0
        bot_y = center_y + center_h + 1.0

        p = float(getattr(self, "_lyrics_slide_progress", 1.0))
        slide_dir = float(getattr(self, "_lyrics_anim_dir", 1))
        # Offset slides each row smoothly from its previous row position into target position
        dy = (1.0 - p) * 24.0 * slide_dir

        painter.save()
        painter.setClipRect(QRectF(bx + 2.0, by + 3.0, bw - 4.0, bh - 6.0))

        # Subtle outgoing top ghost line fading out as new line slides up
        out_top = getattr(self, "_lyrics_out_top_line", "")
        if out_top and p < 0.98 and slide_dir > 0:
            fade_out = max(0.0, 1.0 - p * 1.35)
            if fade_out > 0.01:
                f_out = self._fit_lyric_font(out_top, font_family, 8.8, 7.4, QFont.Weight.Medium, top_text_w)
                painter.setFont(f_out)
                painter.setPen(QColor(255, 255, 255, int(98 * fade_out * opacity)))
                elided_out = QFontMetrics(f_out).elidedText(out_top, Qt.TextElideMode.ElideRight, int(top_text_w))
                painter.drawText(QRectF(text_left, top_y - p * 22.0, top_text_w, 20.0), Qt.AlignmentFlag.AlignCenter, elided_out)

        # Top line: previous lyric (smoothly glides up and dims from bright -> subtle)
        if prev_line:
            top_alpha = int((230 - 132 * p) * opacity) if p < 0.99 else int(98 * opacity)
            font_prev = self._fit_lyric_font(prev_line, font_family, 8.8, 7.4, QFont.Weight.Medium, top_text_w)
            painter.setFont(font_prev)
            painter.setPen(QColor(255, 255, 255, max(0, min(255, top_alpha))))
            elided_prev = QFontMetrics(font_prev).elidedText(prev_line, Qt.TextElideMode.ElideRight, int(top_text_w))
            painter.drawText(QRectF(text_left, top_y + dy, top_text_w, 20.0), Qt.AlignmentFlag.AlignCenter, elided_prev)

        # Center line: active lyric (pure text brightening without box highlight!)
        if curr_line:
            curr_alpha = int((135 + 120 * p) * opacity) if p < 0.99 else int(255 * opacity)
            font_curr = self._fit_lyric_font(curr_line, font_family, 10.8, 8.6, QFont.Weight.Bold, main_text_w - 6.0)
            painter.setFont(font_curr)
            painter.setPen(QColor(255, 255, 255, max(0, min(255, curr_alpha))))
            elided_curr = QFontMetrics(font_curr).elidedText(curr_line, Qt.TextElideMode.ElideRight, int(main_text_w - 4.0))
            painter.drawText(QRectF(text_left, center_y + dy, main_text_w, center_h), Qt.AlignmentFlag.AlignCenter, elided_curr)

        # Bottom line: next lyric (smoothly fades & slides into view)
        if next_line:
            bot_alpha = int(112 * (0.25 + 0.75 * p) * opacity)
            font_next = self._fit_lyric_font(next_line, font_family, 8.8, 7.4, QFont.Weight.Medium, main_text_w)
            painter.setFont(font_next)
            painter.setPen(QColor(255, 255, 255, max(0, min(255, bot_alpha))))
            elided_next = QFontMetrics(font_next).elidedText(next_line, Qt.TextElideMode.ElideRight, int(main_text_w))
            painter.drawText(QRectF(text_left, bot_y + dy, main_text_w, 20.0), Qt.AlignmentFlag.AlignCenter, elided_next)

        painter.restore()

    def set_ai_thinking_state(self, thinking: bool):
        """Dynamic eye animation when AI is thinking."""
        self.ai_is_thinking = thinking
        if not hasattr(self, "_ai_thinking_timer"):
            self._ai_thinking_timer = QTimer(self)
            self._ai_thinking_timer.setInterval(950)
            self._ai_thinking_timer.timeout.connect(self._ai_thinking_wander_step)

        if thinking:
            self._ai_thinking_wander_dir = -1.0
            self.override_pupil = True
            self.override_pupil_y = -2.6  # Look up thoughtfully
            self.override_pupil_x = -2.0  # Slightly left
            self.target_left_eye_scale_y = 1.15
            self.target_right_eye_scale_y = 0.95
            self.target_half_closed = 0.15
            self._ai_thinking_timer.start()
        else:
            self._ai_thinking_timer.stop()
            self.target_left_eye_scale_x = 1.0
            self.target_left_eye_scale_y = 1.0
            self.target_right_eye_scale_x = 1.0
            self.target_right_eye_scale_y = 1.0
            self.target_half_closed = 0.0
            self.target_flat_eyes = 0.0
            self.override_pupil = False
            self.override_pupil_x = 0.0
            self.override_pupil_y = 0.0
        self.update()

    def _ai_thinking_wander_step(self):
        """Wanders pupils thoughtfully while AI thinking."""
        if not getattr(self, "ai_is_thinking", False):
            return
        self._ai_thinking_wander_dir = -getattr(self, "_ai_thinking_wander_dir", 1.0)
        self.override_pupil = True
        self.override_pupil_x = self._ai_thinking_wander_dir * 2.2
        self.override_pupil_y = -2.4 + random.uniform(-0.3, 0.3)
        if self._ai_thinking_wander_dir > 0:
            self.target_left_eye_scale_y = 0.95
            self.target_right_eye_scale_y = 1.15
        else:
            self.target_left_eye_scale_y = 1.15
            self.target_right_eye_scale_y = 0.95
        self.update()

    def trigger_ai_response_expression(self, success: bool = True):
        """Happy satisfied expression (^ ^) when AI gives response, or puzzled if error."""
        if hasattr(self, "_ai_thinking_timer"):
            self._ai_thinking_timer.stop()
        if not hasattr(self, "_ai_response_reset_timer"):
            self._ai_response_reset_timer = QTimer(self)
            self._ai_response_reset_timer.setSingleShot(True)
            self._ai_response_reset_timer.timeout.connect(self._reset_ai_response_expression)

        if success:
            # Cute happy smiling eyes (^ ^)
            self.target_half_closed = 0.72
            self.target_left_eye_scale_x = 1.2
            self.target_right_eye_scale_x = 1.2
            self.target_left_eye_scale_y = 0.78
            self.target_right_eye_scale_y = 0.78
            self.override_pupil = True
            self.override_pupil_x = 0.0
            self.override_pupil_y = 0.4
        else:
            # Puzzled / flat eyes
            self.target_flat_eyes = 0.8
            self.override_pupil = True
            self.override_pupil_x = 0.0
            self.override_pupil_y = 1.5

        self.update()
        self._ai_response_reset_timer.start(2200)

    def _reset_ai_response_expression(self):
        """Restore normal eyes after AI response expression."""
        if getattr(self, "ai_is_thinking", False):
            return
        self.target_half_closed = 0.0
        self.target_flat_eyes = 0.0
        self.target_left_eye_scale_x = 1.0
        self.target_right_eye_scale_x = 1.0
        self.target_left_eye_scale_y = 1.0
        self.target_right_eye_scale_y = 1.0
        self.override_pupil = False
        self.override_pupil_x = 0.0
        self.override_pupil_y = 0.0
        self.update()

    def set_ai_listening_state(self, listening: bool):
        self.ai_is_listening = listening
        if hasattr(self, "game_mode_monitor") and self.game_mode_monitor:
            self.game_mode_monitor.stop()
            self.game_mode_monitor.wait(500)
        if hasattr(self, "_gaming_hud_worker") and self._gaming_hud_worker:
            self._gaming_hud_worker.stop()
            self._gaming_hud_worker.wait(500)
        if hasattr(self, "ticky_drop_service") and self.ticky_drop_service:
            self.ticky_drop_service.stop_server()
        if hasattr(self, "device_monitor") and self.device_monitor:
            self.device_monitor.stop()
            self.device_monitor.wait(500)
        if hasattr(self, "volume_hook_service") and self.volume_hook_service:
            self.volume_hook_service.stop()
        if hasattr(self, "brightness_widget") and self.brightness_widget:
            self.brightness_widget.shutdown()
        if hasattr(self, "agent_bridge_service") and self.agent_bridge_service:
            self.agent_bridge_service.stop()
        if hasattr(self, "voice_command_service") and self.voice_command_service:
            self.voice_command_service.set_external_mic_busy(bool(listening))
        self.update()

    def update_ai_chat_geometry(self):
        margin_x = 16
        top_y = 36
        w = max(100, self.width() - (margin_x * 2))
        h = max(50, self.height() - top_y - 10)
        if getattr(self, "voice_answer_in_notch", False):
            if hasattr(self, "voice_answer_widget") and self.voice_answer_widget:
                self.voice_answer_widget.setGeometry(margin_x, top_y, w, h)
            return
        if hasattr(self, "ai_chat_widget") and self.ai_chat_widget:
            self.ai_chat_widget.setGeometry(margin_x, top_y, w, h)

    # ------------------------------------------------------------------
    # System-wide smart voice dictation
    # ------------------------------------------------------------------
    def toggle_dictation(self):
        """Global-hotkey entry: start a new session or cancel the active one."""
        if self.dictation_in_notch or (hasattr(self, "dictation_service") and self.dictation_service.is_active):
            self.cancel_dictation()
        else:
            self.start_dictation()

    def start_dictation(self):
        """Capture the focused text field target, start STT, expand listening HUD."""
        if hasattr(self, "dictation_service") and self.dictation_service.is_active:
            return
        # Capture foreground HWND + launch recognizer BEFORE showing/expanding UI
        # so we don't accidentally bind to Ticky itself.
        self.dictation_service.start()
        if not self.isVisible():
            self.show()
        self.show_dictation_in_notch()

    def cancel_dictation(self):
        """Immediate manual abort via × or second hotkey press."""
        if hasattr(self, "dictation_service") and self.dictation_service.is_active:
            self.dictation_service.cancel()
        self.collapse_dictation()

    def show_dictation_in_notch(self):
        """Expand the notch into the live listening / waveform interface."""
        self._exit_conflicting_modes("dictation")
        self.unhover_collapse_timer.stop()
        if hasattr(self, "sub_pill_hover_timer"):
            self.sub_pill_hover_timer.stop()
        if hasattr(self, "sub_pill_leave_timer"):
            self.sub_pill_leave_timer.stop()
        if hasattr(self, "sub_pill") and self.sub_pill and self.sub_pill.isVisible():
            self.sub_pill.hide_animated()

        self.cancel_idle_animations()
        self.is_creating_task = False
        self.is_creating_note = False
        if hasattr(self, "task_input_edit"):
            self.task_input_edit.hide()
        if hasattr(self, "note_input_edit"):
            self.note_input_edit.hide()
        self.tasks_in_notch = False
        self.notes_in_notch = False
        self.add_expanded = False
        self.dictation_in_notch = True
        self.dictation_partial = ""
        self.hover_dictation_cancel = False
        self._is_hovered = True
        self.ai_is_listening = True

        # Spacious Dynamic Island listening HUD with increased width (220px x 36px)
        w = 220.0
        h = 36.0
        BAR_N = 7
        gap = 3.6
        bar_w = 4.2
        strip_w = BAR_N * bar_w + (BAR_N - 1) * gap
        bars_right = (w / 2.0) + (strip_w / 2.0)
        element_gap = 14.0
        cancel_size = 22.0
        cancel_x = bars_right + element_gap
        cancel_y = (h - cancel_size) / 2.0
        self.dictation_cancel_rect = QRect(int(cancel_x - 5), int(cancel_y - 5), int(cancel_size + 10), int(cancel_size + 10))

        self.animate_to(220, 36, duration=220)
        self.update()
        if hasattr(self, "dictation_abort_timer"):
            self.dictation_abort_timer.start(3500)
        # Give focus back to the app the user was typing into
        QTimer.singleShot(40, self._restore_dictation_focus)

    def collapse_dictation(self):
        """Return the notch to its ground state after dictation ends."""
        if hasattr(self, "dictation_abort_timer"):
            self.dictation_abort_timer.stop()
        was_dictating = getattr(self, "dictation_in_notch", False)
        self.dictation_in_notch = False
        self.dictation_levels = []
        self.dictation_partial = ""
        self.hover_dictation_cancel = False
        self.dictation_cancel_rect = QRect()
        self.ai_is_listening = False
        self.setCursor(Qt.CursorShape.ArrowCursor)
        if was_dictating or self.height() > self.idle_h + 4:
            # Don't force-kill a running timer; just leave dictation UI
            if self.timer_is_running:
                self._is_hovered = False
                self.animate_to(self.calc_notch_timer_width() if hasattr(self, "calc_notch_timer_width") else self.hover_w, self.expanded_row_height())
                self.update()
            else:
                self.collapse_to_idle(force=True)
                # If the user is on Classic UI, hide the temporary Notch HUD again.
                ui_style = config.load_ui_style("classic")
                if ui_style != "notch":
                    QTimer.singleShot(320, self.hide)

    def _on_dictation_timeout_abort(self):
        """Automatically abort dictation and collapse notch if no voice input for a few seconds."""
        if getattr(self, "dictation_in_notch", False):
            self.cancel_dictation()

    def _restore_dictation_focus(self):
        if getattr(self, "voice_command_in_notch", False):
            return
        hwnd = getattr(self.dictation_service, "_target_hwnd", None)
        if hwnd:
            text_inject.focus_hwnd(hwnd)

    # ------------------------------------------------------------------
    # Voice Commands ("Ticky ..." wake-word & push-to-command)
    # ------------------------------------------------------------------
    def toggle_voice_command(self):
        """Global-hotkey entry (Alt+V): start or cancel voice command listening."""
        if getattr(self, "voice_command_in_notch", False) or (
            hasattr(self, "voice_command_service") and self.voice_command_service.is_active_command
        ):
            self.cancel_voice_command()
        else:
            self.start_voice_command()

    def start_voice_command(self):
        """Snapshot pre-voice state, show listening HUD, and capture one command."""
        if not hasattr(self, "voice_command_service"):
            return
        if self.voice_command_service.is_active_command:
            return
        if hasattr(self, "dictation_service") and self.dictation_service.is_active:
            self.cancel_dictation()
        self._capture_voice_restore_snapshot()
        self.voice_command_service.start_active()

    def cancel_voice_command(self):
        """Abort push-to-command listening and restore previous notch state."""
        if hasattr(self, "voice_command_service") and self.voice_command_service.is_active_command:
            self.voice_command_service.cancel_active()
        self.voice_command_in_notch = False
        self.dictation_in_notch = False
        self.dictation_levels = []
        self.dictation_partial = ""
        self.hover_dictation_cancel = False
        self.dictation_cancel_rect = QRect()
        self.ai_is_listening = False
        self.setCursor(Qt.CursorShape.ArrowCursor)
        if getattr(self, "_voice_restore_snapshot", None) is not None:
            self._on_voice_auto_return_timeout()
        else:
            self.collapse_to_idle(force=True)

    def _on_voice_wake_processing(self, active: bool):
        self._voice_wake_processing = bool(active)
        self.update()

    def _on_voice_cmd_state_changed(self, state: str):
        if state in ("listening", "transcribing"):
            self._exit_conflicting_modes("dictation")
            self.unhover_collapse_timer.stop()
            if hasattr(self, "sub_pill_hover_timer"):
                self.sub_pill_hover_timer.stop()
            if hasattr(self, "sub_pill_leave_timer"):
                self.sub_pill_leave_timer.stop()
            if hasattr(self, "sub_pill") and self.sub_pill and self.sub_pill.isVisible():
                self.sub_pill.hide_animated()
            self.cancel_idle_animations()
            self.voice_command_in_notch = True
            self.dictation_in_notch = True
            self.dictation_partial = "Listening for command..." if state == "listening" else "Processing command..."
            self.hover_dictation_cancel = False
            self._is_hovered = True
            self.ai_is_listening = True
            if not self.isVisible():
                self.show()
            self.wake_to_opaque(duration=180)
            self.animate_to(220, 36, duration=220)
            self.update()
        else:
            if getattr(self, "voice_command_in_notch", False):
                self.voice_command_in_notch = False
                self.dictation_in_notch = False
                self.dictation_levels = []
                self.dictation_partial = ""
                self.hover_dictation_cancel = False
                self.dictation_cancel_rect = QRect()
                self.ai_is_listening = False
                self.setCursor(Qt.CursorShape.ArrowCursor)
                self.update()

    def _on_voice_cmd_levels(self, levels):
        if getattr(self, "voice_command_in_notch", False):
            self.dictation_levels = levels or []
            self.update()

    def _on_voice_cmd_feedback(self, message: str):
        # Restore state if a hotkey session ended with unrecognized / empty input
        if getattr(self, "_voice_restore_snapshot", None) is not None and not getattr(self, "_voice_auto_return_active", False):
            self._on_voice_auto_return_timeout()

    def _is_cursor_inside_notch_or_subpill(self) -> bool:
        pos = QCursor.pos()
        if self.geometry().contains(pos):
            return True
        if hasattr(self, "sub_pill") and self.sub_pill and self.sub_pill.isVisible():
            if self.sub_pill.geometry().contains(pos):
                return True
        return False

    def _snapshot_current_state(self) -> dict:
        """Capture visible, translucency, page, timer, media, and modal state."""
        was_trans = getattr(self, "is_translucent", False) or (getattr(self, "_idle_translucent_opacity", 1.0) < 0.99)
        return {
            "visible": self.isVisible(),
            "translucent": was_trans,
            "hovered": bool(self._is_hovered),
            "notch_page": getattr(self, "notch_page", 0),
            "timer_in_notch": bool(getattr(self, "timer_in_notch", False)),
            "timer_is_running": bool(getattr(self, "timer_is_running", False)),
            "media_in_notch": bool(getattr(self, "media_in_notch", False)),
            "tasks_in_notch": bool(getattr(self, "tasks_in_notch", False)),
            "notes_in_notch": bool(getattr(self, "notes_in_notch", False)),
            "reminders_in_notch": bool(getattr(self, "reminders_in_notch", False)),
            "calendar_in_notch": bool(getattr(self, "calendar_in_notch", False)),
            "bucket_in_notch": bool(getattr(self, "bucket_in_notch", False)),
            "ticky_drop_in_notch": bool(getattr(self, "ticky_drop_in_notch", False)),
            "brightness_in_notch": bool(getattr(self, "brightness_in_notch", False)),
            "ai_chat_in_notch": bool(getattr(self, "ai_chat_in_notch", False)),
            "voice_answer_in_notch": bool(getattr(self, "voice_answer_in_notch", False)),
        }

    def _clear_stage_overlays_for_peek(self):
        """Temporarily hide overlay widgets before displaying a compact notch peek/toast."""
        if hasattr(self, "sub_pill") and self.sub_pill and self.sub_pill.isVisible():
            self.sub_pill.hide()
        for attr in ("weather_widget", "hardware_widget", "dashboard_widget", "reminder_widget",
                     "calendar_widget", "bucket_widget", "ticky_drop_widget", "brightness_widget",
                     "agent_alert_widget", "ai_chat_widget", "app_search_widget"):
            w = getattr(self, attr, None)
            if w and w.isVisible():
                w.hide()
        for flag in ("tasks_in_notch", "notes_in_notch", "reminders_in_notch", "calendar_in_notch",
                     "bucket_in_notch", "ticky_drop_in_notch", "brightness_in_notch", "agent_alert_in_notch", "ai_chat_in_notch",
                     "app_search_in_notch", "media_in_notch",
                     "add_expanded", "empty_notes_showing", "empty_reminders_showing", "is_creating_task",
                     "is_creating_note", "is_creating_reminder", "voice_command_in_notch", "dictation_in_notch"):
            if hasattr(self, flag):
                setattr(self, flag, False)
        self.notch_page = 0
        self._is_hovered = False

    def _restore_state_snapshot(self, snap):
        """Restore whatever notch state was active prior to a temporary toast or voice peek."""
        if not snap:
            self.collapse_to_idle(force=True)
            return

        was_visible = snap.get("visible", True)
        was_translucent = snap.get("translucent", False)
        was_media = snap.get("media_in_notch", False)
        was_timer = snap.get("timer_in_notch", False)
        was_timer_running = snap.get("timer_is_running", False)
        was_page = snap.get("notch_page", 0)

        self.timer_in_notch = True if (was_timer_running or self.timer_is_running) else was_timer

        if was_media:
            self.show_media_in_notch()
            return
        if self.timer_in_notch or self.timer_is_running:
            self._exit_conflicting_modes("timer")
            self._is_hovered = False
            self.update_notch_timer_geometry()
            self.update()
            return
        if snap.get("voice_answer_in_notch"):
            self.show_voice_answer_in_notch()
            return
        if snap.get("ai_chat_in_notch"):
            self.show_ai_chat_in_notch()
            return
        if snap.get("tasks_in_notch"):
            self.show_tasks_in_notch()
            return
        if snap.get("notes_in_notch"):
            self.show_notes_in_notch()
            return
        if snap.get("reminders_in_notch"):
            self.show_reminders_in_notch()
            return
        if snap.get("calendar_in_notch"):
            self.show_calendar_in_notch()
            return
        if snap.get("bucket_in_notch"):
            self.show_bucket_in_notch()
            return
        if snap.get("ticky_drop_in_notch"):
            self.show_ticky_drop_in_notch()
            return
        if snap.get("brightness_in_notch"):
            self.show_brightness_in_notch()
            return
        if was_page == 1:
            self.show_weather_in_notch()
            return
        if was_page == 2:
            self.show_hardware_in_notch()
            return
        if snap.get("hovered") and self._is_cursor_inside_notch_or_subpill():
            self._is_hovered = True
            self.set_notch_page(0)
            return

        self.collapse_to_idle(force=True)
        if was_translucent and was_visible:
            self.fade_to_translucent(duration=900)
        if not was_visible:
            QTimer.singleShot(320, self.hide)

    def _capture_voice_restore_snapshot(self):
        """Capture whatever state the notch is currently in before a voice action temporarily takes over."""
        if getattr(self, "_voice_auto_return_active", False) and getattr(self, "_voice_restore_snapshot", None) is not None:
            return
        if getattr(self, "voice_command_in_notch", False) and getattr(self, "_voice_restore_snapshot", None) is not None:
            return
        self._voice_restore_snapshot = self._snapshot_current_state()

    def _arm_voice_auto_return(self, duration_ms: int = 4200):
        """Auto-return to the pre-voice snapshot after duration_ms unless cursor is hovered."""
        for t_attr in (
            "unhover_collapse_timer",
            "sub_pill_hover_timer",
            "sub_pill_leave_timer",
            "weather_collapse_timer",
            "hardware_collapse_timer",
            "calendar_collapse_timer",
            "bucket_collapse_timer",
            "empty_notes_restore_timer",
            "empty_reminders_restore_timer",
            "time_peek_restore_timer",
        ):
            tmr = getattr(self, t_attr, None)
            if tmr is not None:
                tmr.stop()

        if self._is_cursor_inside_notch_or_subpill():
            # Cursor is already hovering: stay open under normal hover control!
            self._cancel_voice_auto_return()
            return

        # Keep an unhovered voice view crisp without spawning the extra sub-pill toolbar underneath
        if hasattr(self, "sub_pill") and self.sub_pill and self.sub_pill.isVisible():
            self.sub_pill.hide()

        self._voice_auto_return_active = True
        self._voice_auto_return_timer.start(duration_ms)

    def _cancel_voice_auto_return(self):
        """User hovered or interacted with the voice-opened notch: hand off to normal hover control."""
        self._voice_auto_return_active = False
        if hasattr(self, "_voice_auto_return_timer"):
            self._voice_auto_return_timer.stop()
        self._voice_restore_snapshot = None

    def _on_voice_auto_return_timeout(self):
        """Restore whatever state the notch was in before the voice command triggered."""
        if not getattr(self, "_voice_auto_return_active", False) and getattr(self, "_voice_restore_snapshot", None) is None:
            return
        if self._is_cursor_inside_notch_or_subpill():
            self._cancel_voice_auto_return()
            return

        snap = self._voice_restore_snapshot
        self._voice_auto_return_active = False
        self._voice_restore_snapshot = None

        # Clear temporary time peek without disturbing active timer clock
        if self.time_peek_active:
            self.time_peek_active = False
            self.time_peek_val = 0.0
            self.target_eyes_scroll_y = 0.0
            self.eyes_scroll_y = 0.0

        self._restore_state_snapshot(snap)

    def start_voice_time_peek(self, duration_ms: int = 3800):
        """Show the idle-style scrolling time & date peek from any state, then return to previous state."""
        self._capture_voice_restore_snapshot()
        self.cancel_idle_animations()
        self.unhover_collapse_timer.stop()
        self._clear_stage_overlays_for_peek()

        if not self.isVisible():
            self.show()
        self.wake_to_opaque(duration=220)
        self.time_peek_active = True
        self.target_eyes_scroll_y = 32.0
        peek_w = self.calc_time_peek_width()
        self.animate_to(peek_w, 36, duration=280, easing=QEasingCurve.Type.OutQuad)
        self.update()
        self._arm_voice_auto_return(duration_ms)

    def _on_bluetooth_connected(self, device_name: str, battery_pct):
        self.show_status_toast({
            "kind": "bluetooth",
            "title": (device_name or "Bluetooth").strip(),
            "battery": battery_pct,
        })

    def _on_bluetooth_battery_updated(self, device_name: str, battery_pct):
        if (
            self.status_toast_active
            and isinstance(self.status_toast_data, dict)
            and self.status_toast_data.get("kind") == "bluetooth"
            and self.status_toast_data.get("title") == (device_name or "").strip()
        ):
            self.status_toast_data["battery"] = battery_pct
            new_w = self._calc_status_toast_width(self.status_toast_data)
            self.animate_to(new_w, 40, duration=200, easing=QEasingCurve.Type.OutCubic)
            self.update()

    def _on_charger_connected(self, battery_pct):
        self.show_status_toast({
            "kind": "charger",
            "title": "Charging",
            "battery": battery_pct,
        })

    def set_volume_hud_enabled(self, enabled: bool):
        """Enable or disable interception of Windows volume keys for the notch HUD."""
        if hasattr(self, "volume_hook_service") and self.volume_hook_service:
            self.volume_hook_service.set_enabled(bool(enabled))

    def _on_system_volume_changed(self, pct: int, muted: bool):
        """Show compact Volume HUD pill inside the notch when volume keys are pressed."""
        if not config.load_volume_hud_enabled(True):
            return
        label = "Muted" if muted else f"{int(pct)}%"
        self.show_status_toast(
            {"kind": "volume", "title": label, "volume": int(pct), "muted": bool(muted), "battery": None},
            duration_ms=1650,
        )

    def _calc_status_toast_width(self, data: dict) -> int:
        if data.get("kind") == "volume":
            return max(self.idle_w + 130, 264)
        font = QFont(config.load_font_family("DM Sans"))
        font.setPointSizeF(9.8)
        font.setWeight(QFont.Weight.DemiBold)
        fm = QFontMetricsF(font)
        title = str(data.get("title") or "")
        text_w = min(190.0, max(44.0, float(fm.horizontalAdvance(title))))
        right_w = 46.0 if (data.get("battery") is not None or data.get("kind") == "charger") else 24.0
        # Left padding (10) + icon badge (26) + gap (10) + text + gap (12) + right pill + right padding (12)
        return max(self.idle_w + 56, int(10.0 + 26.0 + 10.0 + text_w + 12.0 + right_w + 12.0))

    def show_status_toast(self, data: dict, duration_ms: int = 3800):
        """Display a transient Bluetooth, Charger, Capture, or Volume HUD toast in the Dynamic Island."""
        if not data:
            return
        is_vol = data.get("kind") == "volume"
        if is_vol:
            if not config.load_volume_hud_enabled(True):
                return
        else:
            if not config.load_device_notifications_enabled(True):
                return
            if getattr(self, "gaming_mode_active", False):
                return
        if (
            getattr(self, "dictation_in_notch", False)
            or getattr(self, "voice_command_in_notch", False)
            or getattr(self, "active_reminder_alert", None) is not None
            or getattr(self, "active_update_alert", None) is not None
            or getattr(self, "is_creating_task", False)
            or getattr(self, "is_creating_note", False)
            or getattr(self, "is_creating_reminder", False)
        ):
            return
        if getattr(self, "hello_peek_active", False):
            QTimer.singleShot(1400, lambda d=dict(data), ms=duration_ms: self.show_status_toast(d, ms))
            return

        was_active = bool(self.status_toast_active)
        if not was_active:
            if self._status_toast_snapshot is None:
                self._status_toast_snapshot = self._snapshot_current_state()
            self.cancel_idle_animations()
            self.unhover_collapse_timer.stop()
            self._clear_stage_overlays_for_peek()
            self.target_eyes_scroll_y = 38.0
            self.eyes_scroll_y = 38.0 if is_vol else self.eyes_scroll_y
            self.status_toast_val = max(self.status_toast_val, 0.35 if is_vol else 0.0)
            if not self.isVisible():
                self.show()
            self.wake_to_opaque(duration=180 if is_vol else 220)
            self.ensure_stays_on_top()

        self.status_toast_data = dict(data)
        self.status_toast_active = True

        target_w = self._calc_status_toast_width(self.status_toast_data)
        if not was_active or abs(self.width() - target_w) > 2 or self.height() != 40:
            self.animate_to(target_w, 40, duration=220 if is_vol else 300, easing=QEasingCurve.Type.OutCubic)
        self.status_toast_restore_timer.start(duration_ms)
        self.update()

    def end_status_toast(self):
        """Finish Bluetooth/Charger toast and restore previous notch state."""
        if not self.status_toast_active and self._status_toast_snapshot is None:
            return
        snap = self._status_toast_snapshot
        self.status_toast_active = False
        self.status_toast_data = None
        self.status_toast_val = 0.0
        self._status_toast_snapshot = None
        self.target_eyes_scroll_y = 0.0
        if snap and snap.get("hovered") and not self._is_cursor_inside_notch_or_subpill():
            snap = dict(snap)
            snap["hovered"] = False
        self._restore_state_snapshot(snap)

    def execute_voice_command(self, cmd):
        """Execute a parsed VoiceCommand using Ticky's existing UI/UX components."""
        if cmd is None:
            return
        action = getattr(cmd, "action", "")
        params = getattr(cmd, "params", {}) or {}

        self._capture_voice_restore_snapshot()
        if not self.isVisible():
            self.show()
        self.wake_to_opaque(duration=200)
        self.ensure_stays_on_top()

        if action == "toggle_gaming_mode":
            self._cancel_voice_auto_return()
            self.set_gaming_mode(params.get("enabled"), source="manual")
            return

        if action == "time_peek":
            self.start_voice_time_peek(3800)
            return

        if action == "show_tasks":
            self.show_tasks_in_notch()
            self._arm_voice_auto_return(4500)
            return

        if action == "create_task":
            self._cancel_voice_auto_return()
            self.start_notch_task_creation()
            return

        if action == "add_task":
            title = (params.get("title") or "").strip()
            if title:
                if self.main_window and hasattr(self.main_window, "tasks"):
                    if title not in self.main_window.tasks:
                        self.main_window.tasks.insert(0, title)
                        config.save_tasks(self.main_window.tasks)
                        self.main_window.update_tasks_view()
                else:
                    tasks = config.load_tasks()
                    if title not in tasks:
                        tasks.insert(0, title)
                        config.save_tasks(tasks)
                self.current_random_task = title
            self.show_tasks_in_notch()
            self._arm_voice_auto_return(4200)
            return

        if action == "set_reminder":
            import datetime
            import uuid
            reminder_data = {
                "id": str(uuid.uuid4())[:8],
                "title": params.get("title") or "Alarm",
                "hour": int(params.get("hour", 0)),
                "minute": int(params.get("minute", 0)),
                "date": params.get("date") or datetime.date.today().strftime("%Y-%m-%d"),
                "date_display": params.get("date_display") or "Today",
                "completed": False,
                "created_at": datetime.datetime.now().timestamp(),
            }
            reminders = config.load_reminders()
            reminders.insert(0, reminder_data)
            config.save_reminders(reminders)
            self.show_reminders_in_notch()
            self._arm_voice_auto_return(4200)
            return

        if action == "show_reminders":
            self.show_reminders_in_notch()
            self._arm_voice_auto_return(4500)
            return

        if action == "create_reminder":
            self._cancel_voice_auto_return()
            self.start_notch_reminder_creation()
            return

        if action == "show_notes":
            self.show_notes_in_notch()
            self._arm_voice_auto_return(4500)
            return

        if action == "add_note":
            note_text = (params.get("text") or "").strip()
            if note_text:
                if self.main_window and hasattr(self.main_window, "notes"):
                    self.main_window.notes.insert(0, note_text)
                    config.save_notes(self.main_window.notes)
                else:
                    notes = config.load_notes()
                    notes.insert(0, note_text)
                    config.save_notes(notes)
            self.show_notes_in_notch()
            self._arm_voice_auto_return(4200)
            return

        if action == "create_note":
            self._cancel_voice_auto_return()
            self.start_notch_note_creation()
            return

        if action == "show_weather":
            self.show_weather_in_notch()
            self._arm_voice_auto_return(4500)
            return

        if action == "show_hardware":
            self.show_hardware_in_notch()
            self._arm_voice_auto_return(4500)
            return

        if action == "show_calendar":
            self.show_calendar_in_notch()
            self._arm_voice_auto_return(4500)
            return

        if action == "show_ticky_drop":
            self._cancel_voice_auto_return()
            self.show_ticky_drop_in_notch(import_bucket=False)
            return

        if action == "show_bucket":
            self.show_bucket_in_notch(dragging=False)
            self._arm_voice_auto_return(4500)
            return

        if action == "show_dashboard":
            self._exit_conflicting_modes("idle")
            self._is_hovered = True
            self.set_notch_page(0)
            self._arm_voice_auto_return(4500)
            return

        if action == "show_media":
            self.show_media_in_notch()
            self._arm_voice_auto_return(4500)
            return

        if action == "media_play_pause":
            self.notch_media_play_pause()
            if not getattr(self, "media_in_notch", False):
                self.show_media_in_notch()
                self._arm_voice_auto_return(3200)
            else:
                self._cancel_voice_auto_return()
            return

        if action == "media_next":
            self.notch_media_next()
            if not getattr(self, "media_in_notch", False):
                self.show_media_in_notch()
                self._arm_voice_auto_return(3200)
            return

        if action == "media_prev":
            self.notch_media_prev()
            if not getattr(self, "media_in_notch", False):
                self.show_media_in_notch()
                self._arm_voice_auto_return(3200)
            return

        if action == "open_timer":
            self.toggle_notch_timer_standalone()
            if not self.timer_is_running:
                self._arm_voice_auto_return(4500)
            else:
                self._cancel_voice_auto_return()
            return

        if action == "start_timer":
            self._cancel_voice_auto_return()
            if not getattr(self, "timer_in_notch", False):
                self.toggle_notch_timer_standalone()
            if not self.timer_is_running:
                self.toggle_notch_timer_playback()
            return

        if action == "pause_timer":
            if getattr(self, "timer_in_notch", False) and self.timer_is_running:
                self.toggle_notch_timer_playback()
            self._arm_voice_auto_return(3500)
            return

        if action == "show_ai_chat":
            self._cancel_voice_auto_return()
            self.show_ai_chat_in_notch()
            return

        if action == "ask_ai":
            # Keep the pre-voice snapshot so this compact view auto-falls-back.
            self.show_voice_answer_in_notch((params.get("query") or "").strip())
            self._arm_voice_auto_return(12000)
            return

        if action == "app_search":
            self._cancel_voice_auto_return()
            if not getattr(self, "app_search_in_notch", False):
                self.open_app_search()
            query = (params.get("query") or "").strip()
            if query and hasattr(self, "app_search_widget") and self.app_search_widget and hasattr(self.app_search_widget, "search_input"):
                self.app_search_widget.search_input.setText(query)
            return

        if action == "collapse":
            self._cancel_voice_auto_return()
            self.collapse_to_idle(force=True)
            return

    def _on_dictation_state_changed(self, state: str):
        if state in (DictationState.LISTENING.value, DictationState.TRANSCRIBING.value, DictationState.STARTING.value):
            self.ai_is_listening = True
        self.update()

    def _on_dictation_levels(self, levels):
        if not getattr(self, "dictation_in_notch", False):
            return
        self.dictation_levels = levels or []
        # Reset the silence abort countdown if active voice input is sensed
        if levels and max(levels) > 0.08 and hasattr(self, "dictation_abort_timer"):
            self.dictation_abort_timer.start(3500)
        self.update()

    def _on_dictation_partial(self, text: str):
        self.dictation_partial = text or ""
        self.update()

    def _on_dictation_error(self, message: str):
        # Surface briefly via partial label area; session_ended will collapse
        self.dictation_partial = message or "Dictation unavailable"
        self.update()

    def _on_dictation_session_ended(self, reason: str):
        # Preserve committed text always; collapse HUD only if still in dictation mode
        if getattr(self, "dictation_in_notch", False):
            QTimer.singleShot(40, self.collapse_dictation)

    def _paint_dictation_hud(self, painter, w: float, h: float, accent_color: QColor):
        """Draw live bidirectional waveform + mic icon + cancel button inside the listening notch."""
        center_x = w / 2.0
        center_y = h / 2.0

        # Larger visualizer bars centered in the listening notch
        BAR_N = 7
        gap = 3.6
        bar_w = 4.2
        strip_w = BAR_N * bar_w + (BAR_N - 1) * gap
        bars_left = center_x - strip_w / 2.0
        bars_right = center_x + strip_w / 2.0
        max_half = min(12.5, (h - 8.0) / 2.0)

        # Bring mic and close button closer to the visualizer
        element_gap = 14.0

        # Microphone icon on the left
        mic_size = 17.0
        mic_x = bars_left - element_gap - mic_size
        mic_y = (h - mic_size) / 2.0

        # Subtle glow ring around mic icon
        mic_glow = QColor(accent_color)
        mic_glow.setAlpha(35)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(mic_glow))
        painter.drawEllipse(QRectF(mic_x - 3.0, mic_y - 3.0, mic_size + 6.0, mic_size + 6.0))

        mic_col = QColor(accent_color)
        svg_mic = DICTATION_MIC_SVG.replace("COLOR_PLACEHOLDER", mic_col.name())
        renderer_mic = QSvgRenderer(QByteArray(svg_mic.encode("utf-8")))
        renderer_mic.render(painter, QRectF(mic_x, mic_y, mic_size, mic_size))

        # Audio visualizer bars (larger, thicker, and dynamic)
        levels = list(getattr(self, "dictation_levels", []) or [])
        if levels:
            step = max(1, len(levels) // BAR_N)
            samples = [levels[min(len(levels) - 1, i * step)] for i in range(BAR_N)]
        else:
            samples = [0.08] * BAR_N

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(QColor(255, 255, 255, 255)))
        for i, amp in enumerate(samples):
            amp = max(0.08, min(1.0, float(amp)))
            bar_h = max(4.5, amp * max_half * 2.0)
            x = bars_left + i * (bar_w + gap)
            painter.drawRoundedRect(
                QRectF(x, center_y - bar_h / 2.0, bar_w, bar_h),
                bar_w / 2.0,
                bar_w / 2.0
            )

        # Cancel / close button on the right of the visualizer
        cancel_size = 22.0
        cancel_x = bars_right + element_gap
        cancel_y = (h - cancel_size) / 2.0
        # Generous hitbox for effortless clickability
        self.dictation_cancel_rect = QRect(int(cancel_x - 5), int(cancel_y - 5), int(cancel_size + 10), int(cancel_size + 10))

        hover = getattr(self, "hover_dictation_cancel", False)
        btn_rect = QRectF(cancel_x, cancel_y, cancel_size, cancel_size)

        btn_bg = QColor(255, 255, 255, 60 if hover else 28)
        btn_border = QColor(255, 255, 255, 95 if hover else 48)
        painter.setPen(QPen(btn_border, 1.0))
        painter.setBrush(QBrush(btn_bg))
        painter.drawEllipse(btn_rect)

        # Crisp cross icon centered inside button
        cross_pen = QColor(255, 255, 255, 255 if hover else 205)
        painter.setPen(QPen(cross_pen, 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        cx = cancel_x + cancel_size / 2.0
        cy = cancel_y + cancel_size / 2.0
        arm = 3.6
        painter.drawLine(QPointF(cx - arm, cy - arm), QPointF(cx + arm, cy + arm))
        painter.drawLine(QPointF(cx + arm, cy - arm), QPointF(cx - arm, cy + arm))

    # ------------------------------------------------------------------
    # System-Wide App & Software Search (Alt + W)
    # ------------------------------------------------------------------
    def toggle_app_search(self):
        """Toggle system-wide app search HUD in notch."""
        if getattr(self, "app_search_in_notch", False):
            self.collapse_app_search()
        else:
            self.open_app_search()

    def open_app_search(self):
        """
        Expand notch horizontally first, spawn search input, and focus.
        As user enters text, notch expands vertically showing top 4 results + scroll.
        """
        self._exit_conflicting_modes("app_search")
        self.app_search_in_notch = True
        self._is_hovered = False
        # A collapse timer armed by the stage search replaced (the add capsule arms a
        # 5s one) would otherwise drop the search HUD to the ground state mid-typing.
        self.unhover_collapse_timer.stop()
        if hasattr(self, "sub_pill_hover_timer"):
            self.sub_pill_hover_timer.stop()
        if hasattr(self, "sub_pill_leave_timer"):
            self.sub_pill_leave_timer.stop()
        if hasattr(self, "empty_reminders_restore_timer"):
            self.empty_reminders_restore_timer.stop()
        if hasattr(self, "empty_notes_restore_timer"):
            self.empty_notes_restore_timer.stop()
        if hasattr(self, "timer_stopped_collapse_timer"):
            self.timer_stopped_collapse_timer.stop()
        self._notch_had_activation = False

        if hasattr(self, "sub_pill") and self.sub_pill and self.sub_pill.isVisible():
            self.sub_pill.hide_animated()

        self.show()
        self.raise_()
        self.activateWindow()
        self.ensure_stays_on_top()

        # Step 1: Expand horizontally first (single row capsule)
        target_w = 480
        target_h = 48
        self.animate_to(target_w, target_h, duration=220, easing=QEasingCurve.Type.OutCubic)

        if hasattr(self, "app_search_widget") and self.app_search_widget:
            self.app_search_widget.reset_state()
            self.app_search_widget.show()
            self.update_app_search_geometry()
            QTimer.singleShot(60, self.app_search_widget.focus_input)

        if sys.platform == "win32" and user32:
            try:
                user32.SetForegroundWindow(int(self.winId()))
            except Exception:
                pass

    def collapse_app_search(self):
        """Collapse app search HUD back to idle ground state."""
        if not getattr(self, "app_search_in_notch", False):
            return
        self.app_search_in_notch = False
        if hasattr(self, "app_search_widget") and self.app_search_widget:
            self.app_search_widget.hide()
            self.app_search_widget.reset_state()

        self.collapse_to_idle(force=True)

        ui_style = config.load_ui_style("classic")
        if ui_style != "notch":
            QTimer.singleShot(280, self.hide)

    def _on_app_search_geometry_requested(self, target_h: int):
        """Simultaneously adjust vertical expansion when characters are entered/cleared."""
        if not getattr(self, "app_search_in_notch", False):
            return
        self.animate_to(480, target_h, duration=200, easing=QEasingCurve.Type.OutCubic)
        self.update_app_search_geometry()

    def _on_app_search_launched(self, app_item):
        """App launched by user click or Enter key -> collapse notch."""
        self.collapse_app_search()

    def update_app_search_geometry(self):
        """Keep child search widget bounds aligned within notch."""
        if hasattr(self, "app_search_widget") and self.app_search_widget:
            margin_x = 12
            top_y = 2
            w = max(100, int(self.width() - (margin_x * 2)))
            h = max(30, int(self.height() - top_y - 4))
            self.app_search_widget.setGeometry(margin_x, top_y, w, h)

    # ---------------------------------------------------------------------------
    # State 2 Multi-Page Navigation (0: Normal Tasks/Time, 1: Weather, 2: System Stats)
    # ---------------------------------------------------------------------------
    def _get_notch_page_dimensions(self, page: int):
        """Returns the optimal (width, height) tailored for the active notch page."""
        if getattr(self, "bucket_in_notch", False):
            return BUCKET_NOTCH_WIDTH, BUCKET_NOTCH_HEIGHT
        if getattr(self, "ticky_drop_in_notch", False):
            return DROP_NOTCH_WIDTH, DROP_NOTCH_HEIGHT
        if getattr(self, "brightness_in_notch", False):
            return BRIGHTNESS_NOTCH_WIDTH, BRIGHTNESS_NOTCH_HEIGHT
        if getattr(self, "agent_alert_in_notch", False):
            return preferred_alert_dimensions(getattr(self, "_active_agent_alert", None))
        if page == 1:
            return WEATHER_NOTCH_WIDTH, WEATHER_NOTCH_HEIGHT
        elif page == 2:
            show_top = config.load_hardware_show_top_consumers(False)
            h = HARDWARE_NOTCH_HEIGHT if show_top else HARDWARE_NOTCH_COMPACT_HEIGHT
            return HARDWARE_NOTCH_WIDTH, h
        else:
            expanded_w = self.calc_add_expanded_width() if getattr(self, "add_expanded", False) else self.calc_expanded_width()
            if self._stage_owns_notch_off_page() or not self._is_hovered:
                return expanded_w, self.NOTCH_ROW_HEIGHT
            # The hovered State 2 row is the dashboard: header row on top, blocks below it.
            return max(expanded_w, DASHBOARD_NOTCH_WIDTH), DASHBOARD_NOTCH_HEIGHT

    def _stage_owns_notch_off_page(self):
        """True when a stage other than the plain State 2 hover owns the notch.

        Pages (Weather, Hardware) belong to State 2 alone, so every one of these
        stages both blocks switching to a page and invalidates the current one.
        """
        return bool(getattr(self, "add_expanded", False)
                    or getattr(self, "is_creating_task", False)
                    or getattr(self, "is_creating_note", False)
                    or getattr(self, "is_creating_reminder", False)
                    or getattr(self, "notes_in_notch", False)
                    or getattr(self, "empty_notes_showing", False)
                    or getattr(self, "tasks_in_notch", False)
                    or getattr(self, "reminders_in_notch", False)
                    or getattr(self, "timer_in_notch", False)
                    or getattr(self, "timer_is_running", False)
                    or getattr(self, "media_in_notch", False)
                    or getattr(self, "ai_chat_in_notch", False)
                    or getattr(self, "dictation_in_notch", False)
                    or getattr(self, "app_search_in_notch", False)
                    or getattr(self, "calendar_in_notch", False)
                    or getattr(self, "bucket_in_notch", False)
                    or getattr(self, "ticky_drop_in_notch", False)
                    or getattr(self, "brightness_in_notch", False)
                    or getattr(self, "agent_alert_in_notch", False)
                    or getattr(self, "active_reminder_alert", None) is not None
                    or getattr(self, "active_update_alert", None) is not None)

    def set_notch_page(self, page: int):
        """Switch active page in State 2 (0=Tasks/Time, 1=Weather, 2=Hardware Monitor) with smooth adaptive expansion."""
        page = max(0, min(2, page))
        if page != 0 and self._stage_owns_notch_off_page():
            return
        self.notch_page = page
        target_w, target_h = self._get_notch_page_dimensions(page)
        self.hover_w = target_w
        self.hover_h = target_h
        if self._is_hovered or self.height() > 38:
            self.animate_to(target_w, target_h, duration=160, easing=QEasingCurve.Type.OutQuad)
        self._update_notch_page_view()

    def _dashboard_page_active(self):
        """True when the plain State 2 hover is showing the dashboard page."""
        return bool(self._is_hovered
                    and self.notch_page == 0
                    and not self._stage_owns_notch_off_page())

    def _update_notch_page_view(self):
        """Synchronize visibility and layout of page widgets according to notch_page."""
        self._set_dashboard_visible(self._dashboard_page_active())

        if not self._is_hovered and self.height() <= 38:
            if hasattr(self, "weather_widget") and self.weather_widget:
                self.weather_widget.hide()
            if hasattr(self, "hardware_widget") and self.hardware_widget:
                self.hardware_widget.hide()
            return

        if self._stage_owns_notch_off_page():
            if hasattr(self, "weather_widget") and self.weather_widget:
                self.weather_widget.hide()
            if hasattr(self, "hardware_widget") and self.hardware_widget:
                self.hardware_widget.hide()
            return

        if self.notch_page == 0:
            if hasattr(self, "weather_widget") and self.weather_widget:
                self.weather_widget.hide()
            if hasattr(self, "hardware_widget") and self.hardware_widget:
                self.hardware_widget.hide()
        elif self.notch_page == 1:
            if hasattr(self, "hardware_widget") and self.hardware_widget:
                self.hardware_widget.hide()
            if hasattr(self, "weather_widget") and self.weather_widget:
                self.update_weather_geometry()
                self.weather_widget.show()
                self.weather_widget.raise_()
        elif self.notch_page == 2:
            if hasattr(self, "weather_widget") and self.weather_widget:
                self.weather_widget.hide()
            if hasattr(self, "hardware_widget") and self.hardware_widget:
                self.update_hardware_geometry()
                self.hardware_widget.show()
                self.hardware_widget.raise_()

        self.update()

    @property
    def weather_in_notch(self):
        return getattr(self, "notch_page", 0) == 1 and (self._is_hovered or self.height() > 38) and not getattr(self, "media_in_notch", False)

    @weather_in_notch.setter
    def weather_in_notch(self, val):
        if val:
            if getattr(self, "media_in_notch", False):
                self._clear_media_in_notch()
            self.set_notch_page(1)
        elif getattr(self, "notch_page", 0) == 1:
            self.set_notch_page(0)

    @property
    def hardware_in_notch(self):
        return getattr(self, "notch_page", 0) == 2 and (self._is_hovered or self.height() > 38) and not getattr(self, "media_in_notch", False)

    @hardware_in_notch.setter
    def hardware_in_notch(self, val):
        if val:
            if getattr(self, "media_in_notch", False):
                self._clear_media_in_notch()
            self.set_notch_page(2)
        elif getattr(self, "notch_page", 0) == 2:
            self.set_notch_page(0)

    def show_weather_in_notch(self):
        """Expands the notch into the weather page (Page 1)."""
        self.cancel_idle_animations()
        self.add_expanded = False
        self._is_hovered = True
        self.set_notch_page(1)

    def toggle_weather_in_notch(self):
        if getattr(self, "notch_page", 0) == 1 and (self._is_hovered or self.height() > 38):
            self.set_notch_page(0)
        else:
            self.show_weather_in_notch()

    def collapse_weather(self):
        """Collapse the weather page back to page 0 or idle."""
        self.set_notch_page(0)
        self.collapse_to_idle(force=True)

    def _on_weather_unhover_timeout(self):
        if getattr(self, "notch_page", 0) != 1:
            return
        if self.geometry().contains(QCursor.pos()):
            return
        self.collapse_weather()

    def update_weather_geometry(self):
        """Keep the weather panel bounds aligned within the notch."""
        if hasattr(self, "weather_widget") and self.weather_widget:
            margin_x = 10
            top_y = 4
            w = max(100, int(self.width() - (margin_x * 2)))
            h = max(30, int(self.height() - top_y - 14))
            self.weather_widget.setGeometry(margin_x, top_y, w, h)

    def show_hardware_in_notch(self):
        """Expands the notch into the hardware monitor page (Page 2)."""
        self.cancel_idle_animations()
        self.add_expanded = False
        self._is_hovered = True
        self.set_notch_page(2)

    def toggle_hardware_in_notch(self):
        if getattr(self, "notch_page", 0) == 2 and (self._is_hovered or self.height() > 38):
            self.set_notch_page(0)
        else:
            self.show_hardware_in_notch()

    def collapse_hardware(self):
        """Collapse the hardware page back to page 0 or idle."""
        self.set_notch_page(0)
        self.collapse_to_idle(force=True)

    def _on_hardware_unhover_timeout(self):
        if getattr(self, "notch_page", 0) != 2:
            return
        if self.geometry().contains(QCursor.pos()):
            return
        self.collapse_hardware()

    def update_hardware_geometry(self):
        """Keep the hardware panel bounds aligned within the notch."""
        if hasattr(self, "hardware_widget") and self.hardware_widget:
            margin_x = 10
            top_y = 4
            w = max(100, int(self.width() - (margin_x * 2)))
            h = max(30, int(self.height() - top_y - 14))
            self.hardware_widget.setGeometry(margin_x, top_y, w, h)

    def _set_dashboard_visible(self, visible):
        widget = getattr(self, "dashboard_widget", None)
        if widget is None:
            return
        if visible:
            self.update_dashboard_geometry()
            widget.show()
            widget.raise_()
        else:
            widget.hide()

    def update_dashboard_geometry(self):
        """Keep the dashboard blocks centred under the State 2 header row."""
        if hasattr(self, "dashboard_widget") and self.dashboard_widget:
            w = min(DASHBOARD_PANEL_W, max(100, self.width() - DASHBOARD_PADDING_X * 2))
            self.dashboard_widget.setGeometry((self.width() - w) // 2, DASHBOARD_HEADER_ROW_H,
                                              w, DASHBOARD_PANEL_H)

    def _dashboard_snapshot(self):
        """Everything the dashboard blocks show, gathered from the live app state."""
        if self.main_window and hasattr(self.main_window, "tasks"):
            tasks = list(self.main_window.tasks)
        else:
            tasks = config.load_tasks()
        apps = self.screen_time.top_today(DASHBOARD_APP_ROWS)
        active_reminders = [r for r in config.load_reminders() if not r.get("completed", False)]
        return {
            "screen_total": self.screen_time.today_seconds(),
            "apps": apps,
            "tasks": len(tasks),
            "notes": len(self.get_notes_list()),
            "reminders": len(active_reminders),
            "shortcuts": config.load_notch_shortcuts(),
        }

    def _open_dashboard_shortcut(self, index):
        slots = config.load_notch_shortcuts()
        url = (slots[index].get("url", "") if index < len(slots) else "").strip()
        if not url:
            if self.main_window and hasattr(self.main_window, "show_settings_menu"):
                self.main_window.show_settings_menu()
            return
        if not url.lower().startswith(("http://", "https://")):
            url = "https://" + url
        open_url(url)

    def show_calendar_in_notch(self):
        """Expands the notch into the full calendar and events stage."""
        self.cancel_idle_animations()
        self._exit_conflicting_modes("calendar")
        self.calendar_in_notch = True
        self._is_hovered = True
        if not self.isVisible():
            self.show()
        if hasattr(self, "calendar_widget") and self.calendar_widget:
            self.calendar_widget.reset_view()
            cal_h = self.calendar_widget.preferred_height() + 24
            target_w = max(500, CALENDAR_NOTCH_WIDTH)
            self.animate_to(target_w, cal_h)
            self.update_calendar_geometry()
            self.calendar_widget.show()
            self.calendar_widget.raise_()
        self.update()

    def toggle_calendar_in_notch(self):
        if getattr(self, "calendar_in_notch", False):
            self.collapse_calendar()
        else:
            self.show_calendar_in_notch()

    def collapse_calendar(self):
        """Collapse the calendar page back to idle."""
        if not getattr(self, "calendar_in_notch", False):
            return
        self.calendar_in_notch = False
        if hasattr(self, "calendar_widget") and self.calendar_widget:
            self.calendar_widget.hide()
        if hasattr(self, "calendar_collapse_timer"):
            self.calendar_collapse_timer.stop()
        self.collapse_to_idle(force=True)

    def _on_calendar_unhover_timeout(self):
        if not getattr(self, "calendar_in_notch", False):
            return
        if self.geometry().contains(QCursor.pos()):
            return
        self.collapse_calendar()

    def _on_calendar_height_changed(self, new_content_h):
        if getattr(self, "calendar_in_notch", False):
            target_h = new_content_h + 24
            target_w = max(500, CALENDAR_NOTCH_WIDTH)
            self.animate_to(target_w, target_h)

    def update_calendar_geometry(self):
        """Keep the calendar panel bounds aligned within the notch."""
        if hasattr(self, "calendar_widget") and self.calendar_widget:
            # Every column of the panel is fixed width, so any slack would be
            # scattered between them as uneven gaps: hand it its natural width
            # and centre that inside the notch borders.
            w = min(CALENDAR_PANEL_W, max(100, self.width() - CALENDAR_PADDING_X * 2))
            h = max(100, self.height() - CALENDAR_PADDING_Y * 2)
            self.calendar_widget.setGeometry((self.width() - w) // 2, CALENDAR_PADDING_Y, w, h)

    # ---------------------------------------------------------------------------
    # Bucket stage: drag-and-drop capture
    # ---------------------------------------------------------------------------
    @staticmethod
    def _mime_is_useful(mime):
        if mime is None:
            return False
        if mime.hasUrls():
            for url in mime.urls():
                if url.scheme().lower() in ("http", "https", "file", "data"):
                    return True
        if mime.hasImage() or mime.hasText() or mime.hasHtml():
            return True
        for fmt in ("image/png", "image/jpeg", "image/jpg", "image/webp", "image/bmp", "image/gif", "image/tiff"):
            if mime.hasFormat(fmt):
                return True
        for fmt in mime.formats():
            if fmt.startswith("image/"):
                return True
        return False

    def _drop_blocked_by_stage(self):
        """Never hijack a notch the user is typing into or that is mid-listening."""
        return bool(getattr(self, "is_creating_task", False)
                    or getattr(self, "is_creating_note", False)
                    or getattr(self, "is_creating_reminder", False)
                    or getattr(self, "ai_chat_in_notch", False)
                    or getattr(self, "dictation_in_notch", False)
                    or getattr(self, "app_search_in_notch", False))

    def show_bucket_in_notch(self, dragging=False):
        """Open the notch as the bucket: a drop target plus the most recent captures."""
        if not getattr(self, "bucket_in_notch", False):
            self._exit_conflicting_modes("bucket")
            self.bucket_in_notch = True
            self._is_hovered = True
        self.cancel_idle_animations()
        self.bucket_collapse_timer.stop()
        # A drag never fires enterEvent, so the idle translucency fade must be
        # undone here or the drop target would stay half see-through.
        self.wake_to_opaque(duration=200)
        if not self.isVisible():
            self.show()
        if hasattr(self, "bucket_widget") and self.bucket_widget:
            self.bucket_widget.reload()
            self.bucket_widget.set_dragging(dragging)
            self.animate_to(BUCKET_NOTCH_WIDTH, BUCKET_NOTCH_HEIGHT)
            self.update_bucket_geometry()
            self.bucket_widget.show()
            self.bucket_widget.raise_()
        self.update()

    def toggle_bucket_in_notch(self):
        if getattr(self, "bucket_in_notch", False):
            self.collapse_bucket()
        else:
            self.show_bucket_in_notch()

    def collapse_bucket(self):
        if not getattr(self, "bucket_in_notch", False):
            return
        self.bucket_in_notch = False
        if hasattr(self, "bucket_widget") and self.bucket_widget:
            self.bucket_widget.set_dragging(False)
            self.bucket_widget.hide()
        self.bucket_collapse_timer.stop()
        self.collapse_to_idle(force=True)

    def start_quick_screen_capture(self):
        """Hide the notch briefly, let user drag-select a screen region, and save to clipboard + Bucket."""
        screen = self.screen() or QApplication.primaryScreen()
        self.unhover_collapse_timer.stop()
        if hasattr(self, "sub_pill_hover_timer"):
            self.sub_pill_hover_timer.stop()
        if hasattr(self, "sub_pill") and self.sub_pill and self.sub_pill.isVisible():
            self.sub_pill.hide()
        self._set_dashboard_visible(False)
        self._is_hovered = False
        self.hover_capture_btn = False
        self.cancel_idle_animations()
        self.hide()

        def _launch_overlay():
            from widgets.screen_snip import ScreenCaptureOverlay
            overlay = ScreenCaptureOverlay(screen=screen)
            self._capture_overlay = overlay
            overlay.captured.connect(self._on_screen_captured)
            overlay.cancelled.connect(self._on_screen_capture_cancelled)
            overlay.show()
            overlay.activateWindow()
            overlay.raise_()

        QTimer.singleShot(180, _launch_overlay)

    def _on_screen_captured(self, img):
        self._capture_overlay = None
        from utils import bucket_service
        stamp = QDateTime.currentDateTime().toString("hh-mm-ss")
        bucket_service.capture_image(img, title=f"Screenshot {stamp}")
        self.collapse_to_idle(force=True)
        self.show()
        self.ensure_stays_on_top()
        self.show_status_toast({"kind": "capture", "title": "Saved to Bucket", "battery": None}, duration_ms=2400)

    def _on_screen_capture_cancelled(self):
        self._capture_overlay = None
        self.collapse_to_idle(force=True)
        self.show()
        self.ensure_stays_on_top()

    def _on_bucket_unhover_timeout(self):
        if not getattr(self, "bucket_in_notch", False) or getattr(self, "_drag_over", False):
            return
        if getattr(self, "_is_dragging_out", False):
            return
        if self.geometry().contains(QCursor.pos()):
            self.bucket_collapse_timer.start(BUCKET_UNHOVER_TIMEOUT_MS)
            return
        self.collapse_bucket()

    def update_bucket_geometry(self):
        """Keep the bucket panel centred inside the notch borders."""
        if hasattr(self, "bucket_widget") and self.bucket_widget:
            w = min(BUCKET_PANEL_W, max(100, self.width() - BUCKET_PADDING_X * 2))
            h = max(60, self.height() - BUCKET_PADDING_Y * 2)
            self.bucket_widget.setGeometry((self.width() - w) // 2, BUCKET_PADDING_Y, w, h)

    def show_ticky_drop_in_notch(self, import_bucket: bool = False):
        """Open Ticky Drop in the notch for zero-app QR LAN transfers."""
        if not getattr(self, "ticky_drop_in_notch", False):
            self._exit_conflicting_modes("ticky_drop")
            self.ticky_drop_in_notch = True
            self._is_hovered = True
        self.cancel_idle_animations()
        self.wake_to_opaque(duration=200)
        if not self.isVisible():
            self.show()
        if hasattr(self, "ticky_drop_widget") and self.ticky_drop_widget:
            if import_bucket and not self.ticky_drop_service.list_items():
                self.ticky_drop_service.import_from_bucket()
            self.ticky_drop_widget.activate_session()
            self.animate_to(DROP_NOTCH_WIDTH, DROP_NOTCH_HEIGHT)
            self.update_ticky_drop_geometry()
            self.ticky_drop_widget.show()
            self.ticky_drop_widget.raise_()
        self.update()

    def collapse_ticky_drop(self):
        if not getattr(self, "ticky_drop_in_notch", False):
            return
        self.ticky_drop_in_notch = False
        if hasattr(self, "ticky_drop_widget") and self.ticky_drop_widget:
            self.ticky_drop_widget.hide()
        if hasattr(self, "ticky_drop_service") and self.ticky_drop_service:
            self.ticky_drop_service.stop_server()
        self.collapse_to_idle(force=True)

    def update_ticky_drop_geometry(self):
        if hasattr(self, "ticky_drop_widget") and self.ticky_drop_widget:
            w = max(200, self.width() - DROP_PADDING_X * 2)
            h = max(100, self.height() - DROP_PADDING_Y * 2)
            self.ticky_drop_widget.setGeometry((self.width() - w) // 2, DROP_PADDING_Y, w, h)

    def show_brightness_in_notch(self):
        """Open Display Brightness subpage with a live horizontal brightness bar."""
        if not getattr(self, "brightness_in_notch", False):
            self._exit_conflicting_modes("brightness")
            self.brightness_in_notch = True
            self._is_hovered = True
        self.brightness_collapse_timer.stop()
        self.cancel_idle_animations()
        self.wake_to_opaque(duration=200)
        if not self.isVisible():
            self.show()
        if hasattr(self, "brightness_widget") and self.brightness_widget:
            self.brightness_widget.refresh_brightness()
            self.animate_to(BRIGHTNESS_NOTCH_WIDTH, BRIGHTNESS_NOTCH_HEIGHT)
            self.update_brightness_geometry()
            self.brightness_widget.show()
            self.brightness_widget.raise_()
        self.update()

    def toggle_brightness_in_notch(self):
        if getattr(self, "brightness_in_notch", False):
            self.collapse_brightness()
        else:
            self.show_brightness_in_notch()

    def collapse_brightness(self):
        if not getattr(self, "brightness_in_notch", False):
            return
        self.brightness_in_notch = False
        if hasattr(self, "brightness_widget") and self.brightness_widget:
            self.brightness_widget.hide()
        self.brightness_collapse_timer.stop()
        self.collapse_to_idle(force=True)

    def _on_brightness_back(self):
        """Return smoothly from Brightness subpage back to the hovered Dashboard."""
        if not getattr(self, "brightness_in_notch", False):
            return
        self.brightness_in_notch = False
        self.brightness_collapse_timer.stop()
        if hasattr(self, "brightness_widget") and self.brightness_widget:
            self.brightness_widget.hide()
        self._is_hovered = True
        self.notch_page = 0
        self.pick_random_task()
        target_w, target_h = self._get_notch_page_dimensions(0)
        self.animate_to(target_w, target_h)
        self._update_notch_page_view()
        self.update()

    def _on_brightness_unhover_timeout(self):
        if not getattr(self, "brightness_in_notch", False):
            return
        if self.geometry().contains(QCursor.pos()):
            self.brightness_collapse_timer.start(BUCKET_UNHOVER_TIMEOUT_MS)
            return
        self.collapse_brightness()

    def update_brightness_geometry(self):
        if hasattr(self, "brightness_widget") and self.brightness_widget:
            w = min(BRIGHTNESS_NOTCH_WIDTH - BRIGHTNESS_PADDING_X * 2, max(160, self.width() - BRIGHTNESS_PADDING_X * 2))
            h = max(48, self.height() - BRIGHTNESS_PADDING_Y * 2)
            self.brightness_widget.setGeometry((self.width() - w) // 2, BRIGHTNESS_PADDING_Y, w, h)

    # ------------------------------------------------------------------
    # Agent Bridge Alert Lifecycle (Completions, Permissions & Inputs)
    # ------------------------------------------------------------------
    def _on_agent_bridge_event(self, event: dict):
        if not isinstance(event, dict) or getattr(self, "gaming_mode_active", False):
            return
        if getattr(self, "agent_alert_in_notch", False):
            self._agent_alert_queue.append(dict(event))
            if hasattr(self, "agent_alert_widget") and self.agent_alert_widget and self._active_agent_alert:
                self.agent_alert_widget.set_event(self._active_agent_alert, len(self._agent_alert_queue))
            return
        self._present_agent_alert(event)

    def _present_agent_alert(self, event: dict):
        if not isinstance(event, dict):
            return
        if self._agent_alert_snapshot is None and not getattr(self, "agent_alert_in_notch", False):
            self._agent_alert_snapshot = self._snapshot_current_state()
        self._exit_conflicting_modes("agent_alert")
        self._unread_agent_alert = None
        self._active_agent_alert = dict(event)
        self.agent_alert_in_notch = True
        self._is_hovered = True
        self.agent_alert_restore_timer.stop()
        self.cancel_idle_animations()
        self.wake_to_opaque(duration=200)
        if not self.isVisible():
            self.show()
        self.ensure_stays_on_top()

        if hasattr(self, "agent_alert_widget") and self.agent_alert_widget:
            self.agent_alert_widget.set_event(self._active_agent_alert, len(self._agent_alert_queue))
            tw, th = preferred_alert_dimensions(self._active_agent_alert)
            self.animate_to(tw, th)
            self.update_agent_alert_geometry()
            self.agent_alert_widget.show()
            self.agent_alert_widget.raise_()
            if self._active_agent_alert.get("kind") == "input" and self._active_agent_alert.get("requires_decision"):
                self.activateWindow()
                self.agent_alert_widget.input_edit.setFocus()

        if self._active_agent_alert.get("kind") == "completed" and not self._active_agent_alert.get("requires_decision"):
            self.agent_alert_restore_timer.start(7500)
        self.update()

    def _advance_or_close_agent_alert(self, store_unread: bool = False):
        self.agent_alert_restore_timer.stop()
        prev = self._active_agent_alert
        if store_unread and prev and prev.get("kind") == "completed":
            self._unread_agent_alert = dict(prev)

        if self._agent_alert_queue:
            nxt = self._agent_alert_queue.pop(0)
            self._active_agent_alert = None
            self._present_agent_alert(nxt)
            return

        snap = self._agent_alert_snapshot
        self._agent_alert_snapshot = None
        self._active_agent_alert = None
        self.agent_alert_in_notch = False
        if hasattr(self, "agent_alert_widget") and self.agent_alert_widget:
            self.agent_alert_widget.hide()
        if snap and snap.get("hovered") and not self._is_cursor_inside_notch_or_subpill():
            snap = dict(snap)
            snap["hovered"] = False
        self._restore_state_snapshot(snap)
        self.update()

    def _on_agent_alert_auto_timeout(self):
        if not getattr(self, "agent_alert_in_notch", False):
            return
        if self.geometry().contains(QCursor.pos()):
            self.agent_alert_restore_timer.start(3500)
            return
        self._advance_or_close_agent_alert(store_unread=True)

    def _on_agent_decision_made(self, event_id: str, decision: str, text: str):
        if hasattr(self, "agent_bridge_service") and self.agent_bridge_service and event_id:
            self.agent_bridge_service.resolve_event(event_id, decision, text)
        self._advance_or_close_agent_alert(store_unread=False)

    def _on_agent_switch_requested(self, event: dict):
        if hasattr(self, "agent_bridge_service") and self.agent_bridge_service:
            self.agent_bridge_service.switch_to_event_window(event)
        self._advance_or_close_agent_alert(store_unread=False)

    def _on_agent_dismissed(self, _event_id: str):
        self._advance_or_close_agent_alert(store_unread=False)

    def _on_agent_bridge_expired(self, event_id: str):
        self._agent_alert_queue = [e for e in self._agent_alert_queue if e.get("id") != event_id]
        if getattr(self, "agent_alert_in_notch", False) and self._active_agent_alert and self._active_agent_alert.get("id") == event_id:
            self._advance_or_close_agent_alert(store_unread=False)

    def update_agent_alert_geometry(self):
        if hasattr(self, "agent_alert_widget") and self.agent_alert_widget:
            w = max(220, self.width() - AGENT_ALERT_PADDING_X * 2)
            h = max(56, self.height() - AGENT_ALERT_PADDING_Y * 2)
            self.agent_alert_widget.setGeometry((self.width() - w) // 2, AGENT_ALERT_PADDING_Y, w, h)

    def _open_bucket_item(self, item_id):
        for item in bucket_service.load_items():
            if item.get("id") != item_id:
                continue
            if item.get("kind") == "text":
                self.open_bucket_text_in_notepad(item)
                return
            bucket_service.open_item(item)
            return
        if hasattr(self, "bucket_widget") and self.bucket_widget:
            self.bucket_widget.reload()

    def open_bucket_text_in_notepad(self, item):
        """Dropped text belongs to the notepad, so a click hands it to the inline note editor."""
        self._exit_conflicting_modes("creation")
        self.start_notch_note_creation()
        text = item.get("text", "")
        if text:
            self.note_input_edit.setPlainText(text)
            cursor = self.note_input_edit.textCursor()
            cursor.movePosition(QTextCursor.MoveOperation.End)
            self.note_input_edit.setTextCursor(cursor)
        self.note_input_edit.setFocus()

    def dragEnterEvent(self, event):
        if getattr(self, "_is_dragging_out", False):
            event.ignore()
            return
        if self._drop_blocked_by_stage() or not self._mime_is_useful(event.mimeData()):
            return
        self._drag_over = True
        if not getattr(self, "ticky_drop_in_notch", False):
            self.show_bucket_in_notch(dragging=True)
        event.setDropAction(Qt.DropAction.CopyAction)
        event.acceptProposedAction()

    def dragMoveEvent(self, event):
        if getattr(self, "_is_dragging_out", False):
            event.ignore()
            return
        if not getattr(self, "_drag_over", False) or not self._mime_is_useful(event.mimeData()):
            event.ignore()
            return
        event.setDropAction(Qt.DropAction.CopyAction)
        event.acceptProposedAction()

    def dragLeaveEvent(self, event):
        if getattr(self, "_is_dragging_out", False):
            return
        from PySide6.QtGui import QCursor
        pos = self.mapFromGlobal(QCursor.pos())
        if self.rect().contains(pos):
            return
        self._drag_over = False
        if hasattr(self, "bucket_widget") and self.bucket_widget:
            self.bucket_widget.set_dragging(False)
        if getattr(self, "bucket_in_notch", False):
            self.bucket_collapse_timer.start(BUCKET_UNHOVER_TIMEOUT_MS)
        super().dragLeaveEvent(event)

    def dropEvent(self, event):
        if getattr(self, "_is_dragging_out", False):
            event.ignore()
            return
        self._drag_over = False
        mime = event.mimeData()
        useful = self._mime_is_useful(mime)
        event.setDropAction(Qt.DropAction.CopyAction)
        event.acceptProposedAction()
        if getattr(self, "ticky_drop_in_notch", False) and hasattr(self, "ticky_drop_widget") and self.ticky_drop_widget:
            if useful:
                self.ticky_drop_widget.handle_drop_mime(mime)
            return
        captured = bucket_service.capture_mime(mime) if useful else []
        if hasattr(self, "bucket_widget") and self.bucket_widget:
            self.bucket_widget.set_dragging(False)
            self.bucket_widget.reload()
            if captured:
                plural = "s" if len(captured) > 1 else ""
                self.bucket_widget.flash(f"Saved {len(captured)} item{plural}")
            elif useful:
                self.bucket_widget.flash("Item already in bucket")
        if getattr(self, "bucket_in_notch", False):
            self.bucket_collapse_timer.start(BUCKET_UNHOVER_TIMEOUT_MS)

    def get_notes_list(self):
        if self.main_window and hasattr(self.main_window, "notes"):
            return list(self.main_window.notes)
        return config.load_notes()

    def next_notes_page(self):
        all_notes = self.get_notes_list()
        num_pages = max(1, (len(all_notes) + 2) // 3)
        if self.notch_notes_page < num_pages - 1:
            self.notch_notes_page += 1
            self.update()

    def prev_notes_page(self):
        if self.notch_notes_page > 0:
            self.notch_notes_page -= 1
            self.update()

    def _clear_copied_note_feedback(self):
        self.copied_note_idx = None
        self.update()

    def collapse_to_idle(self, force=False):
        """Collapse notch all the way back to idle pill (ground stage)."""
        if getattr(self, "active_reminder_alert", None) is not None:
            return
        if getattr(self, "active_update_alert", None) is not None:
            return
        if not force and getattr(self, "ai_chat_in_notch", False):
            return
        if not force and getattr(self, "is_creating_reminder", False):
            return
        if not force and getattr(self, "media_in_notch", False):
            return
        if not force and getattr(self, "dictation_in_notch", False):
            return
        if not force and getattr(self, "app_search_in_notch", False):
            return
        if not force and getattr(self, "calendar_in_notch", False):
            return
        if not force and getattr(self, "bucket_in_notch", False):
            return
        if not force and getattr(self, "ticky_drop_in_notch", False):
            return
        if not force and getattr(self, "brightness_in_notch", False):
            return
        if not force and getattr(self, "agent_alert_in_notch", False):
            return
        # A drag hovering the notch must not lose its drop target mid-flight.
        if getattr(self, "_drag_over", False):
            return
        if self.timer_is_running:
            return
        if force and getattr(self, "_voice_auto_return_active", False):
            self._cancel_voice_auto_return()
        self.notch_page = 0
        self.page_dot_rects = []
        if hasattr(self, "weather_widget") and self.weather_widget:
            self.weather_widget.hide()
        if hasattr(self, "hardware_widget") and self.hardware_widget:
            self.hardware_widget.hide()
        self.calendar_in_notch = False
        if hasattr(self, "calendar_widget") and self.calendar_widget:
            self.calendar_widget.hide()
        if hasattr(self, "calendar_collapse_timer"):
            self.calendar_collapse_timer.stop()
        self._exit_conflicting_modes("idle")
        if hasattr(self, "timer_stopped_collapse_timer"):
            self.timer_stopped_collapse_timer.stop()
        self.timer_in_notch = False
        self.timer_is_running = False
        self.timer_task_title = None
        self.timer_ms = 0
        self.is_active_focus = False
        self.timer_time_peek_active = False
        if hasattr(self, "notch_stopwatch_timer"):
            self.notch_stopwatch_timer.stop()
        if hasattr(self, "timer_peek_scheduler"):
            self.timer_peek_scheduler.stop()
        if hasattr(self, "timer_peek_restore_timer"):
            self.timer_peek_restore_timer.stop()
        if self.main_window and hasattr(self.main_window, "toolbar") and self.main_window.toolbar:
            if hasattr(self.main_window.toolbar, "stop_stopwatch"):
                self.main_window.toolbar.stop_stopwatch()
        self.unhover_collapse_timer.stop()
        if hasattr(self, "sub_pill_hover_timer"):
            self.sub_pill_hover_timer.stop()
        if hasattr(self, "sub_pill_leave_timer"):
            self.sub_pill_leave_timer.stop()
        if hasattr(self, "sub_pill") and self.sub_pill:
            self.sub_pill.set_vertical_mode(False)
            if self.width() <= self.idle_w + 5 and self.height() <= self.idle_h + 5:
                if self.sub_pill.isVisible():
                    self.sub_pill.hide_animated()
        self.cancel_idle_animations()
        self._is_hovered = False
        self.add_expanded = False
        self._add_expand_progress = 0.0
        self.is_creating_task = False
        self.is_creating_note = False
        self.editing_note_index = None
        if hasattr(self, "empty_notes_restore_timer"):
            self.empty_notes_restore_timer.stop()
        self.empty_notes_showing = False
        self.notes_in_notch = False
        self.notch_notes_page = 0
        self.copied_note_idx = None
        self.hovered_note_card_idx = None
        self.hovered_note_copy_idx = None
        self.hover_note_tick = False
        self.hover_note_cross = False
        self.hover_note_delete = False
        self.note_delete_rect = QRect()
        # Reset tasks-in-notch state
        self.tasks_in_notch = False
        self.notch_task_scroll = 0.0
        self.notch_task_rects = []
        self.notch_task_cb_rects = []
        self.notch_task_play_rects = []
        self.hovered_task_idx = None
        self.hovered_task_cb_idx = None
        self.hovered_task_play_idx = None
        self.completing_task_text = None
        self.complete_row_anim.stop()
        self._complete_row_progress = 0.0
        # Reset mini AI chat in notch
        self.ai_chat_in_notch = False
        self.voice_answer_in_notch = False
        self.ai_is_thinking = False
        self.ai_is_listening = False
        self.hover_ai_close = False
        self.notch_ai_close_rect = QRect()
        if hasattr(self, "ai_chat_widget") and self.ai_chat_widget:
            if hasattr(self.ai_chat_widget, "is_recording") and self.ai_chat_widget.is_recording:
                self.ai_chat_widget.stop_voice_recording()
            self.ai_chat_widget.hide()
        if hasattr(self, "voice_answer_widget") and self.voice_answer_widget:
            if hasattr(self.voice_answer_widget, "is_recording") and self.voice_answer_widget.is_recording:
                self.voice_answer_widget.stop_voice_recording()
            self.voice_answer_widget.hide()
        # Reset media player in notch. A player only suspended for a creation flow
        # keeps its pending reopen — collapsing must not swallow it.
        if not getattr(self, "media_suspended", False):
            self._clear_media_in_notch()
        # Reset reminders in notch
        self.reminders_in_notch = False
        self.is_creating_reminder = False
        self.empty_reminders_showing = False
        self._reminders_list_suspended = False
        if hasattr(self, "empty_reminders_restore_timer"):
            self.empty_reminders_restore_timer.stop()
        if hasattr(self, "reminder_title_edit"):
            self.reminder_title_edit.hide()
            self.reminder_title_edit.clear()
        if hasattr(self, "reminder_widget") and self.reminder_widget:
            self.reminder_widget.hide()
        if hasattr(self, "sub_pill") and self.sub_pill and hasattr(self.sub_pill, "btn_reminders"):
            self.sub_pill.btn_reminders.setActive(False)
        self.active_reminder_alert = None
        self.reminder_dismiss_rect = QRect()
        self.reminder_snooze_rect = QRect()
        self.reminder_done_rect = QRect()
        self.hover_reminder_dismiss = False
        self.hover_reminder_snooze = False
        self.hover_reminder_done = False
        self._clear_update_alert_state()
        # Reset voice dictation HUD
        self.dictation_in_notch = False
        self.dictation_levels = []
        self.dictation_partial = ""
        self.hover_dictation_cancel = False
        self.dictation_cancel_rect = QRect()
        self.task_input_edit.hide()
        self.task_input_edit.clear()
        self.note_input_edit.hide()
        self.note_input_edit.clear()
        self.hover_add_btn = False
        self.hover_card = False
        self.hover_cb = False
        self.hover_play = False
        self.hover_sub_task = False
        self.hover_sub_note = False
        self.hover_sub_reminder = False
        self.sub_reminder_rect = QRect()
        self.timer_hover_play = False
        self.timer_hover_restart = False
        self.setCursor(Qt.CursorShape.ArrowCursor)
        self.animate_to(self.idle_w, self.idle_h)

    def _on_unhover_timeout(self):
        """Called when 5 seconds pass after mouse leaves while in add_expanded state."""
        if getattr(self, "active_reminder_alert", None) is not None:
            return
        if getattr(self, "active_update_alert", None) is not None:
            return
        if self.is_creating_task or getattr(self, "ai_chat_in_notch", False) or getattr(self, "dictation_in_notch", False):
            return
        current_pos = self.mapFromGlobal(QCursor.pos())
        if not self.rect().contains(current_pos):
            self.collapse_to_idle()

    # -------------------------------------------------------------
    # Idle Ground Animations (Time peek, Expressions, Task peek)
    # -------------------------------------------------------------
    def trigger_random_idle_behavior(self):
        """Randomly triggers time peek, rich eye expressions, or task peek during idle."""
        if (self._is_hovered or self.is_typing or self.is_creating_task or 
            self.add_expanded or self.hello_peek_active or self.status_toast_active or self.time_peek_active or self.task_peek_active or 
            self.expression_active or self.height() > 44 or getattr(self, "active_reminder_alert", None) is not None or getattr(self, "active_update_alert", None) is not None):
            self.idle_cycle_timer.setInterval(random.randint(4000, 6000))
            return

        now = time.time()
        mouse_idle_duration = now - self.last_mouse_move_time

        tasks = []
        if self.main_window and hasattr(self.main_window, "tasks"):
            tasks = list(self.main_window.tasks)
        else:
            tasks = config.load_tasks()

        # If mouse is actively moving (< 1.8s idle), eye expressions do NOT interrupt mouse movement!
        # However, time displaying and task displaying CAN overtake mouse movement animation!
        if mouse_idle_duration < 1.8:
            overtake_choices = ["time_peek"]
            if tasks:
                overtake_choices.append("task_peek")
            mode = random.choice(overtake_choices)
            if mode == "time_peek":
                self.start_time_peek()
            elif mode == "task_peek":
                self.start_task_peek(random.choice(tasks))
            self.idle_cycle_timer.setInterval(random.randint(6000, 9000))
            return

        # When mouse has settled (after mouse movement animation), eye expressions are prioritized!
        # Pool gives majority weight (~65%) to eye expressions (semi-closed eyes, looking here and there, etc.)
        behavior_pool = ["expression", "expression", "expression"]
        behavior_pool.append("time_peek")
        if tasks:
            behavior_pool.append("task_peek")

        last_mode = getattr(self, "last_idle_mode", None)
        valid_pool = [c for c in behavior_pool if c != last_mode] if len(behavior_pool) > 1 and last_mode in behavior_pool else behavior_pool
        mode = random.choice(valid_pool)
        self.last_idle_mode = mode

        if mode == "time_peek":
            self.start_time_peek()
        elif mode == "task_peek" and tasks:
            self.start_task_peek(random.choice(tasks))
        else:
            self.trigger_random_expression()

        self.idle_cycle_timer.setInterval(random.randint(4500, 7000))

    def calc_time_peek_width(self) -> int:
        """Calculates compact dynamic width for the idle time and date peek."""
        font_time, font_date = self.make_clock_fonts(11.0, 8.5)
        now = QDateTime.currentDateTime()
        use_24h = config.load_use_24h(True)
        show_sec = config.load_show_seconds(False)
        time_str = self.clock_time_string(now, use_24h, show_sec)
        spec = self.clock_style_spec()
        date_str = self.clock_date_string(now, spec)
        fm_t = QFontMetrics(font_time)
        fm_d = QFontMetrics(font_date)
        max_t_w = max(float(fm_t.horizontalAdvance(time_str)), float(fm_d.horizontalAdvance(date_str)))
        # Text width + end caps + comfortable padding (~40px total margin)
        target_w = int(max_t_w + 44.0)
        return max(self.idle_w, target_w)

    def _get_hello_font_family(self) -> str:
        """Load Google Fonts 'Freehand' strictly for the startup Hello greeting."""
        if self._hello_font_family is None:
            if "Freehand" in QFontDatabase.families():
                self._hello_font_family = "Freehand"
            else:
                from utils.bundle import bundle_root
                font_path = os.path.join(bundle_root(), "styles", "fonts", "Freehand-Regular.ttf")
                if os.path.isfile(font_path):
                    fid = QFontDatabase.addApplicationFont(font_path)
                    fams = QFontDatabase.applicationFontFamilies(fid) if fid >= 0 else []
                    self._hello_font_family = fams[0] if fams else "Freehand"
                else:
                    self._hello_font_family = "Freehand"
        return self._hello_font_family

    def start_startup_hello(self, from_startup: bool = False):
        """Show a slow Freehand 'Hello' greeting inside the idle notch after startup."""
        if not from_startup and (not self.isVisible() or not self.is_notch_in_ground_state() or self.is_typing):
            return
        if self.expression_active:
            self.expression_restore_timer.stop()
            self.reset_expression()
        self.hello_peek_active = True
        self.hello_start_ts = time.monotonic()
        self.hello_opacity = 0.0
        self.hello_reveal = 0.0
        self.hello_y_offset = 5.0
        self.target_eyes_scroll_y = 38.0
        target_w = max(self.idle_w, 174)
        if from_startup:
            self.eyes_scroll_y = 38.0
            self.resize(target_w, 42)
            self.reposition_notch()
        else:
            self.animate_to(target_w, 42, duration=560, easing=QEasingCurve.Type.OutCubic)
        self.hello_peek_restore_timer.start(4400)

    def end_startup_hello(self):
        """Smoothly restore eyes and idle notch geometry after the startup greeting."""
        if not self.hello_peek_active:
            return
        self.hello_peek_active = False
        self.target_eyes_scroll_y = 0.0
        if not self._is_hovered and not self.is_creating_task and self.isVisible():
            self.animate_to(self.idle_w, self.idle_h, duration=480, easing=QEasingCurve.Type.OutCubic)

    def start_time_peek(self):
        """Eyes scroll down, time & date roll in, notch slightly enlarges, stays for ~3.8s, then rolls back."""
        if self._is_hovered or self.is_typing or self.hello_peek_active or self.status_toast_active or self.time_peek_active or self.task_peek_active:
            return
        if self.expression_active:
            self.expression_restore_timer.stop()
            self.reset_expression()
        was_trans = getattr(self, "is_translucent", False) or (getattr(self, "_idle_translucent_opacity", 1.0) < 0.99)
        self._was_translucent_before_peek = was_trans
        if was_trans:
            self.wake_to_opaque(duration=250)
        self.time_peek_active = True
        self.target_eyes_scroll_y = 32.0  # Eyes scroll down and exit bottom
        peek_w = self.calc_time_peek_width()
        self.animate_to(peek_w, 36, duration=280, easing=QEasingCurve.Type.OutQuad)
        self.time_peek_restore_timer.start(3800)

    def end_time_peek(self):
        """Time rolls out, eyes scroll back into default position, and notch smoothly returns to 160x32."""
        if not self.time_peek_active:
            return
        self.time_peek_active = False
        self.target_eyes_scroll_y = 0.0
        if not self._is_hovered and not self.is_creating_task:
            self.animate_to(self.idle_w, self.idle_h, duration=260, easing=QEasingCurve.Type.OutQuad)
            if getattr(self, "_was_translucent_before_peek", False):
                self._was_translucent_before_peek = False
                self.fade_to_translucent(duration=1000)

    def trigger_random_expression(self):
        """
        Triggers organic eye expressions:
        - Semi-closed eyes (sleepy / relaxed glance or straight)
        - Looking here and there (wandering glances in multiple directions)
        - Curious asymmetric eyes (one big, one small eye)
        - Flat line eyes '- -'
        """
        if self._is_hovered or self.is_typing or self.hello_peek_active or self.status_toast_active or self.time_peek_active or self.task_peek_active:
            return

        self.expression_active = True

        def get_random_gaze():
            angle = random.uniform(0, 2 * math.pi)
            dist = random.uniform(2.2, 3.4)
            return math.cos(angle) * dist, math.sin(angle) * dist

        expr_type = random.choice([
            "semi_closed_straight",
            "semi_closed_glance",
            "looking_here_and_there",
            "looking_here_and_there",
            "semi_closed_wander",
            "asym_left_any_dir",
            "asym_right_any_dir",
            "flat_eyes",
            "glance_any_dir"
        ])

        if expr_type == "semi_closed_straight":
            self.target_half_closed = 0.85
            self.override_pupil = True
            self.override_pupil_x = 0.0
            self.override_pupil_y = 0.0
        elif expr_type == "semi_closed_glance":
            self.target_half_closed = 0.85
            self.override_pupil = True
            self.override_pupil_x, self.override_pupil_y = get_random_gaze()
        elif expr_type == "looking_here_and_there":
            # Glances one direction, then after 1.1s smoothly looks the other direction
            first_dir = random.choice([-1.0, 1.0])
            self.override_pupil = True
            self.override_pupil_x = first_dir * 3.2
            self.override_pupil_y = random.uniform(-0.5, 0.5)

            def switch_gaze():
                if self.expression_active and not (self._is_hovered or self.is_typing):
                    self.override_pupil_x = -first_dir * 3.2
                    self.override_pupil_y = random.uniform(-0.5, 0.5)

            QTimer.singleShot(1100, switch_gaze)
        elif expr_type == "semi_closed_wander":
            # Semi-closed eyes that wander from one side to the other
            self.target_half_closed = 0.85
            first_dir = random.choice([-1.0, 1.0])
            self.override_pupil = True
            self.override_pupil_x = first_dir * 2.8
            self.override_pupil_y = 0.4

            def switch_semi_gaze():
                if self.expression_active and not (self._is_hovered or self.is_typing):
                    self.override_pupil_x = -first_dir * 2.8
                    self.override_pupil_y = 0.4

            QTimer.singleShot(1100, switch_semi_gaze)
        elif expr_type == "asym_left_any_dir":
            self.target_left_eye_scale_x = 1.25
            self.target_left_eye_scale_y = 1.25
            self.target_right_eye_scale_x = 0.65
            self.target_right_eye_scale_y = 0.65
            self.override_pupil = True
            self.override_pupil_x, self.override_pupil_y = get_random_gaze()
        elif expr_type == "asym_right_any_dir":
            self.target_left_eye_scale_x = 0.65
            self.target_left_eye_scale_y = 0.65
            self.target_right_eye_scale_x = 1.25
            self.target_right_eye_scale_y = 1.25
            self.override_pupil = True
            self.override_pupil_x, self.override_pupil_y = get_random_gaze()
        elif expr_type == "flat_eyes":
            self.target_flat_eyes = 1.0
        elif expr_type == "glance_any_dir":
            self.override_pupil = True
            self.override_pupil_x, self.override_pupil_y = get_random_gaze()

        self.expression_restore_timer.start(2400)

    def reset_expression(self):
        """Smoothly restores eyes back to default symmetrical shape and mouse tracking."""
        self.expression_active = False
        self.target_left_eye_scale_x = 1.0
        self.target_left_eye_scale_y = 1.0
        self.target_right_eye_scale_x = 1.0
        self.target_right_eye_scale_y = 1.0
        self.target_flat_eyes = 0.0
        self.target_half_closed = 0.0
        self.override_pupil = False
        self.override_pupil_x = 0.0
        self.override_pupil_y = 0.0

    def start_task_peek(self, task_title):
        """Expands notch into a spacious pill (width up to 430px, height 42px), shows random task with original task style, and shifts eyes opposite with half-closed or curious expression."""
        if self._is_hovered or self.is_typing or self.hello_peek_active or self.status_toast_active or self.task_peek_active or self.time_peek_active:
            return
        if self.expression_active:
            self.expression_restore_timer.stop()
            self.reset_expression()

        was_trans = getattr(self, "is_translucent", False) or (getattr(self, "_idle_translucent_opacity", 1.0) < 0.99)
        self._was_translucent_before_peek = was_trans
        if was_trans:
            self.wake_to_opaque(duration=250)

        self.task_peek_active = True
        self.task_collapsing = False
        self.task_peek_title = task_title
        self.task_peek_side = random.choice(["right", "left"])

        font_family = config.load_font_family("DM Sans")
        font_task = QFont()
        font_task.setFamilies([font_family, "Segoe UI", "Arial", "sans-serif"])
        font_task.setPointSize(9)
        font_task.setWeight(QFont.Weight.Medium)
        fm = QFontMetrics(font_task)
        text_w = fm.horizontalAdvance(task_title)
        capped_text_w = min(220, max(60, text_w))

        # Size calculated using the original task components: Checkbox + Text + Focus Button
        cb_size = 16.0
        cb_gap = 9.0
        play_size = 16.0
        play_gap = 10.0
        card_pad_left = 10.0
        card_pad_right = 10.0

        card_w = card_pad_left + cb_size + cb_gap + capped_text_w + play_gap + play_size + card_pad_right
        margin_x = 18.0
        total_eyes_w = 49.0
        gap = 14.0
        target_w = int(margin_x + total_eyes_w + gap + card_w + margin_x)
        target_h = 42

        # Cache fixed card width and pre-computed elided text for maximum 60fps render performance
        self.task_peek_target_w = target_w
        self.task_peek_card_w = card_w
        avail_text_w = card_w - (card_pad_left + cb_size + cb_gap) - (play_gap + play_size + card_pad_right)
        self.task_peek_elided_title = fm.elidedText(task_title, Qt.TextElideMode.ElideRight, int(avail_text_w))

        if self.task_peek_side == "right":
            target_eyes_center = margin_x + (total_eyes_w / 2.0)
            self.target_eyes_offset_x = target_eyes_center - (target_w / 2.0)
            self.override_pupil = True
            self.override_pupil_x = 3.2
            self.override_pupil_y = 0.4
        else:
            target_eyes_center = target_w - margin_x - (total_eyes_w / 2.0)
            self.target_eyes_offset_x = target_eyes_center - (target_w / 2.0)
            self.override_pupil = True
            self.override_pupil_x = -3.2
            self.override_pupil_y = 0.4

        # Expressions for task peek: uses half-closed, curious, or wide (NO flat "- -" here)
        expr_choice = random.choice(["half_closed", "half_closed", "curious", "wide"])
        if expr_choice == "half_closed":
            self.target_half_closed = 1.0
        elif expr_choice == "curious":
            if self.task_peek_side == "right":
                self.target_left_eye_scale_x = 1.22
                self.target_left_eye_scale_y = 1.22
                self.target_right_eye_scale_x = 0.70
                self.target_right_eye_scale_y = 0.70
            else:
                self.target_left_eye_scale_x = 0.70
                self.target_left_eye_scale_y = 0.70
                self.target_right_eye_scale_x = 1.22
                self.target_right_eye_scale_y = 1.22
        elif expr_choice == "wide":
            self.target_left_eye_scale_x = 1.15
            self.target_left_eye_scale_y = 1.15
            self.target_right_eye_scale_x = 1.15
            self.target_right_eye_scale_y = 1.15

        self.animate_to(target_w, target_h, duration=320, easing=QEasingCurve.Type.OutQuad)
        self.task_peek_restore_timer.start(4500)

    def end_task_peek(self):
        """Collapses task peek back to ground stage and centers eyes with smooth easing."""
        if not self.task_peek_active:
            return

        self.task_collapsing = True
        self.target_eyes_offset_x = 0.0

        def on_collapse_done():
            if not self._is_hovered and not self.is_creating_task:
                self.task_peek_active = False
                self.task_collapsing = False
                self.task_peek_opacity = 0.0
                self.eyes_offset_x = 0.0
                self.reset_expression()
                self.update()

        self.animate_to(self.idle_w, self.idle_h, duration=260, easing=QEasingCurve.Type.OutQuad)
        if self.anim:
            self.anim.finished.connect(on_collapse_done)
        QTimer.singleShot(280, on_collapse_done)

        if getattr(self, "_was_translucent_before_peek", False) and not self._is_hovered:
            self._was_translucent_before_peek = False
            self.fade_to_translucent(duration=1000)

    def cancel_idle_animations(self):
        """Immediately and cleanly interrupts any active idle animation."""
        if getattr(self, "is_typing", False) or getattr(self, "typing_blend", 0.0) > 0.0 or getattr(self, "typed_text", ""):
            self.is_typing = False
            self.typing_blend = 0.0
            self.typed_text = ""
            if hasattr(self, "key_states"):
                self.key_states.clear()
            if hasattr(self, "key_down_time"):
                self.key_down_time.clear()

        if getattr(self, "status_toast_active", False):
            self.status_toast_restore_timer.stop()
            self.status_toast_active = False
            self.status_toast_data = None
            self.status_toast_val = 0.0
            self._status_toast_snapshot = None
            self.target_eyes_scroll_y = 0.0
            self.eyes_scroll_y = 0.0

        if getattr(self, "hello_peek_active", False):
            self.hello_peek_restore_timer.stop()
            self.hello_peek_active = False
            self.hello_opacity = 0.0
            self.hello_reveal = 0.0
            self.hello_y_offset = 0.0
            self.target_eyes_scroll_y = 0.0
            self.eyes_scroll_y = 0.0

        if self.time_peek_active:
            self.time_peek_restore_timer.stop()
            self.time_peek_active = False
            self.time_peek_val = 0.0
            self.target_eyes_scroll_y = 0.0
            self.eyes_scroll_y = 0.0

        if self.task_peek_active:
            self.task_peek_restore_timer.stop()
            self.task_peek_active = False
            self.task_collapsing = False
            self.task_peek_opacity = 0.0
            self.target_eyes_offset_x = 0.0
            self.eyes_offset_x = 0.0

        if (self.expression_active or self.target_flat_eyes > 0 or 
            self.target_half_closed > 0 or self.override_pupil or 
            self.target_left_eye_scale_x != 1.0 or self.target_right_eye_scale_x != 1.0):
            self.expression_restore_timer.stop()
            self.reset_expression()

    def pick_random_task(self):
        """Picks a random task from the user's tasks list."""
        tasks = []
        if self.main_window and hasattr(self.main_window, "tasks"):
            tasks = list(self.main_window.tasks)
        else:
            tasks = config.load_tasks()

        if tasks:
            # If multiple tasks, prefer picking a different one on subsequent hovers
            if len(tasks) > 1 and self.current_random_task in tasks:
                remaining = [t for t in tasks if t != self.current_random_task]
                self.current_random_task = random.choice(remaining)
            else:
                self.current_random_task = random.choice(tasks)
        else:
            self.current_random_task = None

        self.hover_w = self.calc_expanded_width()

    def wheelEvent(self, event):
        if getattr(self, "app_search_in_notch", False):
            widget = getattr(self, "app_search_widget", None)
            if widget and hasattr(widget, "scroll"):
                bar = widget.scroll.verticalScrollBar()
                if bar:
                    delta = event.angleDelta().y() or event.pixelDelta().y()
                    if delta:
                        bar.setValue(bar.value() - delta)
            event.accept()
            return

        if getattr(self, "ai_chat_in_notch", False):
            if hasattr(self, "ai_chat_widget") and self.ai_chat_widget and hasattr(self.ai_chat_widget, "scroll"):
                bar = self.ai_chat_widget.scroll.verticalScrollBar()
                if bar:
                    delta = event.angleDelta().y()
                    bar.setValue(bar.value() - delta)
            event.accept()
            return

        if getattr(self, "reminders_in_notch", False):
            if hasattr(self, "reminder_widget") and self.reminder_widget:
                if getattr(self.reminder_widget, "_mode", "") == "list" and hasattr(self.reminder_widget, "reminder_list"):
                    bar = self.reminder_widget.reminder_list.scroll.verticalScrollBar()
                    if bar:
                        delta = event.angleDelta().y()
                        bar.setValue(bar.value() - delta)
            event.accept()
            return

        if getattr(self, "media_in_notch", False):
            event.accept()
            return

        if self.tasks_in_notch:
            pixels = event.pixelDelta().y()
            if pixels:
                self._scroll_tasks_notch(-float(pixels))
            else:
                angle = event.angleDelta().y()
                if angle:
                    # One row per wheel notch keeps the feel predictable on a mouse
                    pitch = self._tasks_pitch()
                    self._scroll_tasks_notch(pitch if angle < 0 else -pitch)
            event.accept()
            return

        if self.notes_in_notch:
            delta = event.angleDelta().y()
            if delta < 0:
                self.next_notes_page()
            elif delta > 0:
                self.prev_notes_page()
            event.accept()
            return

        # When in hover state, handle wheel scroll:
        # Case A: On Page 0, cursor over task card -> rotate tasks
        # Case B: Anywhere else on notch (or page 1/2) -> cycle notch pages (0 <-> 1 <-> 2)
        if (self._is_hovered or self.height() > 38) and not self._stage_owns_notch_off_page():
            self._is_hovered = True
            if hasattr(self, "unhover_collapse_timer") and self.unhover_collapse_timer.isActive():
                self.unhover_collapse_timer.stop()
            if hasattr(self, "sub_pill_leave_timer") and self.sub_pill_leave_timer.isActive():
                self.sub_pill_leave_timer.stop()

            pos = event.position().toPoint()
            if getattr(self, "notch_page", 0) == 0 and hasattr(self, "task_card_rect") and self.task_card_rect.isValid() and self.task_card_rect.contains(pos):
                tasks = []
                if self.main_window and hasattr(self.main_window, "tasks"):
                    tasks = list(self.main_window.tasks)
                else:
                    tasks = config.load_tasks()

                if len(tasks) > 1:
                    delta = event.angleDelta().y() or event.pixelDelta().y()
                    if delta == 0:
                        delta = event.angleDelta().x()
                    if delta != 0:
                        curr_idx = 0
                        if self.current_random_task in tasks:
                            curr_idx = tasks.index(self.current_random_task)
                        step = 1 if delta < 0 else -1
                        next_idx = (curr_idx + step) % len(tasks)
                        self.current_random_task = tasks[next_idx]
                        self.task_completed_anim = False
                        target_w, target_h = self._get_notch_page_dimensions(0)
                        self.hover_w = target_w
                        self.hover_h = target_h
                        self.animate_to(self.hover_w, self.hover_h, duration=160, easing=QEasingCurve.Type.OutQuad)
                        self.update()
                        event.accept()
                        return

            # Anywhere else on notch: cycle notch pages (no looping; boundary reached -> do nothing)
            delta = event.angleDelta().y() or event.pixelDelta().y()
            if delta == 0:
                delta = event.angleDelta().x()
            if delta != 0:
                step = 1 if delta < 0 else -1
                curr_page = getattr(self, "notch_page", 0)
                new_page = curr_page + step

                if new_page > 2 or new_page < 0:
                    # Boundary reached: do nothing (don't loop and don't collapse)
                    event.accept()
                    return
                else:
                    self.set_notch_page(new_page)
                    event.accept()
                    return

        super().wheelEvent(event)

    def enterEvent(self, event):
        if getattr(self, "gaming_mode_active", False):
            return
        if getattr(self, "_voice_auto_return_active", False):
            # User hovered over the voice-triggered notch: keep it open until they unhover!
            was_time_peek = self.time_peek_active
            self._cancel_voice_auto_return()
            if was_time_peek:
                self.time_peek_active = False
                self.time_peek_val = 0.0
                self.target_eyes_scroll_y = 0.0
                self.eyes_scroll_y = 0.0
        self._is_hovered = True
        self.last_notch_interaction_time = time.time()
        self._was_translucent_before_peek = False
        self.wake_to_opaque(duration=200)
        self.unhover_collapse_timer.stop()
        if hasattr(self, "empty_notes_restore_timer") and not getattr(self, "empty_notes_showing", False):
            self.empty_notes_restore_timer.stop()
        if not getattr(self, "empty_notes_showing", False):
            self.empty_notes_showing = False
        if hasattr(self, "sub_pill_leave_timer"):
            self.sub_pill_leave_timer.stop()
        self.cancel_idle_animations()

        if getattr(self, "ai_chat_in_notch", False) or getattr(self, "reminders_in_notch", False):
            if event:
                super().enterEvent(event)
            return

        if getattr(self, "calendar_in_notch", False):
            if hasattr(self, "calendar_collapse_timer"):
                self.calendar_collapse_timer.stop()
            if event:
                super().enterEvent(event)
            return

        if getattr(self, "bucket_in_notch", False):
            self.bucket_collapse_timer.stop()
            if event:
                super().enterEvent(event)
            return

        if getattr(self, "brightness_in_notch", False):
            self.brightness_collapse_timer.stop()
            if event:
                super().enterEvent(event)
            return

        if getattr(self, "agent_alert_in_notch", False):
            self.agent_alert_restore_timer.stop()
            if event:
                super().enterEvent(event)
            return

        if getattr(self, "media_in_notch", False):
            self.notch_page = 0
            self.page_dot_rects = []
            if hasattr(self, "weather_widget") and self.weather_widget:
                self.weather_widget.hide()
            if hasattr(self, "hardware_widget") and self.hardware_widget:
                self.hardware_widget.hide()
            if self.timer_in_notch:
                # Paused timer row stays open while the cursor is on the notch
                if not self.timer_is_running and hasattr(self, "timer_stopped_collapse_timer"):
                    self.timer_stopped_collapse_timer.stop()
                if not self.add_expanded and not self.is_creating_task and not self.is_creating_note and not self.notes_in_notch:
                    self.update_notch_timer_geometry()
            if hasattr(self, "sub_pill") and self.sub_pill:
                self.sub_pill.set_vertical_mode(False)
                if not self.sub_pill.isVisible() and not self.sub_pill_hover_timer.isActive():
                    self.sub_pill_hover_timer.start(500)
            if event:
                super().enterEvent(event)
            return

        if getattr(self, "dictation_in_notch", False):
            if event:
                super().enterEvent(event)
            return

        if self.timer_in_notch:
            if not self.timer_is_running:
                if hasattr(self, "timer_stopped_collapse_timer"):
                    self.timer_stopped_collapse_timer.stop()
            if not self.add_expanded and not self.is_creating_task and not self.is_creating_note and not self.notes_in_notch:
                self.update_notch_timer_geometry()
        elif not self._stage_owns_notch_off_page():
            self.pick_random_task()
            self.task_completed_anim = False
            target_w, target_h = self._get_notch_page_dimensions(self.notch_page)
            self.hover_w = target_w
            self.hover_h = target_h
            self.animate_to(self.hover_w, self.hover_h)
            self._update_notch_page_view()

        # Start timer to show sub-pill after 0.5s of hovering
        if hasattr(self, "sub_pill") and not self.sub_pill.isVisible() and not self.sub_pill_hover_timer.isActive() and not getattr(self, "ai_chat_in_notch", False) and not getattr(self, "reminders_in_notch", False) and not getattr(self, "app_search_in_notch", False):
            self.sub_pill_hover_timer.start(500)

        if event:
            super().enterEvent(event)

    def leaveEvent(self, event):
        self.last_notch_interaction_time = time.time()
        self.hover_time_box = False
        if getattr(self, "active_update_alert", None) is not None:
            self.hover_update_now = False
            self.hover_update_later = False
            self.setCursor(Qt.CursorShape.ArrowCursor)
            self.update()
            if event:
                super().leaveEvent(event)
            return

        if getattr(self, "calendar_in_notch", False):
            if hasattr(self, "calendar_collapse_timer"):
                self.calendar_collapse_timer.start(CALENDAR_UNHOVER_TIMEOUT_MS)
            if event:
                super().leaveEvent(event)
            return

        if getattr(self, "bucket_in_notch", False):
            if not getattr(self, "_drag_over", False):
                self.bucket_collapse_timer.start(BUCKET_UNHOVER_TIMEOUT_MS)
            if event:
                super().leaveEvent(event)
            return

        if getattr(self, "ticky_drop_in_notch", False):
            # Keep QR / Ticky Drop open while user scans from phone until explicitly closed
            if event:
                super().leaveEvent(event)
            return

        if getattr(self, "brightness_in_notch", False):
            self.brightness_collapse_timer.start(BUCKET_UNHOVER_TIMEOUT_MS)
            if event:
                super().leaveEvent(event)
            return

        if getattr(self, "agent_alert_in_notch", False):
            if self._active_agent_alert and self._active_agent_alert.get("kind") == "completed":
                self.agent_alert_restore_timer.start(4500)
            if event:
                super().leaveEvent(event)
            return

        if getattr(self, "active_reminder_alert", None) is not None:
            self.hover_reminder_dismiss = False
            self.hover_reminder_snooze = False
            self.hover_reminder_done = False
            self.setCursor(Qt.CursorShape.ArrowCursor)
            self.update()
            if event:
                super().leaveEvent(event)
            return

        if hasattr(self, "sub_pill_hover_timer"):
            self.sub_pill_hover_timer.stop()

        if getattr(self, "app_search_in_notch", False):
            # Keep app search open while user is interacting or typing
            if event:
                super().leaveEvent(event)
            return

        if self.ai_chat_in_notch:
            # Keep mini AI chat open while user is interacting or viewing responses
            if event:
                super().leaveEvent(event)
            return

        if getattr(self, "media_in_notch", False):
            # If sub-pill is open, give a 350ms grace period so user can cross into the sub-pill
            if hasattr(self, "sub_pill") and self.sub_pill.isVisible():
                self.sub_pill_leave_timer.start(350)
            self._is_hovered = False
            self.notch_page = 0
            self.page_dot_rects = []
            self.hover_media_play = False
            self.hover_media_prev = False
            self.hover_media_next = False
            self.hover_media_lyrics = False
            self.hover_media_art = False
            self.hover_media_script = False
            self.setCursor(Qt.CursorShape.ArrowCursor)
            self.update()
            if event:
                super().leaveEvent(event)
            return

        if getattr(self, "dictation_in_notch", False):
            # Keep listening HUD open for the full dictation session
            if getattr(self, "hover_dictation_cancel", False):
                self.hover_dictation_cancel = False
                self.setCursor(Qt.CursorShape.ArrowCursor)
                self.update()
            if event:
                super().leaveEvent(event)
            return

        if self.is_creating_task or self.is_creating_note:
            # Don't collapse if user is actively in the middle of creating a task or note
            if event:
                super().leaveEvent(event)
            return

        if self.tasks_in_notch:
            if hasattr(self, "sub_pill") and self.sub_pill and self.sub_pill.isVisible():
                self.sub_pill_leave_timer.start(450)
                if event:
                    super().leaveEvent(event)
                return
            self.tasks_in_notch = False
            self.notch_task_rects = []
            self.notch_task_cb_rects = []
            self.hovered_task_idx = None
            self.hovered_task_cb_idx = None
            self.collapse_to_idle()
            if event:
                super().leaveEvent(event)
            return

        if self.notes_in_notch:
            if getattr(self, "empty_notes_showing", False):
                # Don't immediately collapse; wait for empty_notes_restore_timer to complete 2.2s
                self._is_hovered = False
                if event:
                    super().leaveEvent(event)
                return
            if hasattr(self, "sub_pill") and self.sub_pill and self.sub_pill.isVisible():
                self.sub_pill_leave_timer.start(450)
                if event:
                    super().leaveEvent(event)
                return
            if hasattr(self, "sub_pill") and self.sub_pill:
                self.sub_pill.set_vertical_mode(False)
            self.collapse_to_idle()
            if event:
                super().leaveEvent(event)
            return

        if getattr(self, "reminders_in_notch", False):
            if hasattr(self, "sub_pill") and self.sub_pill and self.sub_pill.isVisible():
                self.sub_pill_leave_timer.start(450)
                if event:
                    super().leaveEvent(event)
                return
            if hasattr(self, "sub_pill") and self.sub_pill:
                self.sub_pill.set_vertical_mode(False)
            self.collapse_to_idle()
            if event:
                super().leaveEvent(event)
            return

        # If sub-pill is open, give a 450ms grace period so user can cross into the sub-pill
        if hasattr(self, "sub_pill") and self.sub_pill.isVisible():
            self.sub_pill_leave_timer.start(450)
            if self.timer_is_running:
                self._is_hovered = False
                self.hover_play = False
                self.hover_cb = False
                self.hover_card = False
                self.hover_add_btn = False
                self.hover_bucket_btn = False
                self.hover_game_btn = False
                self.hover_brightness_btn = False
                self.hover_capture_btn = False
                self.hover_drop_btn = False
                self.timer_hover_play = False
                self.timer_hover_restart = False
                self.setCursor(Qt.CursorShape.ArrowCursor)
                self.update()
            if event:
                super().leaveEvent(event)
            return

        if self.timer_is_running:
            # While timer is running / active, keep timer in notch (do NOT collapse to idle)
            self._is_hovered = False
            self.hover_play = False
            self.hover_cb = False
            self.hover_card = False
            self.hover_add_btn = False
            self.hover_bucket_btn = False
            self.timer_hover_play = False
            self.timer_hover_restart = False
            self.setCursor(Qt.CursorShape.ArrowCursor)
            self.update()
            if event:
                super().leaveEvent(event)
            return

        if self.timer_in_notch and not self.timer_is_running:
            self._is_hovered = False
            self.hover_play = False
            self.hover_cb = False
            self.hover_card = False
            self.hover_add_btn = False
            self.hover_bucket_btn = False
            self.timer_hover_play = False
            self.timer_hover_restart = False
            self.setCursor(Qt.CursorShape.ArrowCursor)
            self.update()
            if hasattr(self, "timer_stopped_collapse_timer") and self.timer_stopped_collapse_timer.isActive():
                if event:
                    super().leaveEvent(event)
                return
            else:
                self.collapse_to_idle()
                if event:
                    super().leaveEvent(event)
                return

        if self.add_expanded:
            # When add button / capsule is open, give a 5-second grace period before collapsing to ground stage
            self.unhover_collapse_timer.start(5000)
            self._is_hovered = False
            self.setCursor(Qt.CursorShape.ArrowCursor)
            if event:
                super().leaveEvent(event)
            return

        self.collapse_to_idle()
        if event:
            super().leaveEvent(event)

    def mouseMoveEvent(self, event):
        pos = event.position().toPoint()

        # Handle dictation cancel button hover regardless of height
        if getattr(self, "dictation_in_notch", False):
            new_cancel = hasattr(self, "dictation_cancel_rect") and self.dictation_cancel_rect.contains(pos)
            self.setCursor(Qt.CursorShape.PointingHandCursor if new_cancel else Qt.CursorShape.ArrowCursor)
            if new_cancel != getattr(self, "hover_dictation_cancel", False):
                self.hover_dictation_cancel = new_cancel
                self.update()
            return

        # Handle reminder alert buttons hover (Dismiss, Snooze, Done)
        if getattr(self, "active_reminder_alert", None) is not None:
            new_dismiss = hasattr(self, "reminder_dismiss_rect") and self.reminder_dismiss_rect.contains(pos)
            new_snooze = hasattr(self, "reminder_snooze_rect") and self.reminder_snooze_rect.contains(pos)
            new_done = hasattr(self, "reminder_done_rect") and self.reminder_done_rect.contains(pos)
            is_hand = new_dismiss or new_snooze or new_done
            self.setCursor(Qt.CursorShape.PointingHandCursor if is_hand else Qt.CursorShape.ArrowCursor)
            if (new_dismiss != getattr(self, "hover_reminder_dismiss", False) or
                new_snooze != getattr(self, "hover_reminder_snooze", False) or
                new_done != getattr(self, "hover_reminder_done", False)):
                self.hover_reminder_dismiss = new_dismiss
                self.hover_reminder_snooze = new_snooze
                self.hover_reminder_done = new_done
                self.update()
            return

        # Handle update alert buttons hover (Update now, Remind later)
        if getattr(self, "active_update_alert", None) is not None:
            new_now = hasattr(self, "update_now_rect") and self.update_now_rect.contains(pos)
            new_later = hasattr(self, "update_later_rect") and self.update_later_rect.contains(pos)
            is_hand = new_now or new_later
            self.setCursor(Qt.CursorShape.PointingHandCursor if is_hand else Qt.CursorShape.ArrowCursor)
            if (new_now != getattr(self, "hover_update_now", False) or
                new_later != getattr(self, "hover_update_later", False)):
                self.hover_update_now = new_now
                self.hover_update_later = new_later
                self.update()
            return

        # Check if hovering over bottom page indicator dots in State 2
        if not getattr(self, "media_in_notch", False) and hasattr(self, "page_dot_rects") and self.page_dot_rects:
            for dot_rect, _ in self.page_dot_rects:
                if dot_rect.contains(pos):
                    self.setCursor(Qt.CursorShape.PointingHandCursor)
                    return

        if not getattr(self, "media_in_notch", False) and getattr(self, "notch_page", 0) != 0 and (self._is_hovered or self.height() > 38):
            self.setCursor(Qt.CursorShape.ArrowCursor)
            return

        if (self._is_hovered or self.add_expanded or self.timer_in_notch or self.notes_in_notch or self.tasks_in_notch or self.is_creating_note or self.is_creating_task or getattr(self, "ai_chat_in_notch", False) or getattr(self, "media_in_notch", False) or getattr(self, "reminders_in_notch", False) or getattr(self, "app_search_in_notch", False)) and self.height() > 38:
            if self.unhover_collapse_timer.isActive():
                self.unhover_collapse_timer.stop()
                self._is_hovered = True
            if hasattr(self, "sub_pill_leave_timer") and self.sub_pill_leave_timer.isActive():
                self.sub_pill_leave_timer.stop()
                self._is_hovered = True

            if getattr(self, "media_in_notch", False):
                media_hand, changed = self._media_button_hover_flags(pos)
                if media_hand:
                    self.setCursor(Qt.CursorShape.PointingHandCursor)
                elif not self.timer_in_notch:
                    self.setCursor(Qt.CursorShape.ArrowCursor)
                if changed:
                    self.update()
                if not self.timer_in_notch:
                    if hasattr(self, "sub_pill") and self.sub_pill and not self.sub_pill.isVisible() and not self.sub_pill_hover_timer.isActive():
                        self.sub_pill.set_vertical_mode(False)
                        self.sub_pill_hover_timer.start(500)
                    return

            if getattr(self, "ai_chat_in_notch", False):
                new_ai_close = hasattr(self, "notch_ai_close_rect") and self.notch_ai_close_rect.contains(pos)
                self.setCursor(Qt.CursorShape.PointingHandCursor if new_ai_close else Qt.CursorShape.ArrowCursor)
                if new_ai_close != self.hover_ai_close:
                    self.hover_ai_close = new_ai_close
                    self.update()
                return

            if self.tasks_in_notch and not (self.is_creating_task or self.is_creating_note):
                new_task_cb_idx = None
                new_task_play_idx = None
                new_task_idx = None
                for rect, idx, text in self.notch_task_cb_rects:
                    if rect.contains(pos):
                        new_task_cb_idx = idx
                        break
                for rect, idx, text in self.notch_task_play_rects:
                    if rect.contains(pos):
                        new_task_play_idx = idx
                        break
                # Row hover only if not on cb or play button
                if new_task_cb_idx is None and new_task_play_idx is None:
                    for rect, idx, text in self.notch_task_rects:
                        if rect.contains(pos):
                            new_task_idx = idx
                            break
                capsule_hand = self._add_capsule_hover(pos)
                is_hand = (new_task_cb_idx is not None or new_task_play_idx is not None
                           or new_task_idx is not None or capsule_hand)
                self.setCursor(Qt.CursorShape.PointingHandCursor if is_hand else Qt.CursorShape.ArrowCursor)
                if (new_task_cb_idx != self.hovered_task_cb_idx or
                        new_task_play_idx != self.hovered_task_play_idx or
                        new_task_idx != self.hovered_task_idx):
                    self.hovered_task_cb_idx = new_task_cb_idx
                    self.hovered_task_play_idx = new_task_play_idx
                    self.hovered_task_idx = new_task_idx
                    self.update()
            elif self.is_creating_note:
                new_tick = self.note_tick_rect.contains(pos)
                new_cross = self.note_cross_rect.contains(pos)
                new_delete = self.note_delete_rect.contains(pos) if getattr(self, "editing_note_index", None) is not None else False
                new_add = self.add_toggle_rect.contains(pos) if self.add_expanded else False
                is_hand = (new_tick or new_cross or new_delete or new_add)
                self.setCursor(Qt.CursorShape.PointingHandCursor if is_hand else Qt.CursorShape.ArrowCursor)
                if (new_tick != self.hover_note_tick or new_cross != self.hover_note_cross or 
                    new_delete != self.hover_note_delete or new_add != self.hover_add_btn):
                    self.hover_note_tick = new_tick
                    self.hover_note_cross = new_cross
                    self.hover_note_delete = new_delete
                    self.hover_add_btn = new_add
                    self.update()
            elif self.notes_in_notch:
                new_copy_idx = None
                new_card_idx = None
                for rect, idx, text in self.notch_note_copy_rects:
                    if rect.contains(pos):
                        new_copy_idx = idx
                        break
                for rect, idx, text in self.notch_note_rects:
                    if rect.contains(pos):
                        new_card_idx = idx
                        break
                new_add = self.add_toggle_rect.contains(pos) if self.add_expanded else self.add_btn_rect.contains(pos)
                is_hand = (new_copy_idx is not None or new_card_idx is not None or new_add)
                self.setCursor(Qt.CursorShape.PointingHandCursor if is_hand else Qt.CursorShape.ArrowCursor)
                if new_copy_idx != self.hovered_note_copy_idx or new_card_idx != self.hovered_note_card_idx or new_add != self.hover_add_btn:
                    self.hovered_note_copy_idx = new_copy_idx
                    self.hovered_note_card_idx = new_card_idx
                    self.hover_add_btn = new_add
                    self.update()
            elif self.timer_in_notch:
                new_timer_play = self.timer_play_rect.contains(pos)
                new_timer_restart = self.timer_restart_rect.contains(pos)
                new_cb = self.task_cb_rect.contains(pos) if self.timer_task_title else False
                new_add = self.add_toggle_rect.contains(pos) if self.add_expanded else self.add_btn_rect.contains(pos)
                new_sub_task = self.sub_task_rect.contains(pos) if self.add_expanded else False
                new_sub_note = self.sub_note_rect.contains(pos) if self.add_expanded else False
                new_sub_reminder = self.sub_reminder_rect.contains(pos) if self.add_expanded else False

                is_hand = (new_timer_play or new_timer_restart or new_cb or new_add or new_sub_task or new_sub_note or new_sub_reminder
                           or self.hover_media_prev or self.hover_media_play or self.hover_media_next)
                self.setCursor(Qt.CursorShape.PointingHandCursor if is_hand else Qt.CursorShape.ArrowCursor)

                if (new_timer_play != self.timer_hover_play or
                    new_timer_restart != self.timer_hover_restart or
                    new_cb != self.hover_cb or
                    new_add != self.hover_add_btn or
                    new_sub_task != self.hover_sub_task or
                    new_sub_note != self.hover_sub_note or
                    new_sub_reminder != self.hover_sub_reminder):
                    self.timer_hover_play = new_timer_play
                    self.timer_hover_restart = new_timer_restart
                    self.hover_cb = new_cb
                    self.hover_add_btn = new_add
                    self.hover_sub_task = new_sub_task
                    self.hover_sub_note = new_sub_note
                    self.hover_sub_reminder = new_sub_reminder
                    self.update()
            elif self.add_expanded:
                new_sub_task = self.sub_task_rect.contains(pos)
                new_sub_note = self.sub_note_rect.contains(pos)
                new_sub_reminder = self.sub_reminder_rect.contains(pos)
                new_add_btn = self.add_toggle_rect.contains(pos)

                if new_sub_task or new_sub_note or new_sub_reminder or new_add_btn:
                    self.setCursor(Qt.CursorShape.PointingHandCursor)
                else:
                    self.setCursor(Qt.CursorShape.ArrowCursor)

                if (new_sub_task != self.hover_sub_task or
                    new_sub_note != self.hover_sub_note or
                    new_sub_reminder != self.hover_sub_reminder or
                    new_add_btn != self.hover_add_btn):
                    self.hover_sub_task = new_sub_task
                    self.hover_sub_note = new_sub_note
                    self.hover_sub_reminder = new_sub_reminder
                    self.hover_add_btn = new_add_btn
                    self.update()
            else:
                new_hover_btn = self.add_btn_rect.contains(pos)
                new_hover_bucket = self.bucket_btn_rect.contains(pos)
                new_hover_game = self.game_btn_rect.contains(pos)
                new_hover_brightness = self.brightness_btn_rect.contains(pos)
                new_hover_capture = self.capture_btn_rect.contains(pos)
                new_hover_drop = self.drop_btn_rect.contains(pos)
                new_hover_card = self.task_card_rect.contains(pos)
                new_hover_cb = self.task_cb_rect.contains(pos)
                new_hover_play = self.task_play_rect.contains(pos)
                new_hover_time = hasattr(self, "time_box_rect") and self.time_box_rect.isValid() and self.time_box_rect.contains(pos)

                if new_hover_btn or new_hover_bucket or new_hover_game or new_hover_brightness or new_hover_capture or new_hover_drop or new_hover_card or new_hover_cb or new_hover_play or new_hover_time:
                    self.setCursor(Qt.CursorShape.PointingHandCursor)
                else:
                    self.setCursor(Qt.CursorShape.ArrowCursor)

                if (new_hover_btn != self.hover_add_btn or
                    new_hover_bucket != self.hover_bucket_btn or
                    new_hover_game != self.hover_game_btn or
                    new_hover_brightness != self.hover_brightness_btn or
                    new_hover_capture != self.hover_capture_btn or
                    new_hover_drop != self.hover_drop_btn or
                    new_hover_card != self.hover_card or
                    new_hover_cb != self.hover_cb or
                    new_hover_play != self.hover_play or
                    new_hover_time != getattr(self, "hover_time_box", False)):
                    self.hover_add_btn = new_hover_btn
                    self.hover_bucket_btn = new_hover_bucket
                    self.hover_game_btn = new_hover_game
                    self.hover_brightness_btn = new_hover_brightness
                    self.hover_capture_btn = new_hover_capture
                    self.hover_drop_btn = new_hover_drop
                    self.hover_card = new_hover_card
                    self.hover_cb = new_hover_cb
                    self.hover_play = new_hover_play
                    self.hover_time_box = new_hover_time
                    self.update()
        else:
            self.setCursor(Qt.CursorShape.ArrowCursor)
        super().mouseMoveEvent(event)

    def _on_sub_pill_hover_trigger(self):
        """Called after 0.5s of hovering on the notch to display the sub-pill."""
        if getattr(self, "ai_chat_in_notch", False) or getattr(self, "dictation_in_notch", False):
            return
        if self._is_hovered and not self.is_typing:
            if hasattr(self, "sub_pill"):
                if getattr(self, "media_in_notch", False):
                    self.sub_pill.set_vertical_mode(False)
                self.sub_pill.show_animated()

    def _on_sub_pill_leave_timeout(self):
        """Called when mouse leaves both notch and sub-pill after 350ms grace period."""
        if getattr(self, "ai_chat_in_notch", False) or getattr(self, "dictation_in_notch", False):
            return
        cursor_pos = QCursor.pos()
        notch_contains = self.geometry().contains(cursor_pos)
        sub_pill_contains = self.sub_pill.geometry().contains(cursor_pos) if (hasattr(self, "sub_pill") and self.sub_pill.isVisible()) else False

        if notch_contains or sub_pill_contains:
            return

        if self.is_creating_task or self.is_creating_note or getattr(self, "empty_notes_showing", False):
            return

        if hasattr(self, "sub_pill") and self.sub_pill:
            self.sub_pill.set_vertical_mode(False)
            if getattr(self, "media_in_notch", False) or self.timer_is_running:
                if self.sub_pill.isVisible():
                    self.sub_pill.hide_animated()

        if getattr(self, "media_in_notch", False):
            # Keep media player in notch active (do not collapse to idle)
            return

        # If timer was just spawned or stopped and waiting for user to click play or collapse,
        # let timer_stopped_collapse_timer govern the timeout so it doesn't vanish in 350ms
        if self.timer_in_notch and not self.timer_is_running:
            if hasattr(self, "timer_stopped_collapse_timer") and self.timer_stopped_collapse_timer.isActive():
                return

        if self.timer_is_running:
            # While timer is running / focus mode, keep timer in notch (do NOT collapse to idle)
            return

        self.collapse_to_idle()

    def hideEvent(self, event):
        if hasattr(self, "sub_pill") and self.sub_pill:
            self.sub_pill.hide()
        super().hideEvent(event)

    def closeEvent(self, event):
        if hasattr(self, "anim") and self.anim:
            self.anim.stop()
        if hasattr(self, "game_mode_monitor") and self.game_mode_monitor:
            self.game_mode_monitor.stop()
            self.game_mode_monitor.wait(500)
        if hasattr(self, "_gaming_hud_worker") and self._gaming_hud_worker:
            self._gaming_hud_worker.stop()
            self._gaming_hud_worker.wait(500)
        if hasattr(self, "ticky_drop_service") and self.ticky_drop_service:
            self.ticky_drop_service.stop_server()
        if hasattr(self, "device_monitor") and self.device_monitor:
            self.device_monitor.stop()
            self.device_monitor.wait(500)
        if hasattr(self, "volume_hook_service") and self.volume_hook_service:
            self.volume_hook_service.stop()
        if hasattr(self, "brightness_widget") and self.brightness_widget:
            self.brightness_widget.shutdown()
        if hasattr(self, "agent_bridge_service") and self.agent_bridge_service:
            self.agent_bridge_service.stop()
        if hasattr(self, "voice_command_service") and self.voice_command_service:
            self.voice_command_service.shutdown()
        if hasattr(self, "lyrics_service") and self.lyrics_service:
            self.lyrics_service.shutdown()
        if hasattr(self, "dictation_service") and hasattr(self.dictation_service, "worker"):
            self.dictation_service.worker.stop()
            self.dictation_service.worker.wait(500)
        if hasattr(self, "hardware_widget") and self.hardware_widget:
            self.hardware_widget.hide()
        if hasattr(self, "sub_pill") and self.sub_pill:
            self.sub_pill.close()
        super().closeEvent(event)

    def on_play_task_clicked(self):
        """Start task focus with timer spawning inside the task card."""
        if not self.current_random_task:
            return
        if hasattr(self, "timer_stopped_collapse_timer"):
            self.timer_stopped_collapse_timer.stop()
        self.timer_in_notch = True
        self.timer_task_title = self.current_random_task
        self.timer_is_running = True
        self.is_active_focus = True
        self.timer_ms = 0
        self.timer_time_peek_active = False
        self.notch_stopwatch_timer.start(1000)
        self.timer_peek_scheduler.start(random.randint(12000, 20000))
        if self.main_window and hasattr(self.main_window, "toolbar") and self.main_window.toolbar:
            self.main_window.toolbar.start_stopwatch_for_task()
        self.update_notch_timer_geometry()
        self.update()

    def _start_task_from_notch_list(self, task_text):
        """Start a focus timer for a task clicked in the expanded tasks list view."""
        if not task_text:
            return
        self.current_random_task = task_text
        self.tasks_in_notch = False
        self.notch_task_rects = []
        self.notch_task_cb_rects = []
        self.notch_task_play_rects = []
        self.hovered_task_idx = None
        self.hovered_task_cb_idx = None
        self.hovered_task_play_idx = None
        # Start focus timer exactly like on_play_task_clicked but for this specific task
        if hasattr(self, "timer_stopped_collapse_timer"):
            self.timer_stopped_collapse_timer.stop()
        self.timer_in_notch = True
        self.timer_task_title = task_text
        self.timer_is_running = True
        self.is_active_focus = True
        self.timer_ms = 0
        self.timer_time_peek_active = False
        self.notch_stopwatch_timer.start(1000)
        self.timer_peek_scheduler.start(random.randint(12000, 20000))
        if self.main_window and hasattr(self.main_window, "toolbar") and self.main_window.toolbar:
            self.main_window.toolbar.start_stopwatch_for_task()
        self.update_notch_timer_geometry()
        self.update()

    def _complete_task_from_notch_list(self, idx, task_text):
        """Complete a specific task clicked in the expanded tasks list view."""
        if not task_text or self.completing_task_text == task_text:
            return

        def do_complete():
            self.completing_task_text = None
            self.complete_row_anim.stop()
            self._complete_row_progress = 0.0

            if self.main_window and hasattr(self.main_window, "complete_task"):
                self.main_window.complete_task(task_text)
            else:
                tasks = config.load_tasks()
                if task_text in tasks:
                    tasks.remove(task_text)
                    config.save_tasks(tasks)

            # If this was the currently shown task in the header, pick another
            if self.current_random_task == task_text:
                self.pick_random_task()

            # Refresh the tasks list view
            all_tasks = self._get_tasks_list()
            if not all_tasks:
                self.tasks_in_notch = False
                self.notch_task_rects = []
                self.notch_task_cb_rects = []
                self.hovered_task_idx = None
                self.hovered_task_cb_idx = None
                self.task_completed_anim = False
                self.set_notch_page(0)
            else:
                self.show_tasks_in_notch()
            self.update()

        self.completing_task_text = task_text
        self.complete_row_anim.stop()
        self._complete_row_progress = 0.0
        self.complete_row_anim.start()
        QTimer.singleShot(340, do_complete)

    def on_task_checkbox_clicked(self):
        """Mark task as completed, immediately stop timer if in focus mode, and return to ground state or pick next task."""
        task_to_complete = self.timer_task_title or self.current_random_task
        if not task_to_complete or self.task_completed_anim:
            return

        was_in_focus = bool(self.is_active_focus or self.timer_is_running or (self.timer_in_notch and self.timer_task_title))

        # 1. Immediately stop all timers if in focus mode without any delay
        if was_in_focus:
            self.timer_is_running = False
            self.is_active_focus = False
            self.notch_stopwatch_timer.stop()
            self.timer_peek_scheduler.stop()
            self.timer_peek_restore_timer.stop()
            self.timer_time_peek_active = False
            self.timer_ms = 0
            if hasattr(self, "timer_stopped_collapse_timer"):
                self.timer_stopped_collapse_timer.stop()
            if self.main_window and hasattr(self.main_window, "toolbar") and self.main_window.toolbar:
                if hasattr(self.main_window.toolbar, "stop_stopwatch"):
                    self.main_window.toolbar.stop_stopwatch()
            if hasattr(self, "sub_pill") and self.sub_pill and self.sub_pill.isVisible():
                self.sub_pill.hide_animated()

        self.task_completed_anim = True
        self.update()

        def finalize_completion():
            if self.main_window and hasattr(self.main_window, "complete_task"):
                self.main_window.complete_task(task_to_complete)
            else:
                tasks = config.load_tasks()
                if task_to_complete in tasks:
                    tasks.remove(task_to_complete)
                    config.save_tasks(tasks)

            self.task_completed_anim = False
            self.is_active_focus = False
            self.timer_in_notch = False
            self.timer_is_running = False
            self.timer_task_title = None

            self.pick_random_task()

            if was_in_focus:
                if getattr(self, "media_in_notch", False):
                    self.update_media_geometry()
                else:
                    self.collapse_to_idle()
            else:
                self.set_notch_page(0)
                self.update()

        QTimer.singleShot(350, finalize_completion)

    def animate_to(self, target_w, target_h, duration=None, easing=None):
        if getattr(self, "active_reminder_alert", None) is not None and target_h < 80:
            return
        if getattr(self, "active_update_alert", None) is not None and target_h < 80:
            return
        screen = self.screen() or QApplication.primaryScreen()
        if not screen:
            return
        screen_geo = screen.geometry()
        target_x = screen_geo.x() + (screen_geo.width() - target_w) // 2
        target_y = screen_geo.y() + self.get_notch_top_offset()
        target_rect = QRect(target_x, target_y, target_w, target_h)

        if self.anim and self.anim.state() == QPropertyAnimation.State.Running:
            self.anim.stop()

        self.anim = QPropertyAnimation(self, b"geometry", self)
        if duration is None:
            duration = 300 if target_w > self.width() or target_h > self.height() else 250
        if easing is None:
            easing = QEasingCurve.Type.OutQuad
        self.anim.setDuration(duration)
        self.anim.setEasingCurve(easing)
        self.anim.setStartValue(self.geometry())
        self.anim.setEndValue(target_rect)
        def on_anim_step():
            self.update()
            if hasattr(self, "sub_pill") and self.sub_pill and self.sub_pill.isVisible():
                self.sub_pill.recenter_under_notch()
            if getattr(self, "ai_chat_in_notch", False):
                self.update_ai_chat_geometry()
            if getattr(self, "reminders_in_notch", False):
                self.update_reminder_geometry()
            if getattr(self, "app_search_in_notch", False):
                self.update_app_search_geometry()
            if getattr(self, "weather_in_notch", False):
                self.update_weather_geometry()
            if getattr(self, "hardware_in_notch", False):
                self.update_hardware_geometry()
            if hasattr(self, "dashboard_widget") and self.dashboard_widget and self.dashboard_widget.isVisible():
                self.update_dashboard_geometry()
            if getattr(self, "bucket_in_notch", False) and hasattr(self, "bucket_widget") and self.bucket_widget.isVisible():
                self.update_bucket_geometry()
            if getattr(self, "ticky_drop_in_notch", False) and hasattr(self, "ticky_drop_widget") and self.ticky_drop_widget.isVisible():
                self.update_ticky_drop_geometry()
            if getattr(self, "brightness_in_notch", False) and hasattr(self, "brightness_widget") and self.brightness_widget.isVisible():
                self.update_brightness_geometry()
            if getattr(self, "agent_alert_in_notch", False) and hasattr(self, "agent_alert_widget") and self.agent_alert_widget.isVisible():
                self.update_agent_alert_geometry()

        def on_anim_finished():
            self.ensure_stays_on_top()
            if hasattr(self, "sub_pill") and self.sub_pill and self.sub_pill.isVisible():
                self.sub_pill.recenter_under_notch()
                if not self._is_hovered and self.width() <= self.idle_w + 5 and self.height() <= self.idle_h + 5:
                    self.sub_pill.hide_animated()
            if getattr(self, "reminders_in_notch", False):
                self.update_reminder_geometry()
            if getattr(self, "app_search_in_notch", False):
                self.update_app_search_geometry()
            if getattr(self, "weather_in_notch", False):
                self.update_weather_geometry()
            if getattr(self, "hardware_in_notch", False):
                self.update_hardware_geometry()

        self.anim.valueChanged.connect(on_anim_step)
        self.anim.finished.connect(on_anim_finished)
        self.anim.start()
        self.ensure_stays_on_top()

    def mousePressEvent(self, event):
        self.last_notch_interaction_time = time.time()
        self.wake_to_opaque(duration=150)
        if event.button() == Qt.MouseButton.LeftButton:
            pos = event.position().toPoint()

            # State 2 page indicator dots click (Page 0: Tasks/Time, Page 1: Weather, Page 2: System Stats)
            if not getattr(self, "media_in_notch", False) and hasattr(self, "page_dot_rects") and self.page_dot_rects:
                for dot_rect, p_idx in self.page_dot_rects:
                    if dot_rect.contains(pos):
                        self.set_notch_page(p_idx)
                        return

            # App search mode (children handle clicks)
            if getattr(self, "app_search_in_notch", False):
                return

            # Calendar mode (calendar widget handles clicks)
            if getattr(self, "calendar_in_notch", False):
                return

            # Bucket mode (chip buttons handle clicks)
            if getattr(self, "bucket_in_notch", False):
                return

            # Ticky Drop mode (child widgets handle clicks)
            if getattr(self, "ticky_drop_in_notch", False):
                return

            # Brightness subpage (child slider bar handles clicks)
            if getattr(self, "brightness_in_notch", False):
                return

            # Agent Alert card (child widget handles clicks)
            if getattr(self, "agent_alert_in_notch", False):
                return

            # Unseen completed agent alert -> clicking collapsed/idle notch re-opens it
            if self._unread_agent_alert and self.height() < 56:
                unread = self._unread_agent_alert
                self._unread_agent_alert = None
                self._present_agent_alert(unread)
                return

            # Voice dictation or voice command cancel (×) - always interactive regardless of notch height
            if getattr(self, "dictation_in_notch", False):
                if hasattr(self, "dictation_cancel_rect") and self.dictation_cancel_rect.contains(pos):
                    if getattr(self, "voice_command_in_notch", False):
                        self.cancel_voice_command()
                    else:
                        self.cancel_dictation()
                    return
                return

            # Reminder alert buttons click (Dismiss, Snooze, Done)
            if getattr(self, "active_reminder_alert", None) is not None:
                if hasattr(self, "reminder_dismiss_rect") and self.reminder_dismiss_rect.contains(pos):
                    self.dismiss_reminder_alert()
                    return
                if hasattr(self, "reminder_snooze_rect") and self.reminder_snooze_rect.contains(pos):
                    self.snooze_reminder_alert()
                    return
                if hasattr(self, "reminder_done_rect") and self.reminder_done_rect.contains(pos):
                    self.complete_reminder_alert()
                    return
                return

            # Update alert buttons click (Update now, Remind later)
            if getattr(self, "active_update_alert", None) is not None:
                if hasattr(self, "update_now_rect") and self.update_now_rect.contains(pos):
                    self.start_update_from_alert()
                    return
                if hasattr(self, "update_later_rect") and self.update_later_rect.contains(pos):
                    self.dismiss_update_alert()
                    return
                return

            # When expanded, handle clicks on interactive elements only
            if self.height() > 38:
                # Media player in notch clicks (play/pause, prev, next) - must handle before page checks
                if getattr(self, "media_in_notch", False):
                    # Beside a timer row only the player block itself is claimed by media
                    if (not self.timer_in_notch) or (hasattr(self, "media_block_rect") and self.media_block_rect.contains(pos)):
                        if hasattr(self, "media_script_rect") and self.media_script_rect.contains(pos):
                            self.media_lyrics_romanize = not getattr(self, "media_lyrics_romanize", True)
                            self.update()
                            return
                        if hasattr(self, "media_lyrics_rect") and self.media_lyrics_rect.contains(pos):
                            self.toggle_media_lyrics()
                            return
                        if hasattr(self, "media_play_rect") and self.media_play_rect.contains(pos):
                            self.notch_media_play_pause()
                            return
                        if hasattr(self, "media_prev_rect") and self.media_prev_rect.contains(pos):
                            self.notch_media_prev()
                            return
                        if hasattr(self, "media_next_rect") and self.media_next_rect.contains(pos):
                            self.notch_media_next()
                            return
                    if not self.timer_in_notch:
                        return

                if getattr(self, "notch_page", 0) != 0:
                    # Weather and Hardware monitor pages handle clicks in child widgets
                    return

                # Mini AI chat / voice-answer close button click
                if self.ai_chat_in_notch:
                    if hasattr(self, "notch_ai_close_rect") and self.notch_ai_close_rect.contains(pos):
                        if getattr(self, "voice_answer_in_notch", False):
                            self.collapse_voice_answer()
                        else:
                            self.collapse_ai_chat()
                        return
                    return

                # Reminders mode click handling (passed to reminder_widget children)
                if getattr(self, "reminders_in_notch", False):
                    if not getattr(self, "is_creating_reminder", False):
                        if self._route_add_click(pos):
                            return
                    if getattr(self, "timer_in_notch", False):
                        # Timer controls stay reachable while reminders are shown
                        if self.timer_play_rect.contains(pos):
                            self.toggle_notch_timer_playback()
                            return
                        if self.timer_restart_rect.contains(pos):
                            self.restart_notch_timer()
                            return
                        if self.timer_task_title and self.task_cb_rect.contains(pos):
                            self.on_task_checkbox_clicked()
                            return
                    return

                # 1. Note creation & editing clicks (combined tick / cross / delete pill)
                if self.is_creating_note:
                    if self.note_tick_rect.contains(pos):
                        self.submit_notch_note()
                        return
                    if self.note_cross_rect.contains(pos):
                        self.cancel_notch_note()
                        return
                    if getattr(self, "editing_note_index", None) is not None and self.note_delete_rect.contains(pos):
                        self.delete_notch_note()
                        return

                # 2. Tasks list view clicks (checkbox/play keep their own targets; the row completes)
                if self.tasks_in_notch and not self.is_creating_task:
                    # The capsule stays reachable above the list so Add works without collapsing first
                    if self._route_add_click(pos):
                        return
                    # Checkbox click: complete that specific task
                    for rect, idx, text in self.notch_task_cb_rects:
                        if rect.contains(pos):
                            self._complete_task_from_notch_list(idx, text)
                            return
                    # Play button click: start focus timer for that task
                    for rect, idx, text in self.notch_task_play_rects:
                        if rect.contains(pos):
                            self._start_task_from_notch_list(text)
                            return
                    # Row click anywhere else on the card: mark that task done
                    for rect, idx, text in self.notch_task_rects:
                        if rect.contains(pos):
                            self._complete_task_from_notch_list(idx, text)
                            return
                    return
                if self.is_creating_task:
                    # Only the capsule is live while the creation input owns the extended area
                    self._route_add_click(pos)
                    return

                # 3. Notes Grid view clicks (copy button or note card)
                if self.notes_in_notch:
                    for rect, idx, text in self.notch_note_copy_rects:
                        if rect.contains(pos):
                            cb = QApplication.clipboard()
                            if cb:
                                cb.setText(text)
                            self.copied_note_idx = idx
                            QTimer.singleShot(1500, self._clear_copied_note_feedback)
                            self.update()
                            return
                    for rect, idx, text in self.notch_note_rects:
                        if rect.contains(pos):
                            # Note card clicked; double-click will open inline editor
                            return

                if self.timer_in_notch:
                    if self.timer_play_rect.contains(pos):
                        self.toggle_notch_timer_playback()
                        return
                    if self.timer_restart_rect.contains(pos):
                        self.restart_notch_timer()
                        return
                    # In timer mode: checkbox marks done, card click does nothing extra
                    if self.timer_task_title and self.task_cb_rect.contains(pos):
                        self.on_task_checkbox_clicked()
                        return

                    # Add button / capsule handling while timer is in notch
                    if self.add_expanded:
                        if self.add_toggle_rect.contains(pos):
                            self.collapse_add_mode()
                            return
                        if self.sub_task_rect.contains(pos):
                            self.start_notch_task_creation()
                            return
                        if self.sub_note_rect.contains(pos):
                            self.start_notch_note_creation()
                            return
                        if self.sub_reminder_rect.contains(pos):
                            self.start_notch_reminder_creation()
                            return
                    else:
                        if self.add_btn_rect.contains(pos):
                            self.expand_add_mode()
                            return
                    return
                elif self.add_expanded:
                    if self.add_toggle_rect.contains(pos):
                        self.collapse_add_mode()
                        return
                    if self.sub_task_rect.contains(pos):
                        self.start_notch_task_creation()
                        return
                    if self.sub_note_rect.contains(pos):
                        self.start_notch_note_creation()
                        return
                    if self.sub_reminder_rect.contains(pos):
                        self.start_notch_reminder_creation()
                        return
                else:
                    if self.game_btn_rect.contains(pos):
                        self.set_gaming_mode(source="manual")
                        return
                    if self.brightness_btn_rect.contains(pos):
                        self.show_brightness_in_notch()
                        return
                    if hasattr(self, "time_box_rect") and self.time_box_rect.isValid() and self.time_box_rect.contains(pos):
                        self.toggle_calendar_in_notch()
                        return
                    if self.add_btn_rect.contains(pos):
                        self.expand_add_mode()
                        return
                    if self.bucket_btn_rect.contains(pos):
                        self.toggle_bucket_in_notch()
                        return
                    if self.capture_btn_rect.contains(pos):
                        self.start_quick_screen_capture()
                        return
                    if self.drop_btn_rect.contains(pos):
                        self.show_ticky_drop_in_notch(import_bucket=False)
                        return
                    if self.task_play_rect.contains(pos):
                        self.on_play_task_clicked()
                        return
                    # Checkbox only -> mark done
                    if self.task_cb_rect.contains(pos):
                        self.on_task_checkbox_clicked()
                        return
                    # Task card (non-checkbox) -> expand tasks list
                    if self.task_card_rect.contains(pos):
                        self.show_tasks_in_notch()
                        return
        elif event.button() == Qt.MouseButton.RightButton:
            self.show_context_menu(event.globalPosition().toPoint())

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            if self.notes_in_notch:
                pos = event.position().toPoint()
                # Ignore if double-click was on copy button
                for rect, idx, text in self.notch_note_copy_rects:
                    if rect.contains(pos):
                        return
                # If double-clicked on any note card, edit it inline
                for rect, idx, text in self.notch_note_rects:
                    if rect.contains(pos):
                        self.start_notch_note_editing(idx, text)
                        return
        super().mouseDoubleClickEvent(event)

    def show_context_menu(self, global_pos):
        menu = QMenu(self)

        act_toggle = menu.addAction("Show / Hide Ticky")
        def toggle_ticky():
            self.setVisible(not self.isVisible())
        act_toggle.triggered.connect(toggle_ticky)

        act_settings = menu.addAction("Settings")
        if self.main_window and hasattr(self.main_window, "show_settings_menu"):
            act_settings.triggered.connect(self.main_window.show_settings_menu)

        menu.addSeparator()
        act_quit = menu.addAction("Quit Ticky")
        act_quit.triggered.connect(QApplication.instance().quit)

        menu.exec(global_pos)

    def get_notch_silhouette_path(self, w: float = None, h: float = None) -> QPainterPath:
        """Constructs the silhouette path for the notch according to the active position mode."""
        if w is None:
            w = float(self.width())
        if h is None:
            h = float(self.height())

        # Scale curve radiuses smoothly with height based on base State 2 height (64px)
        open_progress = max(0.0, min(1.0, (h - float(self.idle_h)) / max(1.0, float(self.NOTCH_ROW_HEIGHT) - float(self.idle_h))))
        ear_r = 7.0 + open_progress * 3.0      # 7px to 10px
        corner_r = 12.0 + open_progress * 4.0  # 12px to 16px

        path = QPainterPath()
        is_dynamic_island = (config.load_notch_position("dynamic_island") == "dynamic_island") or (self.get_notch_top_offset() > 0)
        if is_dynamic_island:
            # Dynamic Island mode: Pill silhouette with border radius 50% (capsule) in compact/idle state
            pill_r = (h - 1.0) / 2.0
            if open_progress > 0.0:
                pill_r = min(pill_r, 15.5 + open_progress * 5.5)
            rect = QRectF(0.5, 0.5, w - 1.0, h - 1.0)
            path.addRoundedRect(rect, pill_r, pill_r)
        else:
            # Attached Top Notch mode: Apple MacBook notch silhouette with concave ears into screen bezel
            path.moveTo(0.0, 0.0)
            # Top-left ear (concave curve from screen edge into notch side)
            path.quadTo(ear_r, 0.0, ear_r, ear_r)
            # Left vertical side
            path.lineTo(ear_r, h - corner_r)
            # Bottom-left corner (convex curve into bottom)
            path.quadTo(ear_r, h, ear_r + corner_r, h)
            # Bottom edge
            path.lineTo(w - ear_r - corner_r, h)
            # Bottom-right corner (convex curve into right side)
            path.quadTo(w - ear_r, h, w - ear_r, h - corner_r)
            # Right vertical side
            path.lineTo(w - ear_r, ear_r)
            # Top-right ear (concave curve out to screen edge)
            path.quadTo(w - ear_r, 0.0, w, 0.0)
            # Top edge back to origin
            path.lineTo(0.0, 0.0)
            path.closeSubpath()

        return path

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)

        trans_alpha = getattr(self, "_idle_translucent_opacity", 1.0)
        if trans_alpha < 0.999:
            painter.setOpacity(trans_alpha)

        w = float(self.width())
        h = float(self.height())

        if hasattr(self, "sub_pill") and self.sub_pill and self.sub_pill.isVisible():
            self.sub_pill.recenter_under_notch()

        # Scale curve radiuses smoothly with height based on base State 2 height (64px)
        open_progress = max(0.0, min(1.0, (h - float(self.idle_h)) / max(1.0, float(self.NOTCH_ROW_HEIGHT) - float(self.idle_h))))

        # Construct notch silhouette path (pill in Dynamic Island mode, attached notch with ears in Top Notch mode)
        path = self.get_notch_silhouette_path(w, h)

        # Dynamic theme background fill matching active UI theme (Obsidian, Midnight Blue, etc.)
        notch_bg = QColor(theme.BG_COLOR)
        notch_border = QColor(theme.BORDER_COLOR)
        if not notch_border.isValid():
            notch_border = QColor(255, 255, 255, 75)
        elif notch_bg.lightness() < 128:
            # Enhanced border visibility so the notch silhouette is cleanly defined on dark backgrounds
            notch_border.setAlpha(max(75, notch_border.alpha()))
        else:
            notch_border.setAlpha(max(45, notch_border.alpha()))

        if getattr(self, "_voice_wake_processing", False) or getattr(self, "voice_command_in_notch", False):
            notch_border = QColor(theme.ACCENT_COLOR)
            notch_border.setAlpha(210)

        painter.setBrush(QBrush(notch_bg))
        painter.setPen(QPen(notch_border, 1.2 if getattr(self, "_voice_wake_processing", False) else 1.0))
        painter.drawPath(path)

        # Clip all internal drawing cleanly inside the notch path for pristine edges
        painter.save()
        painter.setClipPath(path)

        # Synchronize eye position and card opacity precisely with notch width progress
        if self.task_peek_active:
            target_w = float(getattr(self, "task_peek_target_w", 380))
            span = max(1.0, target_w - float(self.idle_w))
            progress = max(0.0, min(1.0, (w - float(self.idle_w)) / span))

            total_eyes_w = 49.0
            margin_x = 18.0
            if self.task_peek_side == "right":
                target_eyes_center = margin_x + (total_eyes_w / 2.0)
            else:
                target_eyes_center = target_w - margin_x - (total_eyes_w / 2.0)
            target_eyes_offset = target_eyes_center - (target_w / 2.0)

            self.eyes_offset_x = target_eyes_offset * progress

            if progress < 0.50:
                self.task_peek_opacity = 0.0
            else:
                self.task_peek_opacity = min(1.0, (progress - 0.50) / 0.40)

        # -------------------------------------------------------------
        # Opacity Crossfade: Eyes fade while expanding, Time displays once expanded
        # -------------------------------------------------------------
        # Only crossfade to expanded header when hovered or creating task/note or timer/notes is in notch
        is_page_weather_or_hardware = getattr(self, "notch_page", 0) in (1, 2)
        if getattr(self, "dictation_in_notch", False):
            eyes_opacity = 0.0
            time_opacity = 0.0
        elif getattr(self, "hello_peek_active", False):
            eyes_opacity = 1.0
            time_opacity = 0.0
        elif getattr(self, "status_toast_active", False):
            eyes_opacity = 0.0 if (isinstance(getattr(self, "status_toast_data", None), dict) and self.status_toast_data.get("kind") == "volume") else max(0.0, 1.0 - self.status_toast_val * 3.0)
            time_opacity = 0.0
        elif getattr(self, "time_peek_active", False):
            eyes_opacity = 1.0
            time_opacity = 0.0
        elif getattr(self, "voice_answer_in_notch", False):
            eyes_opacity = 0.0
            time_opacity = 0.0
        elif getattr(self, "ai_chat_in_notch", False):
            eyes_opacity = 1.0
            time_opacity = 0.0
        elif getattr(self, "media_in_notch", False) and not self.timer_in_notch:
            eyes_opacity = 0.0
            time_opacity = 0.0
        elif is_page_weather_or_hardware or h >= 48.0:
            eyes_opacity = 0.0
            time_opacity = 1.0 if getattr(self, "notch_page", 0) == 0 else 0.0
        elif self._is_hovered or self.add_expanded or self.is_creating_task or self.is_creating_note or self.notes_in_notch or self.timer_in_notch or self.tasks_in_notch or getattr(self, "reminders_in_notch", False) or getattr(self, "active_reminder_alert", None) is not None or getattr(self, "active_update_alert", None) is not None:
            eyes_opacity = max(0.0, min(1.0, 1.0 - (open_progress / 0.45)))
            time_opacity = max(0.0, min(1.0, (open_progress - 0.50) / 0.50)) if getattr(self, "notch_page", 0) == 0 else 0.0
        else:
            eyes_opacity = 1.0
            time_opacity = 0.0

        accent_color = QColor(theme.ACCENT_COLOR)

        if getattr(self, "gaming_mode_active", False):
            self.draw_gaming_mini_hud(painter, w, h, accent_color)
            painter.restore()
            return

        # Voice dictation listening HUD (waveform + cancel)
        if getattr(self, "dictation_in_notch", False):
            self._paint_dictation_hud(painter, w, h, accent_color)
            painter.restore()
            return

        # System-Wide App Search HUD
        if getattr(self, "app_search_in_notch", False):
            painter.restore()
            return

        # Embedded Calendar Stage HUD
        if getattr(self, "calendar_in_notch", False):
            painter.restore()
            return

        # Bucket Stage HUD (the bucket child widget paints the rest)
        if getattr(self, "bucket_in_notch", False):
            painter.restore()
            return

        # Ticky Drop Stage HUD
        if getattr(self, "ticky_drop_in_notch", False):
            painter.restore()
            return

        # Brightness Stage HUD
        if getattr(self, "brightness_in_notch", False):
            painter.restore()
            return

        # Agent Bridge Alert Stage HUD
        if getattr(self, "agent_alert_in_notch", False):
            painter.restore()
            return

        # Draw Volume / Bluetooth / Charger / Capture Status Toast Notification
        if self.status_toast_val > 0.005 and getattr(self, "status_toast_active", False):
            self.draw_status_toast(painter, w, h, self.status_toast_val, accent_color)

        # 1. Render Live Typewriter Text OR Cute Square Eyes (with silky smooth crossfade)
        if not getattr(self, "voice_answer_in_notch", False) and eyes_opacity > 0.001:
            eyes_blend = max(0.0, 1.0 - self.typing_blend) * eyes_opacity
            text_blend = self.typing_blend * eyes_opacity

            # Draw Eyes (smoothly squashing & fading when transitioning to typing)
            if eyes_blend > 0.005:
                trans_scale = 1.0 - (self.typing_blend * 0.35)
                base_eye_w = 19.0 * trans_scale
                base_eye_h = 19.0 * trans_scale
                eye_spacing = 11.0 * trans_scale
                base_eye_radius = 5.0 * trans_scale
                base_pupil_size = 8.5 * trans_scale
                base_pupil_radius = 2.5 * trans_scale
                glint_r = 1.6 * trans_scale

                total_eyes_w = base_eye_w * 2.0 + eye_spacing
                if getattr(self, "ai_chat_in_notch", False):
                    start_x = 20.0 + self.eyes_offset_x
                    center_eye_y = 19.0
                else:
                    start_x = (w - total_eyes_w) / 2.0 + self.eyes_offset_x
                    center_eye_y = (h / 2.0) + self.eyes_scroll_y

                # Blinking squash calculation
                scale_h = 1.0 - (self.blink_progress * 0.85)
                base_current_h = max(1.5, base_eye_h * scale_h)

                eye_col = QColor(accent_color)
                eye_col.setAlphaF(eyes_blend)

                # Flat eyes (- -) pupil and glint opacity fade out
                pupil_fade = max(0.0, 1.0 - (self.current_flat_eyes * 1.2))
                pupil_col = QColor(theme.BG_COLOR)
                pupil_col.setAlphaF(eyes_blend * pupil_fade)

                glint_alpha = int(230 * eyes_blend * pupil_fade)
                glint_col = QColor(255, 255, 255, glint_alpha)

                eye_scales = [
                    (self.current_left_eye_scale_x, self.current_left_eye_scale_y),
                    (self.current_right_eye_scale_x, self.current_right_eye_scale_y)
                ]

                ex_positions = [start_x, start_x + base_eye_w + eye_spacing]

                for idx, ex in enumerate(ex_positions):
                    sc_x, sc_y = eye_scales[idx]

                    # Scale for this specific eye
                    eye_w = base_eye_w * sc_x
                    normal_eye_h = base_current_h * sc_y

                    # Flat line eyes (- -) and Half-closed eyes calculation
                    flat_h = max(2.5, 3.2 * trans_scale)
                    half_closed_h = max(3.0, 9.5 * trans_scale * sc_y)

                    # First apply half-closed drooping
                    eye_h = (1.0 - self.current_half_closed) * normal_eye_h + self.current_half_closed * half_closed_h
                    eye_radius = (1.0 - self.current_half_closed) * base_eye_radius + self.current_half_closed * (3.8 * trans_scale)

                    # Then apply flat line squash if active (- -)
                    eye_h = (1.0 - self.current_flat_eyes) * eye_h + self.current_flat_eyes * flat_h
                    eye_radius = (1.0 - self.current_flat_eyes) * eye_radius + self.current_flat_eyes * (flat_h / 2.0)

                    # Center alignment
                    cur_ex = ex - (eye_w - base_eye_w) / 2.0
                    cur_ey = center_eye_y - (eye_h / 2.0)

                    # Outer eye
                    painter.setPen(Qt.PenStyle.NoPen)
                    painter.setBrush(QBrush(eye_col))
                    painter.drawRoundedRect(
                        QRectF(cur_ex, cur_ey, eye_w, eye_h),
                        eye_radius,
                        min(eye_radius, eye_h / 2.0)
                    )

                    # Inner pupil (moves towards cursor or gaze override)
                    if self.blink_progress < 0.7 and self.current_flat_eyes < 0.85:
                        pupil_w = base_pupil_size * sc_x
                        pupil_h_normal = max(1.5, base_pupil_size * sc_y * scale_h)
                        # When half-closed, pupil scales down proportionally so it fits nicely inside the eye
                        pupil_h = max(2.0, min(eye_h - 2.0, pupil_h_normal * (1.0 - 0.40 * self.current_half_closed)))

                        px = cur_ex + (eye_w - pupil_w) / 2.0 + (self.pupil_x * trans_scale)
                        py = cur_ey + (eye_h - pupil_h) / 2.0 + (self.pupil_y * trans_scale * (1.0 - 0.35 * self.current_half_closed))

                        painter.setBrush(QBrush(pupil_col))
                        painter.drawRoundedRect(
                            QRectF(px, py, pupil_w, pupil_h),
                            base_pupil_radius,
                            min(base_pupil_radius, pupil_h / 2.0)
                        )

                        # Cute sparkle glint
                        if self.blink_progress < 0.4 and self.current_flat_eyes < 0.5:
                            gx = cur_ex + (4.0 * trans_scale * sc_x)
                            gy = cur_ey + (3.0 * trans_scale * sc_y if self.current_half_closed > 0.5 else 4.0 * trans_scale * sc_y)
                            painter.setBrush(QBrush(glint_col))
                            painter.drawEllipse(QPointF(gx, gy), glint_r * (1.0 - 0.2 * self.current_half_closed), glint_r * (1.0 - 0.2 * self.current_half_closed))

                if getattr(self, "_unread_agent_alert", None) and self.height() < 48 and not getattr(self, "status_toast_active", False):
                    dot_col = QColor(self._unread_agent_alert.get("color") or "#38BDF8")
                    dot_col.setAlphaF(min(1.0, eyes_blend))
                    painter.setBrush(QBrush(dot_col))
                    painter.setPen(Qt.PenStyle.NoPen)
                    painter.drawEllipse(QPointF(w - 14.0, h / 2.0), 3.6, 3.6)

            # Draw Startup "Hello" Peek (slow Freehand cursive reveal)
            if self.hello_opacity > 0.005 and eyes_opacity > 0.5:
                self.draw_ground_hello_peek(painter, w, h, self.hello_opacity * eyes_opacity * (1.0 - self.typing_blend), accent_color)

            # Draw Ground Time Peek (rolling down from top)
            if self.time_peek_val > 0.005 and eyes_opacity > 0.5:
                self.draw_ground_time_peek(painter, w, h, self.time_peek_val * eyes_opacity * (1.0 - self.typing_blend), accent_color)

            # Draw Ground Task Peek Card (expanded pill)
            if self.task_peek_opacity > 0.005 and eyes_opacity > 0.5:
                self.draw_ground_task_peek(painter, w, h, self.task_peek_opacity * eyes_opacity * (1.0 - self.typing_blend), accent_color)

            # Draw Typewriter Text (smoothly scaling in with smooth caret & ribbon scroll)
            if text_blend > 0.005:
                self.draw_typewriter_text(painter, w, h, text_blend, accent_color)

        # Render Top Header Elements when in Mini AI Chat Mode
        if getattr(self, "ai_chat_in_notch", False):
            font_family = config.load_font_family("DM Sans")

            # Close Button [✕] at top-right
            close_size = 18.0
            close_x = w - 16.0 - close_size
            close_y = 9.0
            close_rect = QRectF(close_x, close_y, close_size, close_size)
            self.notch_ai_close_rect = QRect(int(close_x - 3), int(close_y - 3), int(close_size + 6), int(close_size + 6))

            # AI Provider & LLM Mode Text is hidden in the compact voice-answer state.
            if not getattr(self, "voice_answer_in_notch", False):
                provider_name = config.load_ai_provider("Gemini").strip()
                model_name = config.load_ai_model("gemini-1.5-flash").strip()

                text_x = 78.0
                max_text_w = max(80.0, close_x - text_x - 12.0)

                # 1. AI Provider (Title)
                font_provider = QFont()
                font_provider.setFamilies([font_family, "Segoe UI", "Arial", "sans-serif"])
                font_provider.setPointSize(9.5)
                font_provider.setWeight(QFont.Weight.Bold)
                painter.setFont(font_provider)
                painter.setPen(QColor(theme.TEXT_PRIMARY))
                painter.drawText(QRectF(text_x, 3.0, max_text_w, 16.0), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, provider_name)

                # 2. LLM Mode (Subtitle below provider)
                font_model = QFont()
                font_model.setFamilies([font_family, "Segoe UI", "Arial", "sans-serif"])
                font_model.setPointSize(7.8)
                font_model.setWeight(QFont.Weight.Medium)
                painter.setFont(font_model)
                fm_model = QFontMetrics(font_model)
                elided_model = fm_model.elidedText(model_name, Qt.TextElideMode.ElideRight, int(max_text_w))
                painter.setPen(QColor(theme.TEXT_SECONDARY))
                painter.drawText(QRectF(text_x, 19.0, max_text_w, 14.0), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, elided_model)

            # 3. Top-Right Close Button [✕]
            if self.hover_ai_close:
                h_bg = QColor(theme.HOVER_COLOR)
                h_bg.setAlpha(180)
                painter.setBrush(QBrush(h_bg))
                painter.setPen(Qt.PenStyle.NoPen)
                painter.drawRoundedRect(close_rect, 5.0, 5.0)
                c_pen = QColor(255, 255, 255)
            else:
                c_pen = QColor(theme.TEXT_SECONDARY)

            painter.setPen(QPen(c_pen, 1.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            cx = close_x + close_size / 2.0
            cy = close_y + close_size / 2.0
            p_len = 3.6
            painter.drawLine(QPointF(cx - p_len, cy - p_len), QPointF(cx + p_len, cy + p_len))
            painter.drawLine(QPointF(cx + p_len, cy - p_len), QPointF(cx - p_len, cy + p_len))


        # 2. Render Header (Time | Add Button | Random Task) once expanded (Page 0 only)
        media_shares_row = self.media_timer_combined()
        if getattr(self, "notch_page", 0) == 0 and time_opacity > 0.001 and not getattr(self, "ai_chat_in_notch", False) and (not getattr(self, "media_in_notch", False) or media_shares_row):
            self.draw_expanded_header(painter, w, h, time_opacity, accent_color)

        # 3. Render Media Player Controls once expanded (beside the timer row when both are open)
        if getattr(self, "media_in_notch", False) and not getattr(self, "time_peek_active", False) and not getattr(self, "hello_peek_active", False) and not getattr(self, "status_toast_active", False):
            left_x = self._media_row_left_x if (media_shares_row and self._media_row_left_x > 0) else None
            if left_x is None:
                self._media_row_left_x = 0.0
            self.draw_media_in_notch(painter, w, h, 1.0, accent_color, left_x=left_x)

        # 4. State 2 Bottom Page Indicator Dots (0: Tasks/Time, 1: Weather, 2: System Stats) - not shown in media player mode
        if not getattr(self, "media_in_notch", False):
            self.draw_page_indicator_dots(painter, w, h, accent_color)
        else:
            self.page_dot_rects = []

        painter.restore()

    def draw_page_indicator_dots(self, painter, w, h, accent_color):
        """Draws the bottom 3-dot page indicator for State 2 (Page 0, 1, 2)."""
        if (self._is_hovered or h >= 48.0) and not self._stage_owns_notch_off_page():
            self.page_dot_rects = []
            num_pages = 3
            active_page = getattr(self, "notch_page", 0)
            active_dot_w = 16.0
            inactive_dot_w = 5.0
            dot_h = 4.5
            dot_gap = 5.0

            total_dots_w = (active_dot_w if active_page == 0 else inactive_dot_w) + dot_gap + \
                           (active_dot_w if active_page == 1 else inactive_dot_w) + dot_gap + \
                           (active_dot_w if active_page == 2 else inactive_dot_w)

            start_dot_x = (w - total_dots_w) / 2.0
            dot_y = h - 14.0
            cur_x = start_dot_x

            for p_idx in range(num_pages):
                is_act = (p_idx == active_page)
                dw = active_dot_w if is_act else inactive_dot_w
                dot_rect = QRectF(cur_x, dot_y, dw, dot_h)
                hitbox = QRect(int(cur_x - 4), int(dot_y - 6), int(dw + 8), 16)
                self.page_dot_rects.append((hitbox, p_idx))

                painter.setPen(Qt.PenStyle.NoPen)
                if is_act:
                    dot_col = QColor(accent_color)
                    painter.setBrush(QBrush(dot_col))
                else:
                    dot_col = QColor(255, 255, 255)
                    dot_col.setAlpha(65)
                    painter.setBrush(QBrush(dot_col))
                painter.drawRoundedRect(dot_rect, 2.25, 2.25)
                cur_x += dw + dot_gap
        else:
            self.page_dot_rects = []

    def set_idle_typing_echo_enabled(self, enabled: bool):
        """Toggle global keystroke typewriter echo in the idle notch."""
        enabled = bool(enabled)
        config.save_idle_typing_echo_enabled(enabled)
        self.idle_typing_echo_enabled = enabled
        if not enabled:
            self.is_typing = False
            self.typed_text = ""
            self.typing_blend = 0.0
            self.key_states.clear()
            self.key_down_time.clear()
            self.update()

    def _on_fullscreen_game_changed(self, is_fullscreen: bool):
        self.gaming_mode_auto_active = bool(is_fullscreen)
        self.refresh_gaming_mode_state()

    def set_gaming_mode(self, enabled=None, source: str = "manual"):
        """Toggle or explicitly set manual Gaming Mode, then re-evaluate active state."""
        if enabled is None:
            new_val = not bool(self.gaming_mode_manual)
        else:
            new_val = bool(enabled)
        self.gaming_mode_manual = new_val
        if source == "manual":
            config.save_gaming_mode_enabled(new_val)
        self.refresh_gaming_mode_state()

    def refresh_gaming_mode_state(self):
        """Enter, update style of, or exit Gaming Mode cleanly."""
        auto_enabled = config.load_gaming_mode_auto(True)
        should_be_active = bool(self.gaming_mode_manual or (auto_enabled and self.gaming_mode_auto_active))
        prev_active = bool(self.gaming_mode_active)

        if should_be_active == prev_active:
            if should_be_active:
                self._apply_gaming_mode_presentation()
            return

        if should_be_active:
            self._pre_game_snapshot = self._snapshot_current_state()
            self.cancel_idle_animations()
            self.idle_cycle_timer.stop()
            self.unhover_collapse_timer.stop()
            self._clear_stage_overlays_for_peek()

            if hasattr(self, "voice_command_service") and self.voice_command_service:
                self.voice_command_service.set_external_mic_busy(True)

            if config.load_gaming_mode_pre_boost(False):
                import threading
                from utils.memreduct import trigger_memreduct_clean
                threading.Thread(target=trigger_memreduct_clean, daemon=True).start()

            self.gaming_mode_active = True
            self._apply_gaming_mode_presentation()
            self.gaming_mode_changed.emit(True)
        else:
            self.gaming_mode_active = False
            self._stop_gaming_hud_worker()
            self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, False)
            set_click_through(int(self.winId()), False)

            self.eye_timer.setInterval(16)
            self.eye_timer.start()
            self.idle_cycle_timer.start()
            if hasattr(self, "voice_command_service") and self.voice_command_service:
                self.voice_command_service.set_external_mic_busy(False)

            snap = self._pre_game_snapshot
            self._pre_game_snapshot = None
            self._restore_state_snapshot(snap)
            self.gaming_mode_changed.emit(False)

    def _start_gaming_hud_worker(self):
        if self._gaming_hud_worker is None:
            from utils.hardware_service import HardwareWorker
            self._gaming_hud_worker = HardwareWorker(poll_interval_ms=1500, parent=self)
            self._gaming_hud_worker.stats_updated.connect(self._on_gaming_hud_stats)
            self._gaming_hud_worker.start()
        self._gaming_hud_worker.resume()

    def _stop_gaming_hud_worker(self):
        if self._gaming_hud_worker is not None:
            self._gaming_hud_worker.stop()
            self._gaming_hud_worker.wait(500)
            self._gaming_hud_worker = None

    def _on_gaming_hud_stats(self, data: dict):
        if not isinstance(data, dict) or not getattr(self, "gaming_mode_active", False):
            return
        cpu = data.get("cpu", {}).get("percent")
        gpu = data.get("gpu", {}).get("percent")
        ram = data.get("memory", {}).get("percent")
        self.gaming_hud_stats = {
            "cpu": f"{int(round(cpu))}%" if cpu is not None else "--",
            "gpu": f"{int(round(gpu))}%" if gpu is not None else "--",
            "ram": f"{int(round(ram))}%" if ram is not None else "--",
        }
        self.update()

    def _apply_gaming_mode_presentation(self):
        style = config.load_gaming_mode_style("silent")
        self.eye_timer.stop()
        if style == "mini_hud":
            self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
            set_click_through(int(self.winId()), True)
            if not self.isVisible():
                self.show()
            self.wake_to_opaque(duration=0)
            self.resize(248, 28)
            self.reposition_notch()
            self._start_gaming_hud_worker()
            self.update()
        else:
            self._stop_gaming_hud_worker()
            self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, False)
            set_click_through(int(self.winId()), False)
            self.hide()

    def draw_gaming_mini_hud(self, painter, w, h, accent_color):
        """Draws a minimal click-through gaming strip: Clock | CPU | GPU | RAM."""
        painter.save()
        now = QDateTime.currentDateTime()
        time_str = self.clock_time_string(now, config.load_use_24h(True), False)
        stats = getattr(self, "gaming_hud_stats", {}) or {}
        text = f"{time_str}   CPU {stats.get('cpu', '--')}   GPU {stats.get('gpu', '--')}   RAM {stats.get('ram', '--')}"

        font = QFont(config.load_font_family("DM Sans"))
        font.setPointSizeF(8.6)
        font.setWeight(QFont.Weight.DemiBold)
        painter.setFont(font)
        col = QColor(theme.TEXT_PRIMARY)
        col.setAlpha(235)
        painter.setPen(col)
        painter.drawText(QRectF(8.0, 0.0, w - 16.0, h), Qt.AlignmentFlag.AlignCenter, text)
        painter.restore()

    def draw_status_toast(self, painter, w, h, opacity, accent_color):
        """Draws Bluetooth device connection + battery or Laptop Charging toast in the notch."""
        data = getattr(self, "status_toast_data", None)
        if opacity <= 0.001 or not isinstance(data, dict):
            return

        kind = data.get("kind", "bluetooth")
        slide_y = (1.0 - self.status_toast_val) * 7.0
        cy = (h / 2.0) + slide_y

        if kind == "volume":
            painter.save()
            muted = bool(data.get("muted", False))
            vol_pct = max(0, min(100, int(data.get("volume", 0))))
            is_silent = muted or vol_pct == 0

            # 1. Left speaker / mute circular badge
            badge_d = 24.0
            badge_x = 10.0
            badge_y = cy - badge_d / 2.0
            badge_cx = badge_x + badge_d / 2.0
            badge_cy = cy

            if muted:
                badge_col = QColor(239, 68, 68, int(44 * opacity))
                icon_col = QColor(248, 113, 113, int(250 * opacity))
            else:
                badge_col = QColor(accent_color)
                badge_col.setAlpha(int(42 * opacity))
                icon_col = QColor(255, 255, 255, int(245 * opacity))

            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(badge_col))
            painter.drawEllipse(QRectF(badge_x, badge_y, badge_d, badge_d))

            # Speaker cone + waves or mute slash
            cone = QPainterPath()
            cone.moveTo(badge_cx - 5.2, badge_cy - 2.0)
            cone.lineTo(badge_cx - 2.6, badge_cy - 2.0)
            cone.lineTo(badge_cx + 0.8, badge_cy - 4.8)
            cone.lineTo(badge_cx + 0.8, badge_cy + 4.8)
            cone.lineTo(badge_cx - 2.6, badge_cy + 2.0)
            cone.lineTo(badge_cx - 5.2, badge_cy + 2.0)
            cone.closeSubpath()
            painter.setBrush(QBrush(icon_col))
            painter.drawPath(cone)

            pen_w = QPen(icon_col, 1.45, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
            painter.setPen(pen_w)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            if is_silent:
                painter.drawLine(QPointF(badge_cx + 2.4, badge_cy - 2.6), QPointF(badge_cx + 6.4, badge_cy + 2.6))
                painter.drawLine(QPointF(badge_cx + 6.4, badge_cy - 2.6), QPointF(badge_cx + 2.4, badge_cy + 2.6))
            else:
                painter.drawArc(QRectF(badge_cx - 1.2, badge_cy - 3.2, 5.2, 6.4), -55 * 16, 110 * 16)
                if vol_pct >= 45:
                    painter.drawArc(QRectF(badge_cx - 0.8, badge_cy - 5.2, 8.2, 10.4), -55 * 16, 110 * 16)

            # 2. Right % / Muted label
            label_w = 40.0
            right_edge = w - 11.0
            lbl_rect = QRectF(right_edge - label_w, cy - 10.0, label_w, 20.0)
            vol_font = QFont(config.load_font_family("DM Sans"))
            vol_font.setPointSizeF(9.5)
            vol_font.setWeight(QFont.Weight.Bold)
            painter.setFont(vol_font)
            lbl_col = QColor(248, 113, 113, int(245 * opacity)) if muted else QColor(255, 255, 255, int(245 * opacity))
            painter.setPen(lbl_col)
            painter.drawText(lbl_rect, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, "Mute" if muted else f"{vol_pct}%")

            # 3. Horizontal volume fill bar in middle
            bar_x = badge_x + badge_d + 11.0
            bar_right = lbl_rect.left() - 10.0
            bar_w = max(40.0, bar_right - bar_x)
            bar_h = 6.0
            bar_y = cy - bar_h / 2.0
            bar_rect = QRectF(bar_x, bar_y, bar_w, bar_h)

            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(QColor(255, 255, 255, int(32 * opacity))))
            painter.drawRoundedRect(bar_rect, 3.0, 3.0)

            fill_w = bar_w * (vol_pct / 100.0)
            if fill_w > 0.5:
                fill_col = QColor(148, 163, 184, int(190 * opacity)) if muted else QColor(accent_color)
                if not muted:
                    fill_col.setAlpha(int(235 * opacity))
                painter.setBrush(QBrush(fill_col))
                painter.drawRoundedRect(QRectF(bar_x, bar_y, max(bar_h, fill_w) if fill_w >= bar_h * 0.6 else fill_w, bar_h), 3.0, 3.0)

            painter.restore()
            return

        title = str(data.get("title") or ("Charging" if kind == "charger" else "Bluetooth"))
        battery = data.get("battery", None)

        painter.save()

        # 1. Left circular icon badge (Bluetooth symbol or Charger lightning)
        badge_d = 24.0
        badge_x = 10.0
        badge_y = cy - badge_d / 2.0
        badge_cx = badge_x + badge_d / 2.0
        badge_cy = cy

        if kind == "charger":
            badge_col = QColor(34, 197, 94, int(44 * opacity))
            icon_col = QColor(74, 222, 128, int(250 * opacity))
        else:
            badge_col = QColor(56, 189, 248, int(42 * opacity))
            icon_col = QColor(56, 189, 248, int(250 * opacity))

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(badge_col))
        painter.drawEllipse(QRectF(badge_x, badge_y, badge_d, badge_d))

        if kind == "capture":
            cap_svg = SCREEN_CAPTURE_SVG.replace("COLOR_PLACEHOLDER", icon_col.name())
            r_cap = QSvgRenderer(QByteArray(cap_svg.encode("utf-8")))
            r_cap.render(painter, QRectF(badge_cx - 7.5, badge_cy - 7.5, 15.0, 15.0))
        elif kind == "charger":
            bolt = QPainterPath()
            bolt.moveTo(badge_cx + 1.4, badge_cy - 6.2)
            bolt.lineTo(badge_cx - 3.8, badge_cy + 0.6)
            bolt.lineTo(badge_cx - 0.2, badge_cy + 0.6)
            bolt.lineTo(badge_cx - 1.4, badge_cy + 6.2)
            bolt.lineTo(badge_cx + 3.8, badge_cy - 0.6)
            bolt.lineTo(badge_cx + 0.2, badge_cy - 0.6)
            bolt.closeSubpath()
            painter.setBrush(QBrush(icon_col))
            painter.drawPath(bolt)
        else:
            bt = QPainterPath()
            bt.moveTo(badge_cx - 0.4, badge_cy - 5.6)
            bt.lineTo(badge_cx - 0.4, badge_cy + 5.6)
            bt.lineTo(badge_cx + 3.4, badge_cy + 2.4)
            bt.lineTo(badge_cx - 3.4, badge_cy - 2.4)
            bt.moveTo(badge_cx - 3.4, badge_cy + 2.4)
            bt.lineTo(badge_cx + 3.4, badge_cy - 2.4)
            bt.lineTo(badge_cx - 0.4, badge_cy - 5.6)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            pen_bt = QPen(icon_col, 1.55, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
            painter.setPen(pen_bt)
            painter.drawPath(bt)

        # 2. Right battery / charging capsule (with actual % drawn inside)
        has_bat_capsule = (battery is not None) or (kind == "charger")
        cap_w = 40.0
        cap_h = 18.0
        nub_w = 2.4
        nub_h = 7.0
        right_edge = w - 11.0

        if has_bat_capsule:
            cap_x = right_edge - nub_w - cap_w
            cap_y = cy - cap_h / 2.0
            cap_rect = QRectF(cap_x, cap_y, cap_w, cap_h)

            track_col = QColor(255, 255, 255, int(24 * opacity))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(track_col))
            painter.drawRoundedRect(cap_rect, 5.0, 5.0)

            pct_val = max(0, min(100, int(battery))) if battery is not None else 100
            if kind == "charger" or pct_val >= 50:
                fill_col = QColor(34, 197, 94, int(215 * opacity))
            elif pct_val >= 21:
                fill_col = QColor(245, 158, 11, int(215 * opacity))
            else:
                fill_col = QColor(239, 68, 68, int(225 * opacity))

            fill_pad = 1.6
            inner_w = max(0.0, (cap_w - fill_pad * 2.0) * (pct_val / 100.0))
            if inner_w > 0.5:
                painter.save()
                clip_path = QPainterPath()
                clip_path.addRoundedRect(QRectF(cap_x + fill_pad, cap_y + fill_pad, cap_w - fill_pad * 2.0, cap_h - fill_pad * 2.0), 3.6, 3.6)
                painter.setClipPath(clip_path)
                painter.setBrush(QBrush(fill_col))
                painter.drawRect(QRectF(cap_x + fill_pad, cap_y + fill_pad, inner_w, cap_h - fill_pad * 2.0))
                painter.restore()

            rim_col = QColor(255, 255, 255, int(135 * opacity))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(rim_col, 1.05))
            painter.drawRoundedRect(cap_rect, 5.0, 5.0)

            nub_rect = QRectF(cap_x + cap_w + 0.6, cy - nub_h / 2.0, nub_w, nub_h)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(QColor(255, 255, 255, int(150 * opacity))))
            painter.drawRoundedRect(nub_rect, 1.1, 1.1)

            pct_label = f"{pct_val}%" if battery is not None else "AC"
            bat_font = QFont(config.load_font_family("DM Sans"))
            bat_font.setPointSizeF(7.6)
            bat_font.setWeight(QFont.Weight.Bold)
            painter.setFont(bat_font)
            # Crisp dark shadow pass keeps digits readable over both light green fill and dark track
            painter.setPen(QColor(0, 0, 0, int(185 * opacity)))
            painter.drawText(QRectF(cap_x, cap_y + 0.6, cap_w, cap_h), Qt.AlignmentFlag.AlignCenter, pct_label)
            painter.setPen(QColor(255, 255, 255, int(250 * opacity)))
            painter.drawText(cap_rect, Qt.AlignmentFlag.AlignCenter, pct_label)
            text_right_limit = cap_x - 10.0
        else:
            # Connected status dot if device doesn't publish battery telemetry
            dot_col = QColor(52, 211, 153, int(235 * opacity))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(dot_col))
            painter.drawEllipse(QPointF(right_edge - 6.0, cy), 4.0, 4.0)
            text_right_limit = right_edge - 18.0

        # 3. Center Title (Device Name or "Charging")
        text_left = badge_x + badge_d + 10.0
        avail_w = max(40.0, text_right_limit - text_left)
        title_font = QFont(config.load_font_family("DM Sans"))
        title_font.setPointSizeF(9.8)
        title_font.setWeight(QFont.Weight.DemiBold)
        fm = QFontMetricsF(title_font)
        elided_title = fm.elidedText(title, Qt.TextElideMode.ElideRight, avail_w)

        title_col = QColor(theme.TEXT_PRIMARY)
        title_col.setAlpha(int(245 * opacity))
        painter.setFont(title_font)
        painter.setPen(title_col)
        painter.drawText(QRectF(text_left, cy - 11.0, avail_w, 22.0), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, elided_title)

        painter.restore()

    def draw_ground_hello_peek(self, painter, w, h, opacity, accent_color):
        """Draws the slow Freehand 'Hello' greeting inside the idle notch after startup."""
        if opacity <= 0.001:
            return

        font = QFont(self._get_hello_font_family())
        font.setPointSizeF(22.0)
        font.setWeight(QFont.Weight.Normal)
        font.setStyleStrategy(QFont.StyleStrategy.PreferAntialias | QFont.StyleStrategy.PreferQuality)

        fm = QFontMetricsF(font)
        greeting = "Hello"
        tb = fm.tightBoundingRect(greeting)
        baseline_x = (w - tb.width()) / 2.0 - tb.x()
        baseline_y = (h / 2.0) - (tb.y() + tb.height() / 2.0) + self.hello_y_offset

        text_left = baseline_x + tb.x() - 2.0
        text_span = max(24.0, tb.width() + 4.0)
        feather = 18.0
        reveal_pos = max(0.0, min(1.0, self.hello_reveal))
        lead_x = text_left + (text_span + feather * 2.0) * reveal_pos - feather

        grad = QLinearGradient(lead_x - feather, 0.0, lead_x + feather, 0.0)
        text_col = QColor(theme.TEXT_PRIMARY)
        text_col.setAlpha(int(248 * opacity))
        edge_col = QColor(accent_color)
        edge_col.setAlpha(int(180 * opacity))
        clear_col = QColor(theme.TEXT_PRIMARY)
        clear_col.setAlpha(0)
        grad.setColorAt(0.0, text_col)
        grad.setColorAt(0.55, edge_col)
        grad.setColorAt(1.0, clear_col)

        painter.save()
        painter.setFont(font)
        painter.setPen(QPen(QBrush(grad), 1.0))
        painter.drawText(QPointF(baseline_x, baseline_y), greeting)
        painter.restore()

    def draw_ground_time_peek(self, painter, w, h, opacity, accent_color):
        """Draws the scrolling time and date peek in ground stage (spacious 200x38 notch)."""
        if opacity <= 0.001:
            return

        font_family = config.load_font_family("DM Sans")
        spec = self.clock_style_spec()
        now = QDateTime.currentDateTime()
        use_24h = config.load_use_24h(True)
        show_sec = config.load_show_seconds(False)

        time_str = self.clock_time_string(now, use_24h, show_sec)
        date_str = self.clock_date_string(now, spec)

        font_time, font_date = self.make_clock_fonts(11.0, 8.5)

        # Smooth vertical roll down
        roll_offset = (1.0 - self.time_peek_val) * 18.0

        painter.save()
        painter.setFont(font_time)
        peek_time_col = self.clock_time_color(accent_color, spec=spec)
        peek_time_col.setAlpha(int(245 * opacity))
        painter.setPen(peek_time_col)
        time_rect = QRectF(0, 2.5 - roll_offset, w, 17.0)
        painter.drawText(time_rect, Qt.AlignmentFlag.AlignCenter, time_str)

        if self.clock_date_visible(spec):
            painter.setFont(font_date)
            date_col = QColor(theme.TEXT_SECONDARY)
            painter.setPen(QColor(date_col.red(), date_col.green(), date_col.blue(), int(210 * opacity)))
            date_rect = QRectF(0, 19.5 - roll_offset, w, 14.0)
            painter.drawText(date_rect, Qt.AlignmentFlag.AlignCenter, date_str)
        painter.restore()

    def draw_ground_task_peek(self, painter, w, h, opacity, accent_color):
        """Draws the expanded task peek card in ground stage (spacious 42px height notch)."""
        if opacity <= 0.001 or not self.task_peek_title:
            return

        card_h = 30.0
        card_y = (h - card_h) / 2.0
        margin_x = 18.0
        total_eyes_w = 49.0
        gap = 14.0

        card_w = float(getattr(self, "task_peek_card_w", 200.0))

        if self.task_peek_side == "right":
            card_x = margin_x + total_eyes_w + gap
        else:
            card_x = margin_x

        painter.save()

        # 1. Card Container: MAIN_CARD_COLOR background + task_color tinted rim
        card_rect = QRectF(card_x, card_y, card_w, card_h)
        card_bg = QColor(theme.MAIN_CARD_COLOR)
        card_bg.setAlpha(int(175 * opacity))

        task_color = QColor(get_task_color(self.task_peek_title))
        b_base = QColor(theme.BORDER_COLOR)
        r = b_base.red() + int((task_color.red() - b_base.red()) * 0.35)
        g = b_base.green() + int((task_color.green() - b_base.green()) * 0.35)
        b = b_base.blue() + int((task_color.blue() - b_base.blue()) * 0.35)
        card_border = QColor(r, g, b, int(75 * opacity))

        painter.setBrush(QBrush(card_bg))
        painter.setPen(QPen(card_border, 1.0))
        painter.drawRoundedRect(card_rect, 8.0, 8.0)

        # 2. Checkbox [ ] inside card with task color
        cb_size = 16.0
        cb_x = card_x + 10.0
        cb_y = card_y + (card_h - cb_size) / 2.0
        cb_rect = QRectF(cb_x, cb_y, cb_size, cb_size)
        cb_fill = QColor(task_color.red(), task_color.green(), task_color.blue(), int(38 * opacity))
        cb_border = QColor(task_color)
        cb_border.setAlphaF(opacity)
        painter.setBrush(QBrush(cb_fill))
        painter.setPen(QPen(cb_border, 1.3))
        painter.drawRoundedRect(cb_rect, 4.0, 4.0)

        # 3. Start Task / Focus Button on the right
        play_size = 16.0
        play_x = card_x + card_w - 10.0 - play_size
        play_y = card_y + (card_h - play_size) / 2.0
        play_rect = QRectF(play_x, play_y, play_size, play_size)
        colored_svg = FOCUS_SVG.replace("COLOR_PLACEHOLDER", task_color.name())
        renderer_focus = QSvgRenderer(QByteArray(colored_svg.encode("utf-8")))
        renderer_focus.render(painter, play_rect)

        # 4. Task text in task_color
        text_x = cb_x + cb_size + 9.0
        elided_text = getattr(self, "task_peek_elided_title", self.task_peek_title)

        if not hasattr(self, "cached_font_task") or self.cached_font_task is None:
            font_family = config.load_font_family("DM Sans")
            self.cached_font_task = QFont()
            self.cached_font_task.setFamilies([font_family, "Segoe UI", "Arial", "sans-serif"])
            self.cached_font_task.setPointSize(9)
            self.cached_font_task.setWeight(QFont.Weight.Medium)
            self.cached_fm_task = QFontMetrics(self.cached_font_task)

        painter.setFont(self.cached_font_task)
        text_col = QColor(task_color)
        text_col.setAlphaF(opacity)
        painter.setPen(text_col)
        text_y = card_y + (card_h / 2.0) + (self.cached_fm_task.capHeight() / 2.0)
        painter.drawText(QPointF(text_x, text_y), elided_text)

        painter.restore()

    def _draw_header_circle_icon(self, painter, x, y, size, svg_template, hovered, active, opacity, accent_color):
        """Render a circular header action button with a crisp centered SVG glyph."""
        rect = QRectF(x, y, size, size)
        if hovered or active:
            bg = QColor(accent_color)
            bg.setAlphaF(opacity if hovered else 0.78 * opacity)
        else:
            bg = QColor(255, 255, 255, int(26 * opacity))
        painter.setBrush(QBrush(bg))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(rect)

        icon_size = 20.0
        icon_rect = QRectF(x + (size - icon_size) / 2.0, y + (size - icon_size) / 2.0, icon_size, icon_size)
        colored_svg = svg_template.replace("COLOR_PLACEHOLDER", "#FFFFFF")
        renderer = QSvgRenderer(QByteArray(colored_svg.encode("utf-8")))
        painter.save()
        painter.setOpacity(opacity)
        renderer.render(painter, icon_rect)
        painter.restore()

    def draw_expanded_header(self, painter, w, h, opacity, accent_color):
        """
        Draw the expanded notch header:
        - When timer_in_notch:
            [Time + Date Box (peek only)] [Timer Card (Standalone or Task Timer)] [Add Button / Capsule]
        - Normal mode:
            [Time + Date Box] [Task Card (Checkbox + Text + Start Task Button)] [Add Button / Capsule]
        """
        font_family = config.load_font_family("DM Sans")
        # Only the dashboard branch below re-arms these, so every other mode drops the hitboxes.
        self.bucket_btn_rect = QRect()
        self.game_btn_rect = QRect()
        self.brightness_btn_rect = QRect()
        self.capture_btn_rect = QRect()
        self.drop_btn_rect = QRect()

        spec = self.clock_style_spec()
        font_time, font_date = self.make_clock_fonts(10, 8)

        font_task = QFont()
        font_task.setFamilies([font_family, "Segoe UI", "Arial", "sans-serif"])
        font_task.setPointSize(9)
        font_task.setWeight(QFont.Weight.Medium)
        if self.task_completed_anim:
            font_task.setStrikeOut(True)

        now = QDateTime.currentDateTime()
        use_24h = config.load_use_24h(True)
        show_sec = config.load_show_seconds(True)
        show_date = self.clock_date_visible(spec)

        time_str = self.clock_time_string(now, use_24h, show_sec)
        full_date = self.clock_date_string(now, spec)

        painter.setFont(font_time)
        fm_time = painter.fontMetrics()
        w_time = float(fm_time.horizontalAdvance(time_str))

        painter.setFont(font_date)
        fm_date = painter.fontMetrics()
        w_date = float(fm_date.horizontalAdvance(full_date)) if show_date else 0.0

        show_box = theme.CLOCK_BOX_BG
        time_content_w = max(w_time, w_date)
        time_box_w = (time_content_w + 16.0) if show_box else time_content_w
        time_box_h = 36.0

        add_btn_size = 28.0
        margin_x = 15.0
        gap_elements = 10.0
        capsule_w = 184.0

        # A media row beside the timer is taller, so that row centres on the notch height
        media_shares_row = self.media_timer_combined()
        if (self.timer_in_notch or media_shares_row) and not self._block_owns_area_below_row():
            top_cy = h / 2.0
        elif h >= 54.0:
            top_cy = 32.0 if h >= 75.0 else 28.0
        else:
            top_cy = h / 2.0

        # -------------------------------------------------------------
        # REMINDER DUE ALERT MODE
        # -------------------------------------------------------------
        if getattr(self, "active_reminder_alert", None) is not None:
            # 1. Left Cover Box with Bell Icon
            margin_left = 18.0
            cover_size = 58.0
            cover_y = (h - cover_size) / 2.0
            cover_rect = QRectF(margin_left, cover_y, cover_size, cover_size)

            # Draw cover container with stylish rounded corners
            cover_bg = QColor(theme.ACCENT_COLOR)
            cover_bg.setAlpha(int(36 * opacity))
            cover_border = QColor(theme.ACCENT_COLOR)
            cover_border.setAlpha(int(70 * opacity))
            painter.setBrush(QBrush(cover_bg))
            painter.setPen(QPen(cover_border, 1.0))
            painter.drawRoundedRect(cover_rect, 14.0, 14.0)

            # Render bell SVG inside cover box
            bell_svg = REMINDER_ALERT_BELL_SVG.replace("COLOR_PLACEHOLDER", accent_color.name())
            r_bell = QSvgRenderer(QByteArray(bell_svg.encode("utf-8")))
            bell_icon_size = 30.0
            bell_icon_rect = QRectF(
                cover_rect.x() + (cover_size - bell_icon_size) / 2.0,
                cover_rect.y() + (cover_size - bell_icon_size) / 2.0,
                bell_icon_size,
                bell_icon_size
            )
            r_bell.render(painter, bell_icon_rect)

            # 2. Content area (between cover box and the right-side button column)
            btn_h = 26.0
            btn_w = 84.0
            btn_gap = 8.0
            btn_x = w - 18.0 - btn_w
            stack_h = btn_h * 2 + btn_gap
            btn_y_top = (h - stack_h) / 2.0

            content_x = margin_left + cover_size + 14.0
            content_w = max(100.0, btn_x - 14.0 - content_x)

            # Top: Time
            hr = self.active_reminder_alert.get("hour", 0)
            mi = self.active_reminder_alert.get("minute", 0)
            date_disp = self.active_reminder_alert.get("date_display", "Today")
            use_24h_cfg = config.load_use_24h(True)
            if use_24h_cfg:
                t_str = f"{hr:02d}:{mi:02d}"
            else:
                period = "AM" if hr < 12 else "PM"
                h12 = hr % 12 or 12
                t_str = f"{h12}:{mi:02d} {period}"
            disp_time = f"{date_disp} • {t_str}"

            time_rect = QRectF(content_x, cover_y + 1.0, content_w, 15.0)
            font_rem_time = QFont(font_family, 9, QFont.Weight.Bold)
            font_rem_time.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 0.4)
            painter.setFont(font_rem_time)
            time_col = QColor(theme.ACCENT_COLOR)
            time_col.setAlphaF(opacity)
            painter.setPen(time_col)
            painter.drawText(time_rect, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, disp_time)

            # Middle: Reminder TITLE
            title_text = self.active_reminder_alert.get("title", "Reminder").strip()
            title_rect = QRectF(content_x, cover_y + 17.0, content_w, 20.0)
            font_rem_title = QFont(font_family, 12, QFont.Weight.Bold)
            painter.setFont(font_rem_title)
            fm_rem_title = painter.fontMetrics()
            elided_title = fm_rem_title.elidedText(title_text, Qt.TextElideMode.ElideRight, int(content_w))
            title_col = QColor("#FFFFFF")
            title_col.setAlphaF(opacity)
            painter.setPen(title_col)
            painter.drawText(title_rect, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, elided_title)

            # Right column: stacked action buttons, [ Snooze ] above [ Done ]
            # Button 1: Snooze (top)
            snooze_rect = QRectF(btn_x, btn_y_top, btn_w, btn_h)
            self.reminder_snooze_rect = QRect(int(snooze_rect.x()), int(snooze_rect.y()), int(btn_w), int(btn_h))
            snz_hover = getattr(self, "hover_reminder_snooze", False)
            snz_bg = QColor(255, 179, 0, int((55 if snz_hover else 26) * opacity))
            snz_border = QColor(255, 179, 0, int((90 if snz_hover else 50) * opacity))
            painter.setBrush(QBrush(snz_bg))
            painter.setPen(QPen(snz_border, 1.0))
            painter.drawRoundedRect(snooze_rect, 8.0, 8.0)

            font_btn = QFont(font_family, 9, QFont.Weight.DemiBold)
            painter.setFont(font_btn)
            snz_text_col = QColor("#FFD54F" if snz_hover else "#FFB300")
            snz_text_col.setAlphaF(opacity)
            painter.setPen(snz_text_col)
            painter.drawText(snooze_rect, Qt.AlignmentFlag.AlignCenter, "Snooze")

            # Button 2: Done (below)
            done_rect = QRectF(btn_x, btn_y_top + btn_h + btn_gap, btn_w, btn_h)
            self.reminder_done_rect = QRect(int(done_rect.x()), int(done_rect.y()), int(btn_w), int(btn_h))
            done_hover = getattr(self, "hover_reminder_done", False)
            done_bg = QColor("#34C759").lighter(115) if done_hover else QColor("#30D158")
            done_bg.setAlphaF(opacity)
            painter.setBrush(QBrush(done_bg))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawRoundedRect(done_rect, 8.0, 8.0)

            font_done = QFont(font_family, 9, QFont.Weight.Bold)
            painter.setFont(font_done)
            done_text_col = QColor("#FFFFFF")
            done_text_col.setAlphaF(opacity)
            painter.setPen(done_text_col)
            painter.drawText(done_rect, Qt.AlignmentFlag.AlignCenter, "Done")

            self.reminder_dismiss_rect = QRect()
            self.hover_reminder_dismiss = False

            # Clear normal mode rects
            self.time_box_rect = QRect()
            self.task_card_rect = QRect()
            self.task_cb_rect = QRect()
            self.task_play_rect = QRect()
            self.add_btn_rect = QRect()
            self.sub_task_rect = QRect()
            self.sub_note_rect = QRect()
            self.sub_reminder_rect = QRect()
            self.add_toggle_rect = QRect()
            return

        # -------------------------------------------------------------
        # SOFTWARE UPDATE ALERT MODE
        # -------------------------------------------------------------
        if getattr(self, "active_update_alert", None) is not None:
            status = getattr(self, "update_alert_status", "available")

            # 1. Left Cover Box with Download Icon
            margin_left = 18.0
            cover_size = 58.0
            cover_y = (h - cover_size) / 2.0
            cover_rect = QRectF(margin_left, cover_y, cover_size, cover_size)

            cover_bg = QColor(theme.ACCENT_COLOR)
            cover_bg.setAlpha(int(36 * opacity))
            cover_border = QColor(theme.ACCENT_COLOR)
            cover_border.setAlpha(int(70 * opacity))
            painter.setBrush(QBrush(cover_bg))
            painter.setPen(QPen(cover_border, 1.0))
            painter.drawRoundedRect(cover_rect, 14.0, 14.0)

            dl_svg = UPDATE_ALERT_DOWNLOAD_SVG.replace("COLOR_PLACEHOLDER", accent_color.name())
            r_dl = QSvgRenderer(QByteArray(dl_svg.encode("utf-8")))
            dl_icon_size = 30.0
            dl_icon_rect = QRectF(
                cover_rect.x() + (cover_size - dl_icon_size) / 2.0,
                cover_rect.y() + (cover_size - dl_icon_size) / 2.0,
                dl_icon_size,
                dl_icon_size
            )
            r_dl.render(painter, dl_icon_rect)

            # 2. Content area (between cover box and the right-side button column)
            btn_h = 26.0
            btn_w = 92.0
            btn_gap = 8.0
            btn_x = w - 18.0 - btn_w
            stack_h = btn_h * 2 + btn_gap
            btn_y_top = (h - stack_h) / 2.0

            content_x = margin_left + cover_size + 14.0
            content_w = max(100.0, btn_x - 14.0 - content_x)

            # Top: status line
            status_text = {
                "available": "UPDATE AVAILABLE",
                "downloading": "DOWNLOADING…",
                "ready": "READY TO INSTALL",
                "failed": "UPDATE FAILED",
            }.get(status, "UPDATE AVAILABLE")
            # The three lines sit as one block, centred inside the cover box
            block_top = cover_y + (cover_size - 50.0) / 2.0
            status_rect = QRectF(content_x, block_top, content_w, 15.0)
            font_upd_status = QFont(font_family, 9, QFont.Weight.Bold)
            font_upd_status.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 0.4)
            painter.setFont(font_upd_status)
            status_col = QColor("#FF453A") if status == "failed" else QColor(theme.ACCENT_COLOR)
            status_col.setAlphaF(opacity)
            painter.setPen(status_col)
            painter.drawText(status_rect, Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignVCenter, status_text)

            # Middle: release title
            version_text = str(getattr(self.active_update_alert, "version", "") or "").strip()
            title_text = f"Ticky {version_text}".strip() or "Ticky update"
            title_rect = QRectF(content_x, block_top + 16.0, content_w, 20.0)
            font_upd_title = QFont(font_family, 12, QFont.Weight.Bold)
            painter.setFont(font_upd_title)
            elided_title = painter.fontMetrics().elidedText(title_text, Qt.TextElideMode.ElideRight, int(content_w))
            title_col = QColor("#FFFFFF")
            title_col.setAlphaF(opacity)
            painter.setPen(title_col)
            painter.drawText(title_rect, Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignVCenter, elided_title)

            # Bottom: what's happening detail
            detail_text = getattr(self, "update_alert_detail", "") or ""
            detail_rect = QRectF(content_x, block_top + 36.0, content_w, 14.0)
            font_upd_detail = QFont(font_family, 9)
            painter.setFont(font_upd_detail)
            elided_detail = painter.fontMetrics().elidedText(detail_text, Qt.TextElideMode.ElideRight, int(content_w))
            detail_col = QColor("#FFFFFF")
            detail_col.setAlphaF(opacity * 0.55)
            painter.setPen(detail_col)
            painter.drawText(detail_rect, Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignVCenter, elided_detail)

            # Right column: stacked action buttons, [ primary ] above [ secondary ]
            primary_label = {"failed": "Retry", "downloading": "Downloading…"}.get(status, "Update now")
            secondary_label = "Hide" if status == "downloading" else "Remind later"
            primary_live = status in ("available", "failed")

            now_rect = QRectF(btn_x, btn_y_top, btn_w, btn_h)
            now_hover = getattr(self, "hover_update_now", False) and primary_live
            if primary_live:
                self.update_now_rect = QRect(int(btn_x), int(btn_y_top), int(btn_w), int(btn_h))
                now_bg = QColor(accent_color).lighter(118 if now_hover else 108)
                now_bg.setAlphaF(opacity)
                painter.setBrush(QBrush(now_bg))
                painter.setPen(Qt.PenStyle.NoPen)
                painter.drawRoundedRect(now_rect, 8.0, 8.0)
                # White disappears on a bright accent (cyan, lime), so pick by perceived luma
                luma = 0.299 * now_bg.red() + 0.587 * now_bg.green() + 0.114 * now_bg.blue()
                now_text_col = QColor("#061019") if luma > 150 else QColor("#FFFFFF")
            else:
                self.update_now_rect = QRect()
                now_bg = QColor(accent_color)
                now_bg.setAlpha(int((26 if now_hover else 18) * opacity))
                now_border = QColor(accent_color)
                now_border.setAlpha(int((50 if now_hover else 36) * opacity))
                painter.setBrush(QBrush(now_bg))
                painter.setPen(QPen(now_border, 1.0))
                painter.drawRoundedRect(now_rect, 8.0, 8.0)
                now_text_col = QColor(theme.ACCENT_COLOR)
            now_text_col.setAlphaF(opacity * (0.75 if not primary_live else 1.0))
            # The fill left NoPen (or the border pen) live; without re-applying it the
            # label is drawn with no stroke and the button reads as an empty slab.
            painter.setPen(now_text_col)
            font_now = QFont(font_family, 9, QFont.Weight.Bold)
            painter.setFont(font_now)
            elided_now = painter.fontMetrics().elidedText(
                primary_label, Qt.TextElideMode.ElideRight, int(btn_w - 12.0))
            painter.drawText(now_rect, Qt.AlignmentFlag.AlignCenter, elided_now)

            later_rect = QRectF(btn_x, btn_y_top + btn_h + btn_gap, btn_w, btn_h)
            self.update_later_rect = QRect(int(btn_x), int(btn_y_top + btn_h + btn_gap), int(btn_w), int(btn_h))
            later_hover = getattr(self, "hover_update_later", False)
            later_bg = QColor("#FFFFFF")
            later_bg.setAlpha(int((44 if later_hover else 22) * opacity))
            later_border = QColor("#FFFFFF")
            later_border.setAlpha(int((80 if later_hover else 46) * opacity))
            painter.setBrush(QBrush(later_bg))
            painter.setPen(QPen(later_border, 1.0))
            painter.drawRoundedRect(later_rect, 8.0, 8.0)
            later_text_col = QColor("#FFFFFF")
            later_text_col.setAlphaF(opacity * (1.0 if later_hover else 0.92))
            painter.setPen(later_text_col)
            painter.setFont(QFont(font_family, 9, QFont.Weight.DemiBold))
            elided_later = painter.fontMetrics().elidedText(
                secondary_label, Qt.TextElideMode.ElideRight, int(btn_w - 12.0))
            painter.drawText(later_rect, Qt.AlignmentFlag.AlignCenter, elided_later)

            # Clear normal mode rects
            self.time_box_rect = QRect()
            self.task_card_rect = QRect()
            self.task_cb_rect = QRect()
            self.task_play_rect = QRect()
            self.add_btn_rect = QRect()
            self.sub_task_rect = QRect()
            self.sub_note_rect = QRect()
            self.sub_reminder_rect = QRect()
            self.add_toggle_rect = QRect()
            return

        # -------------------------------------------------------------
        # TIMER MODE IN NOTCH
        # -------------------------------------------------------------
        if self.timer_in_notch:
            creating_reminder = getattr(self, "is_creating_reminder", False) and getattr(self, "reminders_in_notch", False)
            creating_note = self.is_creating_note
            show_time_box = (not self.timer_is_running) or self.timer_time_peek_active
            if creating_reminder:
                # Clock time must not interfere while the reminder creator is open
                show_time_box = False
            time_draw_w = time_box_w if show_time_box else 0.0

            timer_time_str = self.get_formatted_timer_time()
            painter.setFont(font_time)
            fm_timer = painter.fontMetrics()
            w_timer_text = float(fm_timer.horizontalAdvance(timer_time_str))

            if self.timer_task_title:
                display_task = self.timer_task_title
                painter.setFont(font_task)
                fm_task = painter.fontMetrics()
                max_task_text_w = 180.0
                elided_task = fm_task.elidedText(display_task, Qt.TextElideMode.ElideRight, int(max_task_text_w))
                w_task_text = float(fm_task.horizontalAdvance(elided_task))

                cb_size = 18.0
                cb_gap = 10.0
                play_size = 20.0
                restart_size = 18.0
                card_pad_h = 11.0

                card_w = card_pad_h + cb_size + cb_gap + w_task_text + 8.0 + w_timer_text + 6.0 + restart_size + 6.0 + play_size + card_pad_h
            else:
                play_size = 20.0
                restart_size = 18.0
                card_pad_h = 11.0
                card_w = card_pad_h + play_size + 6.0 + restart_size + 8.0 + w_timer_text + card_pad_h

            card_h = 36.0
            add_w = 0.0 if (creating_reminder or creating_note) else (capsule_w if self.add_expanded else add_btn_size)
            total_content_w = (time_draw_w + gap_elements if show_time_box else 0.0) + card_w + gap_elements + add_w
            media_block_w = self.media_block_width() if media_shares_row else 0.0
            row_w = total_content_w
            if media_shares_row:
                row_w += self.MEDIA_TIMER_GAP + media_block_w
            if creating_reminder or creating_note:
                start_x = margin_x
            else:
                start_x = max(margin_x, (w - row_w) / 2.0)
            if media_shares_row:
                self._media_row_left_x = start_x + total_content_w + self.MEDIA_TIMER_GAP

            # Draw Time + Date Box (if peek is active or timer is paused)
            if show_time_box:
                time_box_x = start_x
                time_box_y = top_cy - (time_box_h / 2.0)
                time_box_rect = QRectF(time_box_x, time_box_y, time_box_w, time_box_h)
                self.time_box_rect = QRect(int(time_box_x), int(time_box_y), int(time_box_w), int(time_box_h))

                if show_box:
                    bg = QColor(theme.SEC_CARD_COLOR)
                    bg.setAlpha(int(152 * opacity))
                    border = QColor(255, 255, 255, int(24 * opacity))
                    painter.setBrush(bg)
                    painter.setPen(QPen(border, 1.0))
                    painter.drawRoundedRect(time_box_rect, 10.0, 10.0)

                inner_time_x = (time_box_x + 8.0) if show_box else time_box_x
                time_text_y = time_box_y + 16.0 if show_date else (top_cy + fm_time.capHeight() / 2.0)

                painter.setFont(font_time)
                time_col = self.clock_time_color(accent_color, opacity, spec)
                painter.setPen(time_col)
                painter.drawText(QPointF(inner_time_x, time_text_y), time_str)

                if show_date:
                    painter.setFont(font_date)
                    date_col = QColor(theme.TEXT_SECONDARY)
                    date_col.setAlphaF(opacity)
                    painter.setPen(date_col)
                    date_text_y = time_box_y + 28.0
                    painter.drawText(QPointF(inner_time_x, date_text_y), full_date)

                next_x = time_box_x + time_box_w + gap_elements
            else:
                self.time_box_rect = QRect()
                next_x = start_x

            # Draw Timer Card
            card_x = next_x
            card_y = top_cy - (card_h / 2.0)
            card_rect = QRectF(card_x, card_y, card_w, card_h)
            self.timer_card_rect = QRect(int(card_x), int(card_y), int(card_w), int(card_h))
            if creating_reminder:
                self.reminder_title_area_x = int(card_x + card_w + gap_elements)

            card_bg = QColor(theme.MAIN_CARD_COLOR)
            card_bg.setAlpha(int(165 * opacity))
            card_border = QColor(theme.BORDER_COLOR)
            card_border.setAlphaF(opacity)
            painter.setBrush(QBrush(card_bg))
            painter.setPen(QPen(card_border, 1.0))
            painter.drawRoundedRect(card_rect, 10.0, 10.0)

            if self.timer_task_title:
                task_color = QColor(get_task_color(self.timer_task_title))

                # Tint border with task_color
                b_base = QColor(theme.BORDER_COLOR)
                r = b_base.red() + int((task_color.red() - b_base.red()) * 0.35)
                g = b_base.green() + int((task_color.green() - b_base.green()) * 0.35)
                b = b_base.blue() + int((task_color.blue() - b_base.blue()) * 0.35)
                card_border = QColor(r, g, b, int(72 * opacity))
                painter.setPen(QPen(card_border, 1.0))
                painter.setBrush(QBrush(card_bg))
                painter.drawRoundedRect(card_rect, 10.0, 10.0)

                # Checkbox [ ]
                cb_x = card_x + card_pad_h
                cb_y = top_cy - (cb_size / 2.0)
                cb_rect = QRectF(cb_x, cb_y, cb_size, cb_size)
                self.task_cb_rect = QRect(int(cb_x - 3), int(cb_y - 3), int(cb_size + 6), int(cb_size + 6))

                if self.task_completed_anim:
                    c_fill = QColor(task_color)
                    c_fill.setAlphaF(opacity)
                    painter.setBrush(QBrush(c_fill))
                    painter.setPen(QPen(c_fill, 1.5))
                    painter.drawRoundedRect(cb_rect, 4.0, 4.0)
                    chk_pen = QColor(255, 255, 255)
                    chk_pen.setAlphaF(opacity)
                    painter.setPen(QPen(chk_pen, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
                    chk = QPainterPath()
                    chk.moveTo(cb_x + 4.2, cb_y + 9.0)
                    chk.lineTo(cb_x + 7.5, cb_y + 13.0)
                    chk.lineTo(cb_x + 13.8, cb_y + 5.2)
                    painter.drawPath(chk)
                else:
                    cb_fill_alpha = int((55 if self.hover_cb else 38) * opacity)
                    cb_fill = QColor(task_color.red(), task_color.green(), task_color.blue(), cb_fill_alpha)
                    cb_border = QColor(task_color)
                    cb_border.setAlphaF(opacity)
                    painter.setBrush(QBrush(cb_fill))
                    painter.setPen(QPen(cb_border, 1.5 if self.hover_cb else 1.3))
                    painter.drawRoundedRect(cb_rect, 4.0, 4.0)

                # Task title text in task_color
                painter.setFont(font_task)
                text_x = cb_x + cb_size + cb_gap
                text_y = top_cy + (fm_task.capHeight() / 2.0)
                t_col = QColor(task_color)
                t_col.setAlphaF(opacity)
                painter.setPen(t_col)
                painter.drawText(QPointF(text_x, text_y), elided_task)

                # Timer display (HH:MM:SS)
                timer_x = text_x + w_task_text + 8.0
                painter.setFont(font_time)
                timer_col = accent_color if self.timer_is_running else QColor(theme.TEXT_PRIMARY)
                timer_col.setAlphaF(opacity)
                painter.setPen(timer_col)
                timer_y = top_cy + (fm_timer.capHeight() / 2.0)
                painter.drawText(QPointF(timer_x, timer_y), timer_time_str)
                self.timer_display_rect = QRect(int(timer_x), int(card_y), int(w_timer_text), int(card_h))

                # Restart Button [↺]
                restart_x = timer_x + w_timer_text + 6.0
                restart_y = top_cy - (restart_size / 2.0)
                restart_rect = QRectF(restart_x, restart_y, restart_size, restart_size)
                self.timer_restart_rect = QRect(int(restart_x - 3), int(restart_y - 3), int(restart_size + 6), int(restart_size + 6))
                r_col = accent_color if self.timer_hover_restart else QColor(theme.TEXT_SECONDARY)
                colored_restart = RESTART_SVG.replace("COLOR_PLACEHOLDER", r_col.name())
                renderer_restart = QSvgRenderer(QByteArray(colored_restart.encode("utf-8")))
                renderer_restart.render(painter, restart_rect)

                # Stop / Play Button [⏹ / ▶]
                play_x = restart_x + restart_size + 6.0
                play_y = top_cy - (play_size / 2.0)
                play_rect = QRectF(play_x, play_y, play_size, play_size)
                self.timer_play_rect = QRect(int(play_x - 3), int(play_y - 3), int(play_size + 6), int(play_size + 6))

                if self.timer_is_running:
                    p_col = QColor("#FF6961") if self.timer_hover_play else QColor("#FF453A")
                    colored_play = TOOLBAR_STOP_SVG.replace("COLOR_PLACEHOLDER", p_col.name())
                else:
                    p_col = accent_color if self.timer_hover_play else QColor(theme.TEXT_PRIMARY)
                    colored_play = PLAY_SVG.replace("COLOR_PLACEHOLDER", p_col.name())
                renderer_play = QSvgRenderer(QByteArray(colored_play.encode("utf-8")))
                renderer_play.render(painter, play_rect)

            else:
                # Standalone Timer Card: [▶/⏹] [↺] HH:MM:SS
                play_x = card_x + card_pad_h
                play_y = top_cy - (play_size / 2.0)
                play_rect = QRectF(play_x, play_y, play_size, play_size)
                self.timer_play_rect = QRect(int(play_x - 3), int(play_y - 3), int(play_size + 6), int(play_size + 6))

                if self.timer_is_running:
                    p_col = QColor("#FF6961") if self.timer_hover_play else QColor("#FF453A")
                    colored_play = TOOLBAR_STOP_SVG.replace("COLOR_PLACEHOLDER", p_col.name())
                else:
                    p_col = accent_color if self.timer_hover_play else QColor(theme.TEXT_PRIMARY)
                    colored_play = PLAY_SVG.replace("COLOR_PLACEHOLDER", p_col.name())
                renderer_play = QSvgRenderer(QByteArray(colored_play.encode("utf-8")))
                renderer_play.render(painter, play_rect)

                # Restart Button [↺]
                restart_x = play_x + play_size + 6.0
                restart_y = top_cy - (restart_size / 2.0)
                restart_rect = QRectF(restart_x, restart_y, restart_size, restart_size)
                self.timer_restart_rect = QRect(int(restart_x - 3), int(restart_y - 3), int(restart_size + 6), int(restart_size + 6))
                r_col = accent_color if self.timer_hover_restart else QColor(theme.TEXT_SECONDARY)
                colored_restart = RESTART_SVG.replace("COLOR_PLACEHOLDER", r_col.name())
                renderer_restart = QSvgRenderer(QByteArray(colored_restart.encode("utf-8")))
                renderer_restart.render(painter, restart_rect)

                # Timer display (HH:MM:SS)
                timer_x = restart_x + restart_size + 8.0
                painter.setFont(font_time)
                timer_col = accent_color if self.timer_is_running else QColor(theme.TEXT_PRIMARY)
                timer_col.setAlphaF(opacity)
                painter.setPen(timer_col)
                timer_y = top_cy + (fm_timer.capHeight() / 2.0)
                painter.drawText(QPointF(timer_x, timer_y), timer_time_str)
                self.timer_display_rect = QRect(int(timer_x), int(card_y), int(w_timer_text), int(card_h))

            if creating_reminder:
                # Reminder creation takes over: timer card sits left, title input
                # on the right (child widget), no add button / capsule / clock box
                self.add_btn_rect = QRect()
                self.add_toggle_rect = QRect()
                self.sub_task_rect = QRect()
                self.sub_note_rect = QRect()
                self.sub_reminder_rect = QRect()
                return

            if creating_note:
                # The note editor owns the area below, so its save/cancel pill
                # replaces the add control instead of sharing the row with it
                self.add_btn_rect = QRect()
                self.add_toggle_rect = QRect()
                self.sub_task_rect = QRect()
                self.sub_note_rect = QRect()
                self.sub_reminder_rect = QRect()
                self.draw_note_action_pill(painter, w, top_cy, opacity)
                return

            # Add Button / Capsule placement directly following the timer card
            add_start_x = card_x + card_w + gap_elements

            if not self.add_expanded:
                self.sub_task_rect = QRect()
                self.sub_note_rect = QRect()
                self.add_toggle_rect = QRect()

                add_btn_y = top_cy - (add_btn_size / 2.0)
                add_btn_rect = QRectF(add_start_x, add_btn_y, add_btn_size, add_btn_size)
                self.add_btn_rect = QRect(int(add_start_x - 2), int(add_btn_y - 2), int(add_btn_size + 4), int(add_btn_size + 4))

                add_bg = QColor(accent_color)
                if self.hover_add_btn:
                    add_bg = add_bg.lighter(115)
                add_bg.setAlphaF(opacity)

                painter.setBrush(QBrush(add_bg))
                painter.setPen(Qt.PenStyle.NoPen)
                painter.drawEllipse(add_btn_rect)

                plus_pen = QColor(255, 255, 255)
                plus_pen.setAlphaF(opacity)
                painter.setPen(QPen(plus_pen, 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
                ac_x = add_start_x + add_btn_size / 2.0
                ac_y = add_btn_y + add_btn_size / 2.0
                p_len = 5.0
                painter.drawLine(QPointF(ac_x - p_len, ac_y), QPointF(ac_x + p_len, ac_y))
                painter.drawLine(QPointF(ac_x, ac_y - p_len), QPointF(ac_x, ac_y + p_len))
            else:
                self.add_btn_rect = QRect()
                capsule_x = add_start_x
                capsule_y = top_cy - 16.0
                capsule_rect = QRectF(capsule_x, capsule_y, capsule_w, 32.0)

                cap_bg = QColor(theme.SEC_CARD_COLOR)
                cap_bg.setAlpha(int(152 * opacity))
                cap_border = QColor(theme.BORDER_COLOR)
                if not cap_border.isValid():
                    cap_border = QColor(255, 255, 255, int(24 * opacity))
                else:
                    cap_border.setAlpha(int(max(24, cap_border.alpha()) * opacity))
                painter.setBrush(QBrush(cap_bg))
                painter.setPen(QPen(cap_border, 1.0))
                painter.drawRoundedRect(capsule_rect, 16.0, 16.0)

                font_sub = QFont()
                font_sub.setFamilies([font_family, "Segoe UI", "Arial", "sans-serif"])
                font_sub.setPointSize(10)
                font_sub.setWeight(QFont.Weight.Bold)
                painter.setFont(font_sub)

                task_btn_rect = QRectF(capsule_x + 3.0, top_cy - 14.0, 40.0, 28.0)
                self.sub_task_rect = QRect(int(task_btn_rect.x()), int(task_btn_rect.y()), int(task_btn_rect.width()), int(task_btn_rect.height()))

                if self.is_creating_task or self.hover_sub_task:
                    h_bg = QColor(theme.HOVER_COLOR)
                    h_bg.setAlphaF(opacity)
                    painter.setBrush(QBrush(h_bg))
                    painter.setPen(Qt.PenStyle.NoPen)
                    painter.drawRoundedRect(task_btn_rect, 14.0, 14.0)
                    t_col = QColor(accent_color)
                else:
                    t_col = QColor(theme.TEXT_SECONDARY)
                t_col.setAlphaF(opacity)
                painter.setPen(t_col)
                painter.drawText(task_btn_rect, Qt.AlignmentFlag.AlignCenter, "Task")

                note_btn_rect = QRectF(capsule_x + 45.0, top_cy - 14.0, 40.0, 28.0)
                self.sub_note_rect = QRect(int(note_btn_rect.x()), int(note_btn_rect.y()), int(note_btn_rect.width()), int(note_btn_rect.height()))

                if self.hover_sub_note:
                    h_bg = QColor(theme.HOVER_COLOR)
                    h_bg.setAlphaF(opacity)
                    painter.setBrush(QBrush(h_bg))
                    painter.setPen(Qt.PenStyle.NoPen)
                    painter.drawRoundedRect(note_btn_rect, 6.0, 6.0)
                    t_col = QColor(accent_color)
                else:
                    t_col = QColor(theme.TEXT_SECONDARY)
                t_col.setAlphaF(opacity)
                painter.setPen(t_col)
                painter.drawText(note_btn_rect, Qt.AlignmentFlag.AlignCenter, "Note")

                reminder_btn_rect = QRectF(capsule_x + 87.0, top_cy - 14.0, 64.0, 28.0)
                self.sub_reminder_rect = QRect(int(reminder_btn_rect.x()), int(reminder_btn_rect.y()), int(reminder_btn_rect.width()), int(reminder_btn_rect.height()))

                if self.hover_sub_reminder:
                    h_bg = QColor(theme.HOVER_COLOR)
                    h_bg.setAlphaF(opacity)
                    painter.setBrush(QBrush(h_bg))
                    painter.setPen(Qt.PenStyle.NoPen)
                    painter.drawRoundedRect(reminder_btn_rect, 6.0, 6.0)
                    t_col = QColor(accent_color)
                else:
                    t_col = QColor(theme.TEXT_SECONDARY)
                t_col.setAlphaF(opacity)
                painter.setPen(t_col)
                painter.drawText(reminder_btn_rect, Qt.AlignmentFlag.AlignCenter, "Reminder")

                toggle_x = capsule_x + 153.0
                toggle_y = top_cy - 14.0
                toggle_size = 28.0
                toggle_rect = QRectF(toggle_x, toggle_y, toggle_size, toggle_size)
                self.add_toggle_rect = QRect(int(toggle_x), int(toggle_y), int(toggle_size), int(toggle_size))

                tog_bg = QColor(accent_color)
                if self.hover_add_btn:
                    tog_bg = tog_bg.lighter(115)
                tog_bg.setAlphaF(opacity)
                painter.setBrush(QBrush(tog_bg))
                painter.setPen(Qt.PenStyle.NoPen)
                painter.drawEllipse(toggle_rect)

                angle = self._add_expand_progress * 135.0
                painter.save()
                painter.translate(toggle_rect.center())
                painter.rotate(angle)
                plus_pen = QColor(255, 255, 255)
                plus_pen.setAlphaF(opacity)
                painter.setPen(QPen(plus_pen, 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
                painter.drawLine(QPointF(-5.0, 0.0), QPointF(5.0, 0.0))
                painter.drawLine(QPointF(0.0, -5.0), QPointF(0.0, 5.0))
                painter.restore()

        # -------------------------------------------------------------
        # NORMAL MODE (Non-Timer)
        # -------------------------------------------------------------
        else:
            if getattr(self, "reminders_in_notch", False) and getattr(self, "is_creating_reminder", False):
                time_box_x = margin_x
                time_box_y = top_cy - (time_box_h / 2.0)
                time_box_rect = QRectF(time_box_x, time_box_y, time_box_w, time_box_h)
                self.time_box_rect = QRect(int(time_box_x), int(time_box_y), int(time_box_w), int(time_box_h))

                if show_box:
                    bg = QColor(theme.SEC_CARD_COLOR)
                    if getattr(self, "hover_time_box", False):
                        bg = bg.lighter(130)
                        bg.setAlpha(int(200 * opacity))
                        border = QColor(accent_color)
                        border.setAlpha(int(160 * opacity))
                    else:
                        bg.setAlpha(int(152 * opacity))
                        border = QColor(theme.BORDER_COLOR)
                        if not border.isValid():
                            border = QColor(255, 255, 255, int(24 * opacity))
                        else:
                            border.setAlpha(int(max(24, border.alpha()) * opacity))
                    painter.setBrush(bg)
                    painter.setPen(QPen(border, 1.0))
                    painter.drawRoundedRect(time_box_rect, 10.0, 10.0)

                inner_time_x = (time_box_x + 8.0) if show_box else time_box_x
                time_text_y = time_box_y + 16.0 if show_date else (top_cy + fm_time.capHeight() / 2.0)

                painter.setFont(font_time)
                time_col = self.clock_time_color(accent_color, opacity, spec)
                painter.setPen(time_col)
                painter.drawText(QPointF(inner_time_x, time_text_y), time_str)

                if show_date:
                    painter.setFont(font_date)
                    date_col = QColor(theme.TEXT_SECONDARY)
                    date_col.setAlphaF(opacity)
                    painter.setPen(date_col)
                    date_text_y = time_box_y + 28.0
                    painter.drawText(QPointF(inner_time_x, date_text_y), full_date)

                self.task_card_rect = QRect()
                self.task_cb_rect = QRect()
                self.task_play_rect = QRect()
                self.add_btn_rect = QRect()
                self.sub_task_rect = QRect()
                self.sub_note_rect = QRect()
                self.add_toggle_rect = QRect()
                return

            if self.is_creating_note:
                # -------------------------------------------------------------
                # Notepad Header (Action buttons above text)
                # -------------------------------------------------------------
                time_box_x = margin_x
                time_box_y = top_cy - (time_box_h / 2.0)
                time_box_rect = QRectF(time_box_x, time_box_y, time_box_w, time_box_h)
                self.time_box_rect = QRect(int(time_box_x), int(time_box_y), int(time_box_w), int(time_box_h))

                if show_box:
                    bg = QColor(theme.SEC_CARD_COLOR)
                    if getattr(self, "hover_time_box", False):
                        bg = bg.lighter(130)
                        bg.setAlpha(int(200 * opacity))
                        border = QColor(accent_color)
                        border.setAlpha(int(160 * opacity))
                    else:
                        bg.setAlpha(int(152 * opacity))
                        border = QColor(theme.BORDER_COLOR)
                        if not border.isValid():
                            border = QColor(255, 255, 255, int(24 * opacity))
                        else:
                            border.setAlpha(int(max(24, border.alpha()) * opacity))
                    painter.setBrush(bg)
                    painter.setPen(QPen(border, 1.0))
                    painter.drawRoundedRect(time_box_rect, 10.0, 10.0)

                inner_time_x = (time_box_x + 8.0) if show_box else time_box_x
                time_text_y = time_box_y + 16.0 if show_date else (top_cy + fm_time.capHeight() / 2.0)

                painter.setFont(font_time)
                time_col = self.clock_time_color(accent_color, opacity, spec)
                painter.setPen(time_col)
                painter.drawText(QPointF(inner_time_x, time_text_y), time_str)

                if show_date:
                    painter.setFont(font_date)
                    date_col = QColor(theme.TEXT_SECONDARY)
                    date_col.setAlphaF(opacity)
                    painter.setPen(date_col)
                    date_text_y = time_box_y + 28.0
                    painter.drawText(QPointF(inner_time_x, date_text_y), full_date)

                # Clear unrelated interactive rects
                self.task_card_rect = QRect()
                self.task_cb_rect = QRect()
                self.task_play_rect = QRect()
                self.add_btn_rect = QRect()
                self.sub_task_rect = QRect()
                self.sub_note_rect = QRect()
                self.add_toggle_rect = QRect()

                self.draw_note_action_pill(painter, w, top_cy, opacity)
                return

            if getattr(self, "notch_page", 0) == 0:
                has_task = bool(self.current_random_task)
                dash_active = self._dashboard_page_active()
                dash_box_pad_x = 5.0
                dash_icon_gap = 4.0
                dash_box_w = (dash_box_pad_x * 2.0) + (add_btn_size * 5.0) + (dash_icon_gap * 4.0)
                dash_box_h = time_box_h
                dash_left_w = (dash_box_w + gap_elements) if dash_active else 0.0
                dash_right_w = 0.0

                if has_task:
                    display_task = self.current_random_task
                    painter.setFont(font_task)
                    fm_task = painter.fontMetrics()
                    max_task_text_w = 148.0 if dash_active else 220.0
                    elided_task = fm_task.elidedText(display_task, Qt.TextElideMode.ElideRight, int(max_task_text_w))
                    w_task_text = float(fm_task.horizontalAdvance(elided_task))

                    cb_size = 18.0
                    cb_gap = 10.0
                    play_size = 20.0
                    play_gap = 10.0
                    card_pad_h = 11.0

                    task_card_w = card_pad_h + cb_size + cb_gap + w_task_text + play_gap + play_size + card_pad_h
                    task_card_h = 36.0
                    total_content_w_normal = dash_left_w + time_box_w + gap_elements + task_card_w + gap_elements + add_btn_size + dash_right_w
                else:
                    task_card_w = 0.0
                    task_card_h = 36.0
                    total_content_w_normal = dash_left_w + time_box_w + gap_elements + add_btn_size + dash_right_w

                total_content_w_add = dash_left_w + time_box_w + 14.0 + capsule_w
                p = self._add_expand_progress
                curr_total_content_w = (1.0 - p) * total_content_w_normal + p * total_content_w_add

                start_x = max(margin_x, (w - curr_total_content_w) / 2.0)

                # -------------------------------------------------------------
                # 0. Bounded Quick-Actions Box (Game, Brightness, Bucket, Capture, Drop) left of Time
                # -------------------------------------------------------------
                if dash_active and p < 0.99:
                    dash_box_opacity = opacity * max(0.0, 1.0 - p * 1.5)
                    dash_box_x = start_x
                    dash_box_y = top_cy - (dash_box_h / 2.0)
                    dash_box_rect = QRectF(dash_box_x, dash_box_y, dash_box_w, dash_box_h)

                    d_bg = QColor(theme.SEC_CARD_COLOR)
                    d_bg.setAlpha(int(152 * dash_box_opacity))
                    d_border = QColor(theme.BORDER_COLOR)
                    if not d_border.isValid():
                        d_border = QColor(255, 255, 255, int(24 * dash_box_opacity))
                    else:
                        d_border.setAlpha(int(max(24, d_border.alpha()) * dash_box_opacity))
                    painter.setBrush(QBrush(d_bg))
                    painter.setPen(QPen(d_border, 1.0))
                    painter.drawRoundedRect(dash_box_rect, 10.0, 10.0)

                    step_x = add_btn_size + dash_icon_gap
                    btn_y = top_cy - (add_btn_size / 2.0)

                    game_x = dash_box_x + dash_box_pad_x
                    bright_x = game_x + step_x
                    bucket_x = bright_x + step_x
                    capture_x = bucket_x + step_x
                    drop_x = capture_x + step_x

                    if not self.add_expanded:
                        self.game_btn_rect = QRect(int(game_x - 2), int(btn_y - 2), int(add_btn_size + 4), int(add_btn_size + 4))
                        self.brightness_btn_rect = QRect(int(bright_x - 2), int(btn_y - 2), int(add_btn_size + 4), int(add_btn_size + 4))
                        self.bucket_btn_rect = QRect(int(bucket_x - 2), int(btn_y - 2), int(add_btn_size + 4), int(add_btn_size + 4))
                        self.capture_btn_rect = QRect(int(capture_x - 2), int(btn_y - 2), int(add_btn_size + 4), int(add_btn_size + 4))
                        self.drop_btn_rect = QRect(int(drop_x - 2), int(btn_y - 2), int(add_btn_size + 4), int(add_btn_size + 4))

                    game_active_flag = bool(getattr(self, "gaming_mode_active", False) or getattr(self, "gaming_mode_manual", False))
                    self._draw_header_circle_icon(
                        painter, game_x, btn_y, add_btn_size,
                        GAME_MODE_SVG, self.hover_game_btn, game_active_flag,
                        dash_box_opacity, accent_color,
                    )
                    self._draw_header_circle_icon(
                        painter, bright_x, btn_y, add_btn_size,
                        BRIGHTNESS_SVG, self.hover_brightness_btn, getattr(self, "brightness_in_notch", False),
                        dash_box_opacity, accent_color,
                    )
                    self._draw_header_circle_icon(
                        painter, bucket_x, btn_y, add_btn_size,
                        BUCKET_SVG, self.hover_bucket_btn, False,
                        dash_box_opacity, accent_color,
                    )
                    try:
                        if len(bucket_service.load_items()) > 0:
                            dot_r = 5.0
                            dot_rect = QRectF(bucket_x + add_btn_size - dot_r - 1.0, btn_y + 1.0, dot_r, dot_r)
                            painter.setBrush(QBrush(QColor(accent_color)))
                            painter.setPen(Qt.PenStyle.NoPen)
                            painter.drawEllipse(dot_rect)
                    except Exception:
                        pass

                    self._draw_header_circle_icon(
                        painter, capture_x, btn_y, add_btn_size,
                        SCREEN_CAPTURE_SVG, self.hover_capture_btn, False,
                        dash_box_opacity, accent_color,
                    )
                    self._draw_header_circle_icon(
                        painter, drop_x, btn_y, add_btn_size,
                        TICKY_DROP_SVG, self.hover_drop_btn, False,
                        dash_box_opacity, accent_color,
                    )

                # -------------------------------------------------------------
                # 1. Time + Date Block
                # -------------------------------------------------------------
                time_box_x = start_x + dash_left_w
                time_box_y = top_cy - (time_box_h / 2.0)
                time_box_rect = QRectF(time_box_x, time_box_y, time_box_w, time_box_h)
                self.time_box_rect = QRect(int(time_box_x), int(time_box_y), int(time_box_w), int(time_box_h))

                if show_box:
                    bg = QColor(theme.SEC_CARD_COLOR)
                    if getattr(self, "hover_time_box", False):
                        bg = bg.lighter(130)
                        bg.setAlpha(int(200 * opacity))
                        border = QColor(accent_color)
                        border.setAlpha(int(160 * opacity))
                    else:
                        bg.setAlpha(int(152 * opacity))
                        border = QColor(theme.BORDER_COLOR)
                        if not border.isValid():
                            border = QColor(255, 255, 255, int(24 * opacity))
                        else:
                            border.setAlpha(int(max(24, border.alpha()) * opacity))
                    painter.setBrush(bg)
                    painter.setPen(QPen(border, 1.0))
                    painter.drawRoundedRect(time_box_rect, 10.0, 10.0)

                inner_time_x = (time_box_x + 8.0) if show_box else time_box_x
                time_text_y = time_box_y + 16.0 if show_date else (top_cy + fm_time.capHeight() / 2.0)

                painter.setFont(font_time)
                time_col = self.clock_time_color(accent_color, opacity, spec)
                painter.setPen(time_col)
                painter.drawText(QPointF(inner_time_x, time_text_y), time_str)

                if show_date:
                    painter.setFont(font_date)
                    date_col = QColor(theme.TEXT_SECONDARY)
                    date_col.setAlphaF(opacity)
                    painter.setPen(date_col)
                    date_text_y = time_box_y + 28.0
                    painter.drawText(QPointF(inner_time_x, date_text_y), full_date)

                # -------------------------------------------------------------
                # 2. Normal Mode: Task Card + Circular Add Button (fading out when expanding add)
                # -------------------------------------------------------------
                if p < 0.99:
                    norm_opacity = opacity * max(0.0, 1.0 - p * 1.5)

                    if has_task:
                        # Task Card
                        task_card_x = time_box_x + time_box_w + gap_elements
                        task_card_y = top_cy - (task_card_h / 2.0)
                        task_card_rect = QRectF(task_card_x, task_card_y, task_card_w, task_card_h)
                        if not self.add_expanded:
                            self.task_card_rect = QRect(int(task_card_x), int(task_card_y), int(task_card_w), int(task_card_h))

                        task_color = QColor(get_task_color(display_task))

                        # Card container background & border (with attention-grabbing task color effect)
                        card_bg = QColor(theme.MAIN_CARD_COLOR)
                        card_bg.setAlpha(int((185 if self.hover_card else 145) * norm_opacity))

                        b_base = QColor(theme.BORDER_COLOR)
                        blend_factor = 0.50 if self.hover_card else 0.35
                        r = b_base.red() + int((task_color.red() - b_base.red()) * blend_factor)
                        g = b_base.green() + int((task_color.green() - b_base.green()) * blend_factor)
                        b = b_base.blue() + int((task_color.blue() - b_base.blue()) * blend_factor)
                        card_border = QColor(r, g, b, int((95 if self.hover_card else 72) * norm_opacity))

                        painter.setBrush(QBrush(card_bg))
                        painter.setPen(QPen(card_border, 1.0))
                        painter.drawRoundedRect(task_card_rect, 10.0, 10.0)

                        # Checkbox [ ] inside card
                        cb_x = task_card_x + card_pad_h
                        cb_y = top_cy - (cb_size / 2.0)
                        cb_rect = QRectF(cb_x, cb_y, cb_size, cb_size)
                        if not self.add_expanded:
                            self.task_cb_rect = QRect(int(cb_x - 3), int(cb_y - 3), int(cb_size + 6), int(cb_size + 6))

                        if self.task_completed_anim:
                            c_fill = QColor(task_color)
                            c_fill.setAlphaF(norm_opacity)
                            painter.setBrush(QBrush(c_fill))
                            painter.setPen(QPen(c_fill, 1.5))
                            painter.drawRoundedRect(cb_rect, 4.0, 4.0)

                            chk_pen = QColor(255, 255, 255)
                            chk_pen.setAlphaF(norm_opacity)
                            painter.setPen(QPen(chk_pen, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
                            chk = QPainterPath()
                            chk.moveTo(cb_x + 4.2, cb_y + 9.0)
                            chk.lineTo(cb_x + 7.5, cb_y + 13.0)
                            chk.lineTo(cb_x + 13.8, cb_y + 5.2)
                            painter.drawPath(chk)
                        else:
                            cb_fill_alpha = int((55 if (self.hover_cb or self.hover_card) else 38) * norm_opacity)
                            cb_fill = QColor(task_color.red(), task_color.green(), task_color.blue(), cb_fill_alpha)
                            cb_border = QColor(task_color)
                            cb_border.setAlphaF(norm_opacity)
                            painter.setBrush(QBrush(cb_fill))
                            painter.setPen(QPen(cb_border, 1.5 if (self.hover_cb or self.hover_card) else 1.3))
                            painter.drawRoundedRect(cb_rect, 4.0, 4.0)

                        # Task text (in task_color to grab attention!)
                        painter.setFont(font_task)
                        text_x = cb_x + cb_size + cb_gap
                        text_y = top_cy + (fm_task.capHeight() / 2.0)

                        t_col = QColor(task_color)
                        t_col.setAlphaF(norm_opacity)
                        painter.setPen(t_col)
                        painter.drawText(QPointF(text_x, text_y), elided_task)

                        # Start Task (Play / Focus) Button
                        play_x = text_x + w_task_text + play_gap
                        play_y = top_cy - (play_size / 2.0)
                        play_rect = QRectF(play_x, play_y, play_size, play_size)
                        if not self.add_expanded:
                            self.task_play_rect = QRect(int(play_x - 3), int(play_y - 3), int(play_size + 6), int(play_size + 6))

                        if self.is_active_focus:
                            svg_template = STOP_SVG
                            svg_color = QColor("#FF453A") if not self.hover_play else QColor("#FF6961")
                        else:
                            svg_template = FOCUS_SVG
                            svg_color = task_color if self.hover_play else QColor(task_color.red(), task_color.green(), task_color.blue(), 180)

                        colored_svg = svg_template.replace("COLOR_PLACEHOLDER", svg_color.name())
                        renderer = QSvgRenderer(QByteArray(colored_svg.encode("utf-8")))
                        renderer.render(painter, play_rect)

                        add_btn_x = task_card_x + task_card_w + gap_elements
                    else:
                        self.task_card_rect = QRect()
                        self.task_cb_rect = QRect()
                        self.task_play_rect = QRect()
                        add_btn_x = time_box_x + time_box_w + gap_elements

                    # Circular Add Button (when not expanded)
                    add_btn_y = top_cy - (add_btn_size / 2.0)
                    add_btn_rect = QRectF(add_btn_x, add_btn_y, add_btn_size, add_btn_size)
                    if not self.add_expanded:
                        self.add_btn_rect = QRect(int(add_btn_x - 2), int(add_btn_y - 2), int(add_btn_size + 4), int(add_btn_size + 4))

                    add_bg = QColor(accent_color)
                    if self.hover_add_btn:
                        add_bg = add_bg.lighter(115)
                    add_bg.setAlphaF(norm_opacity)

                    painter.setBrush(QBrush(add_bg))
                    painter.setPen(Qt.PenStyle.NoPen)
                    painter.drawEllipse(add_btn_rect)

                    # White Plus '+' inside circular button
                    plus_pen = QColor(255, 255, 255)
                    plus_pen.setAlphaF(norm_opacity)
                    painter.setPen(QPen(plus_pen, 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
                    ac_x = add_btn_x + add_btn_size / 2.0
                    ac_y = add_btn_y + add_btn_size / 2.0
                    p_len = 5.0
                    painter.drawLine(QPointF(ac_x - p_len, ac_y), QPointF(ac_x + p_len, ac_y))
                    painter.drawLine(QPointF(ac_x, ac_y - p_len), QPointF(ac_x, ac_y + p_len))
                else:
                    self.task_card_rect = QRect()
                    self.task_cb_rect = QRect()
                    self.task_play_rect = QRect()

                # -------------------------------------------------------------
                # 3. Add Expanded Mode: Capsule [Task] [Note] [x]
                # -------------------------------------------------------------
                if p > 0.01:
                    add_opacity = opacity * min(1.0, p * 1.5)
                    capsule_x = time_box_x + time_box_w + 14.0
                    capsule_y = top_cy - 16.0
                    capsule_rect = QRectF(capsule_x, capsule_y, capsule_w, 32.0)

                    # Capsule glassy background & border
                    cap_bg = QColor(theme.SEC_CARD_COLOR)
                    cap_bg.setAlpha(int(152 * add_opacity))
                    cap_border = QColor(theme.BORDER_COLOR)
                    if not cap_border.isValid():
                        cap_border = QColor(255, 255, 255, int(24 * add_opacity))
                    else:
                        cap_border.setAlpha(int(max(24, cap_border.alpha()) * add_opacity))
                    painter.setBrush(QBrush(cap_bg))
                    painter.setPen(QPen(cap_border, 1.0))
                    painter.drawRoundedRect(capsule_rect, 16.0, 16.0)

                    font_sub = QFont()
                    font_sub.setFamilies([font_family, "Segoe UI", "Arial", "sans-serif"])
                    font_sub.setPointSize(10)
                    font_sub.setWeight(QFont.Weight.Bold)
                    painter.setFont(font_sub)

                    # [Task] Sub-Button
                    task_btn_rect = QRectF(capsule_x + 3.0, top_cy - 14.0, 40.0, 28.0)
                    if self.add_expanded:
                        self.sub_task_rect = QRect(int(task_btn_rect.x()), int(task_btn_rect.y()), int(task_btn_rect.width()), int(task_btn_rect.height()))

                    if self.is_creating_task or self.hover_sub_task:
                        h_bg = QColor(theme.HOVER_COLOR)
                        h_bg.setAlphaF(add_opacity)
                        painter.setBrush(QBrush(h_bg))
                        painter.setPen(Qt.PenStyle.NoPen)
                        painter.drawRoundedRect(task_btn_rect, 14.0, 14.0)
                        t_col = QColor(accent_color)
                    else:
                        t_col = QColor(theme.TEXT_SECONDARY)
                    t_col.setAlphaF(add_opacity)
                    painter.setPen(t_col)
                    painter.drawText(task_btn_rect, Qt.AlignmentFlag.AlignCenter, "Task")

                    # [Note] Sub-Button
                    note_btn_rect = QRectF(capsule_x + 45.0, top_cy - 14.0, 40.0, 28.0)
                    if self.add_expanded:
                        self.sub_note_rect = QRect(int(note_btn_rect.x()), int(note_btn_rect.y()), int(note_btn_rect.width()), int(note_btn_rect.height()))

                    if self.hover_sub_note:
                        h_bg = QColor(theme.HOVER_COLOR)
                        h_bg.setAlphaF(add_opacity)
                        painter.setBrush(QBrush(h_bg))
                        painter.setPen(Qt.PenStyle.NoPen)
                        painter.drawRoundedRect(note_btn_rect, 6.0, 6.0)
                        t_col = QColor(accent_color)
                    else:
                        t_col = QColor(theme.TEXT_SECONDARY)
                    t_col.setAlphaF(add_opacity)
                    painter.setPen(t_col)
                    painter.drawText(note_btn_rect, Qt.AlignmentFlag.AlignCenter, "Note")

                    # [Reminder] Sub-Button
                    reminder_btn_rect = QRectF(capsule_x + 87.0, top_cy - 14.0, 64.0, 28.0)
                    if self.add_expanded:
                        self.sub_reminder_rect = QRect(int(reminder_btn_rect.x()), int(reminder_btn_rect.y()), int(reminder_btn_rect.width()), int(reminder_btn_rect.height()))

                    if self.hover_sub_reminder:
                        h_bg = QColor(theme.HOVER_COLOR)
                        h_bg.setAlphaF(add_opacity)
                        painter.setBrush(QBrush(h_bg))
                        painter.setPen(Qt.PenStyle.NoPen)
                        painter.drawRoundedRect(reminder_btn_rect, 6.0, 6.0)
                        t_col = QColor(accent_color)
                    else:
                        t_col = QColor(theme.TEXT_SECONDARY)
                    t_col.setAlphaF(add_opacity)
                    painter.setPen(t_col)
                    painter.drawText(reminder_btn_rect, Qt.AlignmentFlag.AlignCenter, "Reminder")

                    # Toggle / Close [x] Button (rotates from + to x by 135 deg)
                    toggle_x = capsule_x + 153.0
                    toggle_y = top_cy - 14.0
                    toggle_size = 28.0
                    toggle_rect = QRectF(toggle_x, toggle_y, toggle_size, toggle_size)
                    if self.add_expanded:
                        self.add_toggle_rect = QRect(int(toggle_x), int(toggle_y), int(toggle_size), int(toggle_size))
                        self.add_btn_rect = self.add_toggle_rect

                    tog_bg = QColor(accent_color)
                    if self.hover_add_btn:
                        tog_bg = tog_bg.lighter(115)
                    tog_bg.setAlphaF(add_opacity)
                    painter.setBrush(QBrush(tog_bg))
                    painter.setPen(Qt.PenStyle.NoPen)
                    painter.drawEllipse(toggle_rect)

                    angle = p * 135.0
                    painter.save()
                    painter.translate(toggle_rect.center())
                    painter.rotate(angle)
                    plus_pen = QColor(255, 255, 255)
                    plus_pen.setAlphaF(add_opacity)
                    painter.setPen(QPen(plus_pen, 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
                    painter.drawLine(QPointF(-5.0, 0.0), QPointF(5.0, 0.0))
                    painter.drawLine(QPointF(0.0, -5.0), QPointF(0.0, 5.0))
                    painter.restore()
                else:
                    if not self.add_expanded:
                        self.sub_task_rect = QRect()
                        self.sub_note_rect = QRect()
                        self.sub_reminder_rect = QRect()
                        self.add_toggle_rect = QRect()
            else:
                self.time_box_rect = QRect()
                self.task_card_rect = QRect()
                self.task_cb_rect = QRect()
                self.task_play_rect = QRect()
                self.add_btn_rect = QRect()
                self.sub_task_rect = QRect()
                self.sub_note_rect = QRect()
                self.sub_reminder_rect = QRect()
                self.add_toggle_rect = QRect()

        # -------------------------------------------------------------
        # 4. Extended Area for Task List / Task Creation / Note Creation / Notes Grid (when h > 58.0)
        # -------------------------------------------------------------
        if h > 58.0:
            if getattr(self, "empty_reminders_showing", False):
                font_fam = config.load_font_family("DM Sans")
                font_empty = QFont(font_fam, 10, QFont.Weight.Medium)
                painter.setFont(font_empty)
                empty_col = QColor(theme.TEXT_SECONDARY)
                empty_col.setAlphaF(opacity)
                painter.setPen(empty_col)
                text_rect = QRectF(0.0, 54.0, w, max(1.0, h - 54.0))
                painter.drawText(text_rect, Qt.AlignmentFlag.AlignCenter, "No reminders available")
                return

            if self.tasks_in_notch and not self.is_creating_task and not self.is_creating_note:
                all_tasks = self._get_tasks_list()
                ext_top = self.TASK_EXT_TOP
                task_item_h = self.TASK_ITEM_H
                target_ext_h = self._calc_tasks_notch_height(all_tasks)
                ext_progress = min(1.0, max(0.0, (h - 54.0) / max(1.0, target_ext_h - 54.0)))
                ext_opacity = opacity * ext_progress

                self.notch_task_rects = []
                self.notch_task_cb_rects = []
                self.notch_task_play_rects = []

                task_list_margin = 18.0
                task_list_w = w - (task_list_margin * 2.0)
                play_btn_size = 18.0
                play_btn_margin = 10.0   # gap between text and play btn, and btn to card edge

                if not all_tasks:
                    painter.setFont(QFont(font_family, 9, QFont.Weight.Medium))
                    empty_col = QColor(theme.TEXT_SECONDARY)
                    empty_col.setAlphaF(ext_opacity)
                    painter.setPen(empty_col)
                    painter.drawText(
                        QRectF(0.0, ext_top, w, max(1.0, h - ext_top)),
                        Qt.AlignmentFlag.AlignCenter, "No tasks"
                    )
                else:
                    viewport_h = self._tasks_viewport_height()
                    max_scroll = self._tasks_max_scroll(all_tasks)
                    self.notch_task_scroll = max(0.0, min(max_scroll, self.notch_task_scroll))
                    row_top = self.TASK_ROW_TOP
                    band = QRectF(0.0, row_top, w, viewport_h)
                    pitch = self._tasks_pitch()

                    font_task_list = QFont()
                    font_task_list.setFamilies([font_family, "Segoe UI", "Arial", "sans-serif"])
                    font_task_list.setPointSize(9)
                    font_task_list.setWeight(QFont.Weight.Medium)
                    fm_task_list = QFontMetrics(font_task_list)

                    painter.save()
                    painter.setClipRect(band)
                    for abs_idx, task_text in enumerate(all_tasks):
                        ty = row_top + abs_idx * pitch - self.notch_task_scroll
                        if ty + task_item_h < row_top or ty > row_top + viewport_h:
                            continue
                        row_rect = QRectF(task_list_margin, ty, task_list_w, task_item_h)
                        row_qrect = QRect(int(task_list_margin), int(ty), int(task_list_w), int(task_item_h))
                        row_qrect = row_qrect.intersected(band.toRect())
                        if row_qrect.height() <= 4:
                            continue
                        self.notch_task_rects.append((row_qrect, abs_idx, task_text))

                        is_row_hovered = (self.hovered_task_idx == abs_idx)
                        is_cb_hovered = (self.hovered_task_cb_idx == abs_idx)
                        is_play_hovered = (self.hovered_task_play_idx == abs_idx)
                        # 0→1 tick-off progress of the row the user just clicked
                        cp = float(self._complete_row_progress) if self.completing_task_text == task_text else 0.0

                        # Row background
                        row_bg = QColor(theme.HOVER_COLOR if is_row_hovered else theme.MAIN_CARD_COLOR)
                        row_bg.setAlpha(int(200 * ext_opacity * (1.0 - 0.55 * cp)))
                        row_border = QColor(theme.ACCENT_COLOR if is_row_hovered else theme.BORDER_COLOR)
                        row_border.setAlphaF(ext_opacity * (1.0 - 0.55 * cp))
                        painter.setBrush(QBrush(row_bg))
                        painter.setPen(QPen(row_border, 1.0))
                        painter.drawRoundedRect(row_rect, 9.0, 9.0)

                        # Task color checkbox
                        task_color = QColor(get_task_color(task_text))
                        cb_size_t = 16.0
                        cb_x_t = task_list_margin + 12.0
                        cb_y_t = ty + (task_item_h - cb_size_t) / 2.0
                        cb_rect_t = QRectF(cb_x_t, cb_y_t, cb_size_t, cb_size_t)
                        cb_qrect_t = QRect(int(cb_x_t - 4), int(cb_y_t - 4), int(cb_size_t + 8), int(cb_size_t + 8))
                        self.notch_task_cb_rects.append((cb_qrect_t, abs_idx, task_text))

                        if cp > 0.0:
                            box_a = int(255 * min(1.0, cp * 1.7) * ext_opacity)
                            cb_fill = QColor(task_color.red(), task_color.green(), task_color.blue(), box_a)
                            painter.setBrush(QBrush(cb_fill))
                            painter.setPen(QPen(cb_fill, 1.5))
                            painter.drawRoundedRect(cb_rect_t, 4.0, 4.0)

                            chk_a = int(255 * max(0.0, (cp - 0.25) / 0.75) * ext_opacity)
                            painter.setPen(QPen(QColor(255, 255, 255, chk_a), 1.8, Qt.PenStyle.SolidLine,
                                                Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
                            chk = QPainterPath()
                            chk.moveTo(cb_x_t + 4.0, cb_y_t + 8.4)
                            chk.lineTo(cb_x_t + 6.9, cb_y_t + 11.5)
                            chk.lineTo(cb_x_t + 12.2, cb_y_t + 4.6)
                            painter.drawPath(chk)
                        elif is_cb_hovered:
                            cb_fill = QColor(task_color.red(), task_color.green(), task_color.blue(), int(55 * ext_opacity))
                            cb_border_c = QColor(task_color)
                            cb_border_c.setAlphaF(ext_opacity)
                            painter.setBrush(QBrush(cb_fill))
                            painter.setPen(QPen(cb_border_c, 1.5))
                            painter.drawRoundedRect(cb_rect_t, 4.0, 4.0)
                        else:
                            painter.setBrush(QBrush(QColor(255, 255, 255, int(8 * ext_opacity))))
                            painter.setPen(QPen(QColor(255, 255, 255, int(38 * ext_opacity)), 1.3))
                            painter.drawRoundedRect(cb_rect_t, 4.0, 4.0)

                        # Play / Focus button on the right edge
                        play_x_t = task_list_margin + task_list_w - play_btn_margin - play_btn_size
                        play_y_t = ty + (task_item_h - play_btn_size) / 2.0
                        play_rect_t = QRectF(play_x_t, play_y_t, play_btn_size, play_btn_size)
                        play_qrect_t = QRect(int(play_x_t - 4), int(play_y_t - 4), int(play_btn_size + 8), int(play_btn_size + 8))
                        self.notch_task_play_rects.append((play_qrect_t, abs_idx, task_text))

                        play_svg_col = accent_color if is_play_hovered else QColor(theme.TEXT_SECONDARY)
                        play_svg_col.setAlphaF(ext_opacity * (1.0 - 0.7 * cp))
                        colored_focus_svg = FOCUS_SVG.replace("COLOR_PLACEHOLDER", play_svg_col.name())
                        renderer_focus = QSvgRenderer(QByteArray(colored_focus_svg.encode("utf-8")))
                        renderer_focus.render(painter, play_rect_t)

                        # Task text (shrunk to not overlap play button)
                        painter.setFont(font_task_list)
                        text_x_t = cb_x_t + cb_size_t + 9.0
                        avail_text_w_t = (task_list_w
                                          - (cb_x_t - task_list_margin) - cb_size_t - 9.0
                                          - play_btn_margin - play_btn_size - play_btn_margin)
                        elided_t = fm_task_list.elidedText(task_text, Qt.TextElideMode.ElideRight, int(avail_text_w_t))
                        text_y_t = ty + (task_item_h / 2.0) + (fm_task_list.capHeight() / 2.0)
                        t_col_t = QColor(task_color) if is_row_hovered else QColor(theme.TEXT_PRIMARY)
                        t_col_t.setAlphaF(ext_opacity * (1.0 - 0.6 * cp))
                        painter.setPen(t_col_t)
                        painter.drawText(QPointF(text_x_t, text_y_t), elided_t)

                        if cp > 0.0:
                            strike_col = QColor(task_color)
                            strike_col.setAlphaF(ext_opacity * max(0.0, 1.0 - max(0.0, cp - 0.75) * 4.0))
                            painter.setPen(QPen(strike_col, 1.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
                            strike_y = text_y_t - (fm_task_list.capHeight() / 2.0)
                            strike_w = fm_task_list.horizontalAdvance(elided_t) * min(1.0, cp * 1.35)
                            painter.drawLine(QPointF(text_x_t, strike_y), QPointF(text_x_t + strike_w, strike_y))

                    painter.restore()

                    # Slim scroll thumb on the right edge (only when the list overflows)
                    if max_scroll > 0.0:
                        track_top = row_top
                        track_h = viewport_h
                        track_w = 3.0
                        # Gutter between the row cards (w-18) and the notch edge curve (w-10)
                        track_x = w - 14.0
                        content_h = self._tasks_content_height(len(all_tasks))
                        thumb_h = max(18.0, track_h * (track_h / content_h))
                        thumb_y = track_top + (track_h - thumb_h) * (self.notch_task_scroll / max_scroll)
                        thumb_col = QColor(theme.TEXT_SECONDARY)
                        thumb_col.setAlphaF(ext_opacity * 0.75)
                        painter.setBrush(QBrush(thumb_col))
                        painter.setPen(Qt.PenStyle.NoPen)
                        painter.drawRoundedRect(QRectF(track_x, thumb_y, track_w, thumb_h), 1.5, 1.5)

            elif self.is_creating_task:
                ext_progress = min(1.0, max(0.0, (h - 54.0) / (104.0 - 54.0)))
                ext_opacity = opacity * ext_progress

                card_x = margin_x
                card_w = w - (margin_x * 2.0)
                card_y = 56.0
                card_h = 36.0
                card_rect = QRectF(card_x, card_y, card_w, card_h)

                painter.setBrush(QBrush(QColor(theme.MAIN_CARD_COLOR)))
                dash_pen = QPen(QColor(255, 255, 255, int(45 * ext_opacity)), 1.0, Qt.PenStyle.DashLine)
                painter.setPen(dash_pen)
                painter.drawRoundedRect(card_rect, 10.0, 10.0)

                # Checkbox placeholder inside input card
                cb_rect2 = QRectF(card_x + 14.0, card_y + 9.0, 18.0, 18.0)
                painter.setBrush(QBrush(QColor(255, 255, 255, int(8 * ext_opacity))))
                painter.setPen(QPen(QColor(255, 255, 255, int(38 * ext_opacity)), 1.4))
                painter.drawRoundedRect(cb_rect2, 4.0, 4.0)

            elif self.is_creating_note:
                ext_progress = min(1.0, max(0.0, (h - 54.0) / (154.0 - 54.0)))
                ext_opacity = opacity * ext_progress

                card_x = margin_x
                card_w = w - (margin_x * 2.0)
                card_y = 52.0
                card_h = max(30.0, h - card_y - 12.0)
                card_rect = QRectF(card_x, card_y, card_w, card_h)

                painter.setBrush(QBrush(QColor(theme.MAIN_CARD_COLOR)))
                dash_pen = QPen(QColor(255, 255, 255, int(45 * ext_opacity)), 1.0, Qt.PenStyle.DashLine)
                painter.setPen(dash_pen)
                painter.drawRoundedRect(card_rect, 10.0, 10.0)

            elif self.notes_in_notch:
                all_notes = self.get_notes_list()
                total_notes = len(all_notes)

                target_ext_h = 84.0 if total_notes == 0 else 176.0
                ext_progress = min(1.0, max(0.0, (h - 54.0) / max(1.0, target_ext_h - 54.0)))
                ext_opacity = opacity * ext_progress

                font_family = config.load_font_family("DM Sans")
                font_note_text = QFont(font_family, 9, QFont.Weight.Medium)
                font_note_copied = QFont(font_family, 8, QFont.Weight.Bold)

                if total_notes == 0:
                    self.notch_note_rects = []
                    self.notch_note_copy_rects = []

                    # Plain clean text without separate background container
                    painter.setFont(font_note_text)
                    empty_col = QColor(theme.TEXT_SECONDARY)
                    empty_col.setAlphaF(ext_opacity)
                    painter.setPen(empty_col)
                    text_rect = QRectF(0.0, 54.0, w, max(1.0, h - 54.0))
                    painter.drawText(text_rect, Qt.AlignmentFlag.AlignCenter, "No notes available")
                else:
                    num_pages = max(1, (total_notes + 2) // 3)
                    self.notch_notes_page = max(0, min(self.notch_notes_page, num_pages - 1))
                    start_idx = self.notch_notes_page * 3
                    page_notes = all_notes[start_idx : start_idx + 3]

                    self.notch_note_rects = []
                    self.notch_note_copy_rects = []

                    margin_notes_x = 22.0
                    avail_w = w - (margin_notes_x * 2.0)
                    gap = 12.0
                    card_w = (avail_w - (gap * 2.0)) / 3.0
                    card_h = 92.0
                    card_y = 64.0
                    for i, note_text in enumerate(page_notes):
                        abs_idx = start_idx + i
                        cx = margin_notes_x + i * (card_w + gap)
                        card_rect = QRectF(cx, card_y, card_w, card_h)
                        card_qrect = QRect(int(cx), int(card_y), int(card_w), int(card_h))
                        self.notch_note_rects.append((card_qrect, abs_idx, note_text))

                        is_hovered = (self.hovered_note_card_idx == abs_idx)
                        card_bg = QColor(theme.HOVER_COLOR if is_hovered else theme.MAIN_CARD_COLOR)
                        card_bg.setAlpha(int(200 * ext_opacity))
                        card_border = QColor(theme.ACCENT_COLOR if is_hovered else theme.BORDER_COLOR)
                        card_border.setAlphaF(ext_opacity)

                        painter.setBrush(QBrush(card_bg))
                        painter.setPen(QPen(card_border, 1.0))
                        painter.drawRoundedRect(card_rect, 12.0, 12.0)

                        # Note text preview (wrapped)
                        painter.setFont(font_note_text)
                        painter.setPen(QColor(theme.TEXT_PRIMARY))
                        text_padding = 10.0
                        text_rect = QRectF(cx + text_padding, card_y + text_padding, card_w - (text_padding * 2.0), card_h - (text_padding * 2.0) - 10.0)

                        preview_text = note_text if len(note_text) <= 80 else note_text[:76] + "..."
                        painter.drawText(text_rect, Qt.TextFlag.TextWordWrap | Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop, preview_text)

                        # Copy Button at bottom right
                        copy_size = 18.0
                        copy_x = cx + card_w - copy_size - 8.0
                        copy_y = card_y + card_h - copy_size - 8.0
                        copy_qrect = QRect(int(copy_x - 3), int(copy_y - 3), int(copy_size + 6), int(copy_size + 6))
                        self.notch_note_copy_rects.append((copy_qrect, abs_idx, note_text))

                        if self.copied_note_idx == abs_idx:
                            painter.setFont(font_note_copied)
                            painter.setPen(QColor(theme.ACCENT_COLOR))
                            copied_rect = QRectF(cx + card_w - 60.0, copy_y - 2.0, 52.0, copy_size + 4.0)
                            painter.drawText(copied_rect, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, "Copied!")
                        else:
                            is_copy_hovered = (self.hovered_note_copy_idx == abs_idx)
                            cp_col = QColor(theme.ACCENT_COLOR if is_copy_hovered else theme.TEXT_SECONDARY)
                            cp_svg = NOTE_COPY_SVG.replace("COLOR_PLACEHOLDER", cp_col.name())
                            r_copy = QSvgRenderer(QByteArray(cp_svg.encode("utf-8")))
                            r_copy.render(painter, QRectF(copy_x, copy_y, copy_size, copy_size))

                    # Pagination indicator if > 1 page
                    if num_pages > 1:
                        page_str = f"{self.notch_notes_page + 1} / {num_pages}"
                        painter.setFont(font_note_copied)
                        painter.setPen(QColor(theme.TEXT_SECONDARY))
                        pag_rect = QRectF(0, card_y + card_h + 3.0, w, 14.0)
                        painter.drawText(pag_rect, Qt.AlignmentFlag.AlignCenter, page_str)

    def draw_note_action_pill(self, painter, w, top_cy, opacity):
        """The [save | cancel] (and [delete] while editing) pill above the note editor."""
        margin_x = 15.0
        is_editing = (getattr(self, "editing_note_index", None) is not None)
        pill_w = 108.0 if is_editing else 72.0
        pill_h = 28.0
        pill_x = w - margin_x - pill_w
        pill_y = top_cy - (pill_h / 2.0)
        pill_rect = QRectF(pill_x, pill_y, pill_w, pill_h)

        pill_bg = QColor(theme.SEC_CARD_COLOR)
        pill_bg.setAlpha(int(190 * opacity))
        pill_border = QColor(theme.BORDER_COLOR)
        if not pill_border.isValid():
            pill_border = QColor(255, 255, 255, int(30 * opacity))
        else:
            pill_border.setAlpha(int(max(30, pill_border.alpha()) * opacity))
        painter.setBrush(QBrush(pill_bg))
        painter.setPen(QPen(pill_border, 1.0))
        painter.drawRoundedRect(pill_rect, 14.0, 14.0)

        clip_pill = QPainterPath()
        clip_pill.addRoundedRect(pill_rect, 14.0, 14.0)

        if is_editing:
            # 3-segment pill: [ ✓ | ✕ | 🗑 ] (Save, Cancel, Delete)
            btn_w = pill_w / 3.0

            # 1. Tick button [✓] (Save)
            tick_rect = QRectF(pill_x, pill_y, btn_w, pill_h)
            self.note_tick_rect = QRect(int(tick_rect.x()), int(tick_rect.y()), int(tick_rect.width()), int(tick_rect.height()))

            if self.hover_note_tick:
                painter.save()
                painter.setClipPath(clip_pill)
                painter.setBrush(QBrush(QColor(48, 209, 88, int(55 * opacity))))
                painter.setPen(Qt.PenStyle.NoPen)
                painter.drawRect(tick_rect)
                painter.restore()
                t_col = QColor("#30D158")
            else:
                t_col = QColor(theme.TEXT_SECONDARY)

            t_svg = TICK_SVG.replace("COLOR_PLACEHOLDER", t_col.name())
            r_tick = QSvgRenderer(QByteArray(t_svg.encode("utf-8")))
            tick_icon_rect = QRectF(pill_x + (btn_w / 2.0) - 7.0, pill_y + (pill_h / 2.0) - 7.0, 14.0, 14.0)
            r_tick.render(painter, tick_icon_rect)

            # Separator 1
            sep1_x = pill_x + btn_w
            painter.setPen(QPen(QColor(255, 255, 255, int(35 * opacity)), 1.0))
            painter.drawLine(QPointF(sep1_x, pill_y + 4.0), QPointF(sep1_x, pill_y + pill_h - 4.0))

            # 2. Cross button [✕] (Cancel)
            cross_rect = QRectF(pill_x + btn_w, pill_y, btn_w, pill_h)
            self.note_cross_rect = QRect(int(cross_rect.x()), int(cross_rect.y()), int(cross_rect.width()), int(cross_rect.height()))

            if self.hover_note_cross:
                painter.save()
                painter.setClipPath(clip_pill)
                painter.setBrush(QBrush(QColor(255, 255, 255, int(25 * opacity))))
                painter.setPen(Qt.PenStyle.NoPen)
                painter.drawRect(cross_rect)
                painter.restore()
                c_col = QColor("#FFFFFF")
            else:
                c_col = QColor(theme.TEXT_SECONDARY)

            c_svg = CROSS_SVG.replace("COLOR_PLACEHOLDER", c_col.name())
            r_cross = QSvgRenderer(QByteArray(c_svg.encode("utf-8")))
            cross_icon_rect = QRectF(pill_x + btn_w + (btn_w / 2.0) - 7.0, pill_y + (pill_h / 2.0) - 7.0, 14.0, 14.0)
            r_cross.render(painter, cross_icon_rect)

            # Separator 2
            sep2_x = pill_x + (btn_w * 2.0)
            painter.setPen(QPen(QColor(255, 255, 255, int(35 * opacity)), 1.0))
            painter.drawLine(QPointF(sep2_x, pill_y + 4.0), QPointF(sep2_x, pill_y + pill_h - 4.0))

            # 3. Delete button [🗑] (Delete)
            del_rect = QRectF(pill_x + (btn_w * 2.0), pill_y, btn_w, pill_h)
            self.note_delete_rect = QRect(int(del_rect.x()), int(del_rect.y()), int(del_rect.width()), int(del_rect.height()))

            if self.hover_note_delete:
                painter.save()
                painter.setClipPath(clip_pill)
                painter.setBrush(QBrush(QColor(255, 69, 58, int(55 * opacity))))
                painter.setPen(Qt.PenStyle.NoPen)
                painter.drawRect(del_rect)
                painter.restore()
                d_col = QColor("#FF453A")
            else:
                d_col = QColor(theme.TEXT_SECONDARY)

            d_svg = NOTE_DELETE_SVG.replace("COLOR_PLACEHOLDER", d_col.name())
            r_del = QSvgRenderer(QByteArray(d_svg.encode("utf-8")))
            del_icon_rect = QRectF(pill_x + (btn_w * 2.0) + (btn_w / 2.0) - 7.0, pill_y + (pill_h / 2.0) - 7.0, 14.0, 14.0)
            r_del.render(painter, del_icon_rect)
        else:
            self.note_delete_rect = QRect()
            btn_w = pill_w / 2.0

            # 1. Tick button [✓] (Save)
            tick_rect = QRectF(pill_x, pill_y, btn_w, pill_h)
            self.note_tick_rect = QRect(int(tick_rect.x()), int(tick_rect.y()), int(tick_rect.width()), int(tick_rect.height()))

            if self.hover_note_tick:
                painter.save()
                painter.setClipPath(clip_pill)
                painter.setBrush(QBrush(QColor(48, 209, 88, int(55 * opacity))))
                painter.setPen(Qt.PenStyle.NoPen)
                painter.drawRect(tick_rect)
                painter.restore()
                t_col = QColor("#30D158")
            else:
                t_col = QColor(theme.TEXT_SECONDARY)

            t_svg = TICK_SVG.replace("COLOR_PLACEHOLDER", t_col.name())
            r_tick = QSvgRenderer(QByteArray(t_svg.encode("utf-8")))
            tick_icon_rect = QRectF(pill_x + (btn_w / 2.0) - 7.0, pill_y + (pill_h / 2.0) - 7.0, 14.0, 14.0)
            r_tick.render(painter, tick_icon_rect)

            # Center separator line
            sep_x = pill_x + btn_w
            painter.setPen(QPen(QColor(255, 255, 255, int(35 * opacity)), 1.0))
            painter.drawLine(QPointF(sep_x, pill_y + 4.0), QPointF(sep_x, pill_y + pill_h - 4.0))

            # 2. Cross button [✕] (Cancel)
            cross_rect = QRectF(pill_x + btn_w, pill_y, btn_w, pill_h)
            self.note_cross_rect = QRect(int(cross_rect.x()), int(cross_rect.y()), int(cross_rect.width()), int(cross_rect.height()))

            if self.hover_note_cross:
                painter.save()
                painter.setClipPath(clip_pill)
                painter.setBrush(QBrush(QColor(255, 69, 58, int(55 * opacity))))
                painter.setPen(Qt.PenStyle.NoPen)
                painter.drawRect(cross_rect)
                painter.restore()
                c_col = QColor("#FF453A")
            else:
                c_col = QColor(theme.TEXT_SECONDARY)

            c_svg = CROSS_SVG.replace("COLOR_PLACEHOLDER", c_col.name())
            r_cross = QSvgRenderer(QByteArray(c_svg.encode("utf-8")))
            cross_icon_rect = QRectF(pill_x + btn_w + (btn_w / 2.0) - 7.0, pill_y + (pill_h / 2.0) - 7.0, 14.0, 14.0)
            r_cross.render(painter, cross_icon_rect)


    def draw_typewriter_text(self, painter, w, h, opacity, accent_col):
        """Draw live typed text with smooth caret glide and smooth 6-character ribbon scroll."""
        font_family = config.load_font_family("DM Sans")
        font = QFont(font_family, 12, QFont.Weight.Bold)
        painter.setFont(font)
        fm = painter.fontMetrics()

        raw_text = self.typed_text
        cur_w = 2.0
        cur_gap = 3.0

        if not raw_text:
            # Empty text: center cursor bar
            total_content_w = cur_w
            target_start_x = (w - total_content_w) / 2.0
            cy = h / 2.0

            # Smooth cursor interpolation
            self.smooth_cursor_x += (target_start_x - self.smooth_cursor_x) * 0.40

            now = time.time()
            is_active = (self.last_key_time == 0.0) or (now - self.last_key_time < 0.35)
            cursor_alpha = 1.0 if is_active else (0.35 + 0.65 * (0.5 + 0.5 * math.cos(now * 6.5)))

            cursor_col = QColor(accent_col)
            cursor_col.setAlphaF(opacity * cursor_alpha)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(cursor_col))
            painter.drawRoundedRect(QRectF(self.smooth_cursor_x, cy - 13.0 / 2.0, cur_w, 13.0), 1.0, 1.0)
            return

        # Width of visible 6 characters (viewport box)
        visible_sub = raw_text[-6:]
        vis_w = fm.horizontalAdvance(visible_sub)
        total_w = fm.horizontalAdvance(raw_text)

        # Target scroll offset to keep only latest 6 chars in view
        target_scroll = max(0.0, float(total_w - vis_w))
        self.scroll_x += (target_scroll - self.scroll_x) * 0.35

        box_w = vis_w + cur_gap + cur_w
        box_x = (w - box_w) / 2.0
        cy = h / 2.0

        # Clip rendering to the 6-character viewport window so overflowing chars scroll smoothly
        painter.save()
        painter.setClipRect(QRectF(box_x - 1.0, 0.0, box_w + 3.0, h))

        text_col = QColor(theme.TEXT_PRIMARY)
        text_col.setAlphaF(opacity)
        painter.setPen(text_col)

        # Draw raw text smoothly offset by scroll_x
        draw_x = box_x - self.scroll_x
        painter.drawText(QPointF(draw_x, cy + fm.capHeight() / 2.0), raw_text)
        painter.restore()

        # Smooth cursor at the end of the text
        target_cur_x = draw_x + total_w + cur_gap
        # Lerp caret position
        self.smooth_cursor_x += (target_cur_x - self.smooth_cursor_x) * 0.40

        now = time.time()
        is_active = (self.last_key_time == 0.0) or (now - self.last_key_time < 0.35)
        cursor_alpha = 1.0 if is_active else (0.35 + 0.65 * (0.5 + 0.5 * math.cos(now * 6.5)))

        cursor_col = QColor(accent_col)
        cursor_col.setAlphaF(opacity * cursor_alpha)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(cursor_col))
        painter.drawRoundedRect(QRectF(self.smooth_cursor_x, cy - 13.0 / 2.0, cur_w, 13.0), 1.0, 1.0)


if __name__ == "__main__":
    app = QApplication(sys.argv)
    notch = NotchWidget()
    notch.show()
    sys.exit(app.exec())
