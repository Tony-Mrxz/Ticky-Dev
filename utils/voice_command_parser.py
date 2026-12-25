"""
Voice command parser for Ticky.

Handles:
1. Whisper hallucination filtering (silent/noise boilerplate like "Thank you.", "you").
2. Resilient wake-word prefix stripping for "Ticky" (catching common Whisper misspellings
   such as "tiky", "tikky", "tickey", "tiki", "ticki", "tecky", and contextual prefix matches
   like "sticky time" or "hey tick tasks" without false-triggering casual conversation).
3. Deterministic intent and entity extraction for existing Ticky UI/UX actions
   (time peek, tasks, reminders/alarms, weather, hardware, notes, timer, media, calendar,
   bucket, AI chat, app search, dashboard, close).
"""

from __future__ import annotations

import collections
import datetime
import difflib
import re
from dataclasses import dataclass, field
from typing import Any, Dict, Optional, Tuple


# Deliberately empty: a prompt made of repeated "Ticky ..." imperatives makes Whisper
# hallucinate that exact list during silence/room noise (e.g. "Ticky notes." dozens of
# times), which then passed the parser as real commands. Intent is handled here instead.
COMMAND_INITIAL_PROMPT = ""

# Common Whisper silence/noise hallucinations to reject immediately.
HALLUCINATION_PHRASES = {
    "thank you",
    "thanks",
    "thank you very much",
    "thanks for watching",
    "thank you for watching",
    "bye",
    "bye bye",
    "goodbye",
    "you",
    "hmm",
    "huh",
    "uh",
    "um",
    "ah",
    "oh",
    "ok",
    "okay",
    "yes",
    "yeah",
    "no",
    "silence",
    "music",
    "applause",
    "laughter",
    "subtitles by the amara org community",
    "amara org",
    # Noise-only transcriptions observed in the wild (Whisper filling silence).
    "black button on the",
    "apple pen pencil",
    "in day",
    "yes and",
    "insert",
    "sunday as a",
}

FILLER_PREFIXES = {"hey", "ok", "okay", "hi", "hello", "yo", "please", "um", "uh"}

# Exact/unambiguous Whisper phonetic renderings of "Ticky".
STRICT_WAKE_VARIANTS = {
    "ticky",
    "tiky",
    "tikky",
    "tickey",
    "ticki",
    "tickie",
    "tiki",
    "tikki",
    "tecky",
    "teky",
    "tekky",
    "teckie",
    "tyky",
    "tykey",
    "tikkie",
    "tici",
    "tikiy",
    "tichy",
    "tikkee",
    "tickee",
    "tq",
    "tk",
    "tikiy",
}

# Words Whisper actually substitutes for "Ticky". These only count as a wake word
# when greeted ("hey sticky ...") or followed by a specific command body.
# Generic English words ("tick", "kitty", "techy", "nicky", ...) were removed:
# they let casual speech such as "kitty notes" or "tacky timer" fire real commands.
SOFT_WAKE_VARIANTS = {
    "sticky",
    "tricky",
    "tacky",
    "dickey",
}

# Bare nouns that match several intents. When the wake word was only a *soft*
# phonetic guess (e.g. "sticky", "kitty") and the entire body is one of these,
# the phrase is far more likely casual speech than a real command.
AMBIGUOUS_BARE_INTENTS = {
    "time",
    "clock",
    "tasks",
    "task",
    "todo",
    "notes",
    "note",
    "reminders",
    "reminder",
    "alarms",
    "alarm",
    "timer",
    "stopwatch",
    "music",
    "media",
    "spotify",
    "player",
    "song",
    "weather",
    "forecast",
    "hardware",
    "stats",
    "telemetry",
    "calendar",
    "schedule",
    "date",
    "bucket",
    "chat",
    "assistant",
    "dashboard",
    "home",
}

WORD_NUMBERS = {
    "zero": 0, "a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4,
    "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
    "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15,
    "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19,
    "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60,
}


@dataclass
class VoiceCommand:
    action: str
    params: Dict[str, Any] = field(default_factory=dict)
    raw_text: str = ""
    cleaned_text: str = ""


def _normalize_text(text: str) -> str:
    s = (text or "").strip().lower()
    # Replace Whisper non-alphanumeric punctuation (keep ':' and '/' and apostrophes/hyphens briefly)
    s = re.sub(r"[\[\]\(\)\{\}<>\"`~*!?,.;]+", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    # Whisper often emits "8 p.m." -> after punctuation stripping becomes "8 p m".
    s = re.sub(r"\b([ap])\s*m\b", r"\1m", s)
    return s


def _is_repetition_loop(words: list[str]) -> bool:
    """
    Detect Whisper's silence-hallucination loops such as
    "Ticky notes. Ticky notes. ..." or "Ticky. Ticky. Ticky.".

    A real spoken command never repeats the same short phrase over and over, so
    this is a safe and very effective rejection signal.
    """
    n = len(words)
    if n < 4:
        return False

    counts = collections.Counter(words)
    top_count = counts.most_common(1)[0][1]
    if top_count >= 3 and len(counts) <= 2:
        return True

    for period in range(1, min(5, n)):
        unit = words[:period]
        repeats = n // period
        if repeats < 2:
            continue
        if repeats * period < max(4, n * 0.7):
            continue
        if all(words[k * period : (k + 1) * period] == unit for k in range(repeats)):
            return True
    return False


def _is_hallucination(norm: str) -> bool:
    if not norm:
        return True
    cleaned = re.sub(r"[^a-z0-9\s]", "", norm).strip()
    if not cleaned or cleaned in HALLUCINATION_PHRASES:
        return True
    # Single filler words shouldn't pass
    if len(cleaned) <= 2:
        return True
    if _is_repetition_loop(cleaned.split()):
        return True
    return False


# Noise-only transcripts that are never useful as typed dictation text. Kept narrow
# so ordinary short dictation ("yes", "okay", "stop") is still injected normally.
DICTATION_NOISE_PHRASES = {
    "thank you for watching",
    "thanks for watching",
    "subtitles by the amara org community",
    "amara org",
    "applause",
    "laughter",
    "black button on the",
    "apple pen pencil",
    "aron no risk guard coach",
}


def is_dictation_hallucination(text: str) -> bool:
    """Reject Whisper silence/noise artifacts before they get typed into an app."""
    norm = _normalize_text(text)
    if not norm:
        return True
    if norm in DICTATION_NOISE_PHRASES:
        return True
    if _is_repetition_loop(norm.split()):
        return True
    return False


def _word_to_int(token: str) -> Optional[int]:
    token = token.strip().lower()
    if token.isdigit():
        return int(token)
    if token in WORD_NUMBERS:
        return WORD_NUMBERS[token]
    # Handle hyphenated numbers like "twenty-five"
    if "-" in token:
        parts = token.split("-", 1)
        if parts[0] in WORD_NUMBERS and parts[1] in WORD_NUMBERS:
            return WORD_NUMBERS[parts[0]] + WORD_NUMBERS[parts[1]]
    return None


def _is_phonetic_ticky(word: str) -> Tuple[bool, bool]:
    """
    Returns (matched, is_strict).
    Strict variants always count as 'Ticky'. Soft variants require either a greeting
    ('hey/ok ...') or a valid trailing command.
    """
    w = re.sub(r"[^a-z]", "", word.lower())
    if not w:
        return False, False
    if w in STRICT_WAKE_VARIANTS:
        return True, True
    if w in SOFT_WAKE_VARIANTS:
        return True, False
    if len(w) >= 4 and difflib.SequenceMatcher(None, w, "ticky").ratio() >= 0.84:
        return True, False
    return False, False


def strip_wake_word(text: str) -> Tuple[Optional[str], bool]:
    """
    Attempt to match and strip the 'Ticky' wake-word prefix.

    Returns (remainder, is_strict_wake).
    remainder is None if no wake-word prefix was matched.
    Handles forms like:
    - "Ticky time" -> ("time", True)
    - "Hey Ticky, show tasks" -> ("show tasks", True)
    - "Tiky set alarm at 7 am" -> ("set alarm at 7 am", True)
    - "Tiki what time is it" -> ("what time is it", True)
    - "Take it time" / "Sticky weather" -> ("weather", False) [caller checks intent validity]
    """
    norm = _normalize_text(text)
    if _is_hallucination(norm):
        return None, False

    words = norm.split()
    if not words:
        return None, False

    had_filler = False
    idx = 0
    while idx < len(words) and words[idx] in FILLER_PREFIXES and idx < 2:
        had_filler = True
        idx += 1

    if idx >= len(words):
        return None, False

    # Handle two-word Whisper splits like "take it", "tick key", "tea key", "to key", "t key"
    if idx + 1 < len(words):
        pair = f"{words[idx]} {words[idx + 1]}"
        if pair in ("tick key", "tea key", "ti key", "t key", "tik key", "tick y", "to key", "take y"):
            rem = " ".join(words[idx + 2 :]).strip()
            return (rem if rem else None), True
        if pair in ("take it", "take he", "tick it", "ticket", "tea ki"):
            rem = " ".join(words[idx + 2 :]).strip()
            return (rem if rem else None), had_filler

    matched, is_strict = _is_phonetic_ticky(words[idx])
    if not matched:
        return None, False

    remainder = " ".join(words[idx + 1 :]).strip()
    if not remainder:
        return None, False

    # Strip an extra filler like "Ticky please show tasks"
    rem_words = remainder.split()
    while rem_words and rem_words[0] in ("please", "can", "you", "could"):
        if rem_words[0] in ("can", "could") and len(rem_words) > 1 and rem_words[1] == "you":
            rem_words = rem_words[2:]
        else:
            rem_words = rem_words[1:]
    remainder = " ".join(rem_words).strip()
    if not remainder:
        return None, False

    return remainder, (is_strict or had_filler)


def parse_reminder_details(phrase: str, now: Optional[datetime.datetime] = None) -> Optional[Dict[str, Any]]:
    """
    Parse natural-language alarm/reminder text into Notched Reminder fields:
    {title, hour, minute, date, date_display}.
    Returns None if no valid time or offset could be parsed.
    """
    if now is None:
        now = datetime.datetime.now()

    text = _normalize_text(phrase)
    if not text:
        return None

    is_alarm_word = bool(re.search(r"\balarms?\b", text))
    default_title = "Alarm" if is_alarm_word else "Reminder"

    # Strip command preamble
    cleaned = re.sub(
        r"^(?:set\s+(?:an?\s+)?(?:alarm|reminder|remainder)|add\s+(?:an?\s+)?(?:alarm|reminder|remainder)|"
        r"create\s+(?:an?\s+)?(?:alarm|reminder|remainder)|remind\s+me|remaind\s+me|wake\s+me\s+up|alarm|reminder|remainder)\b",
        "",
        text,
    ).strip()

    explicit_tomorrow = bool(re.search(r"\btomorrow\b", cleaned))
    explicit_today = bool(re.search(r"\btoday\b", cleaned))
    cleaned_no_day = re.sub(r"\b(?:today|tomorrow)\b", " ", cleaned).strip()
    cleaned_no_day = re.sub(r"\s+", " ", cleaned_no_day)

    target_dt: Optional[datetime.datetime] = None
    time_span: Optional[Tuple[int, int]] = None

    # 1. Relative durations: "in half an hour", "in 15 minutes", "in 1 hour and 30 minutes"
    m_half = re.search(r"\b(?:in|after)\s+(?:a\s+)?half\s+(?:an?\s+)?hours?\b", cleaned_no_day)
    if m_half:
        target_dt = now + datetime.timedelta(minutes=30)
        time_span = m_half.span()
    else:
        m_rel_combo = re.search(
            r"\b(?:in|after)\s+([a-z0-9-]+)\s+hours?\s*(?:and\s+)?([a-z0-9-]+)?\s*(?:minutes?|mins?)?\b",
            cleaned_no_day,
        )
        m_rel_min = re.search(
            r"\b(?:in|after)\s+([a-z0-9-]+)\s+(?:minutes?|mins?|min)\b",
            cleaned_no_day,
        )
        m_rel_hr = re.search(
            r"\b(?:in|after)\s+([a-z0-9-]+)\s+(?:hours?|hrs?|hr)\b",
            cleaned_no_day,
        )
        if m_rel_min and (not m_rel_hr or m_rel_min.start() <= m_rel_hr.start()):
            mins = _word_to_int(m_rel_min.group(1))
            if mins is not None and mins > 0:
                target_dt = now + datetime.timedelta(minutes=mins)
                time_span = m_rel_min.span()
        elif m_rel_combo and m_rel_combo.group(2):
            hrs = _word_to_int(m_rel_combo.group(1))
            mins = _word_to_int(m_rel_combo.group(2))
            if hrs is not None:
                target_dt = now + datetime.timedelta(hours=hrs, minutes=mins or 0)
                time_span = m_rel_combo.span()
        elif m_rel_hr:
            hrs = _word_to_int(m_rel_hr.group(1))
            if hrs is not None and hrs > 0:
                target_dt = now + datetime.timedelta(hours=hrs)
                time_span = m_rel_hr.span()

    # 2. Named times: noon / midnight
    if target_dt is None:
        m_noon = re.search(r"\b(?:at|for|by)?\s*(noon|midnight)\b", cleaned_no_day)
        if m_noon:
            hr = 12 if m_noon.group(1) == "noon" else 0
            mi = 0
            time_span = m_noon.span()
            target_dt = _resolve_absolute_dt(now, hr, mi, explicit_tomorrow, explicit_today)

    # 3. Absolute times: "at 7:30 pm", "for 6 15 am", "at 19:45", "at 8 o'clock pm", "at 7"
    if target_dt is None:
        m_abs = re.search(
            r"\b(?:(?:at|for|by|around|to)\s+)?(\d{1,2})(?:[:\s](\d{2}))?\s*(?:o'?clock)?\s*(a\.?m\.?|p\.?m\.?|am|pm)?\b",
            cleaned_no_day,
        )
        if m_abs:
            raw_hr = int(m_abs.group(1))
            raw_mi = int(m_abs.group(2)) if m_abs.group(2) else 0
            ampm_raw = (m_abs.group(3) or "").replace(".", "").lower()
            has_prefix_kw = bool(re.search(r"^(?:at|for|by|around|to)\b", m_abs.group(0)))

            # Guard against standalone numbers with no time cues like "remind me 2 buy milk"
            if (m_abs.group(2) or ampm_raw or has_prefix_kw or "oclock" in m_abs.group(0) or "o'clock" in m_abs.group(0)):
                if 0 <= raw_mi <= 59 and 0 <= raw_hr <= 23:
                    hr = raw_hr
                    if ampm_raw == "pm":
                        if hr == 12:
                            hr = 12
                        elif 1 <= hr <= 11:
                            hr += 12
                    elif ampm_raw == "am":
                        if hr == 12:
                            hr = 0
                    elif 1 <= hr <= 12 and not ampm_raw:
                        # Ambiguous 12-hour value without AM/PM (e.g., "set alarm at 7"):
                        # pick the next upcoming occurrence within 24 hours.
                        cand_am = now.replace(hour=(0 if hr == 12 else hr), minute=raw_mi, second=0, microsecond=0)
                        cand_pm = now.replace(hour=(12 if hr == 12 else hr + 12), minute=raw_mi, second=0, microsecond=0)
                        if cand_am > now and not explicit_tomorrow:
                            hr = cand_am.hour
                        elif cand_pm > now and not explicit_tomorrow:
                            hr = cand_pm.hour
                        else:
                            # Both passed today -> keep morning/literal tomorrow unless >12
                            hr = cand_am.hour
                    time_span = m_abs.span()
                    target_dt = _resolve_absolute_dt(now, hr, raw_mi, explicit_tomorrow, explicit_today)

    if target_dt is None:
        return None

    # Extract title from remainder around the matched time span
    if time_span is not None:
        before = cleaned_no_day[: time_span[0]].strip()
        after = cleaned_no_day[time_span[1] :].strip()
        title_raw = f"{before} {after}".strip()
    else:
        title_raw = cleaned_no_day

    # Strip connecting words ("to call mom", "for meeting", "about standup")
    title_raw = re.sub(r"^(?:to|for|about|called|named|titled|saying|that)\b\s*", "", title_raw).strip()
    title_raw = re.sub(r"\b(?:to|for|at|on)$", "", title_raw).strip()
    title = title_raw.capitalize() if title_raw else default_title

    today = now.date()
    t_date = target_dt.date()
    if t_date == today:
        date_display = "Today"
    elif t_date == today + datetime.timedelta(days=1):
        date_display = "Tomorrow"
    else:
        date_display = t_date.strftime("%b %d")

    return {
        "title": title[:80],
        "hour": target_dt.hour,
        "minute": target_dt.minute,
        "date": t_date.strftime("%Y-%m-%d"),
        "date_display": date_display,
    }


def _resolve_absolute_dt(
    now: datetime.datetime,
    hr: int,
    mi: int,
    explicit_tomorrow: bool,
    explicit_today: bool,
) -> datetime.datetime:
    target_date = now.date()
    if explicit_tomorrow:
        target_date = target_date + datetime.timedelta(days=1)
    elif not explicit_today:
        if (hr < now.hour) or (hr == now.hour and mi <= now.minute):
            target_date = target_date + datetime.timedelta(days=1)
    return datetime.datetime(target_date.year, target_date.month, target_date.day, hr, mi, 0)


def _parse_intent_body(body: str, raw_text: str, now: Optional[datetime.datetime] = None) -> Optional[VoiceCommand]:
    """Parse an already wake-word-stripped command phrase into a VoiceCommand."""
    cmd = _normalize_text(body)
    if not cmd:
        return None

    # Strip conversational lead-ins cleanly
    cmd = re.sub(r"^(?:show\s+me\s+(?:the\s+)?|tell\s+me\s+(?:the\s+)?|give\s+me\s+(?:the\s+)?)", "", cmd).strip()

    # 1. Alarm / Reminder Creation (must run BEFORE "time"/"tasks" since phrasing can say "at 7")
    if re.search(r"\b(?:set\s+(?:an?\s+)?(?:alarm|reminder|remainder)|add\s+(?:an?\s+)?(?:alarm|reminder|remainder)|create\s+(?:an?\s+)?(?:alarm|reminder|remainder)|remind\s+me|remaind\s+me|wake\s+me\s+up)\b", cmd):
        details = parse_reminder_details(cmd, now=now)
        if details:
            return VoiceCommand("set_reminder", details, raw_text=raw_text, cleaned_text=cmd)
        return VoiceCommand("create_reminder", {}, raw_text=raw_text, cleaned_text=cmd)

    # Countdown phrase like "set timer for 5 minutes" -> schedule as reminder alert so it actually notifies!
    m_timer_cd = re.match(r"^(?:set\s+(?:a\s+)?timer\s+(?:for|in)\s+(.+))$", cmd)
    if m_timer_cd:
        details = parse_reminder_details(f"in {m_timer_cd.group(1)} Timer", now=now)
        if details:
            details["title"] = "Timer"
            return VoiceCommand("set_reminder", details, raw_text=raw_text, cleaned_text=cmd)

    # Bare "alarm at 7 am" / "reminder in 5 minutes"
    if re.match(r"^(?:alarm|reminder|remainder)\s+(?:at|for|in|after)\b", cmd):
        details = parse_reminder_details(cmd, now=now)
        if details:
            return VoiceCommand("set_reminder", details, raw_text=raw_text, cleaned_text=cmd)

    # 2. Time Peek ("Ticky time", "Ticky what time is it", "Ticky show time")
    if cmd in ("time", "the time", "current time", "clock", "what time", "what time is it", "whats the time", "what's the time") or re.match(
        r"^(?:show(?:\s+me)?|tell\s+me|check|what(?:'s|\s+is)?)\s+(?:the\s+)?(?:current\s+)?time\b", cmd
    ):
        return VoiceCommand("time_peek", {}, raw_text=raw_text, cleaned_text=cmd)

    # 3. Tasks ("Ticky tasks", "Ticky show tasks", "Ticky add task buy milk")
    m_add_task = re.match(r"^(?:add|create|new)\s+(?:a\s+)?task\b(.*)$", cmd)
    if m_add_task:
        title = m_add_task.group(1).strip()
        title = re.sub(r"^(?:to|called|named)\s+", "", title).strip()
        if title:
            return VoiceCommand("add_task", {"title": title.capitalize()}, raw_text=raw_text, cleaned_text=cmd)
        return VoiceCommand("create_task", {}, raw_text=raw_text, cleaned_text=cmd)

    if re.search(r"\b(?:tasks?|to\s*do|todo)\b", cmd) and not re.search(r"\bnote\b", cmd):
        return VoiceCommand("show_tasks", {}, raw_text=raw_text, cleaned_text=cmd)

    # 4. Reminders / Alarms List ("Ticky reminders", "Ticky show alarms")
    if re.search(r"\b(?:reminders?|alarms?)\b", cmd):
        return VoiceCommand("show_reminders", {}, raw_text=raw_text, cleaned_text=cmd)

    # 5. Notes ("Ticky notes", "Ticky show notes", "Ticky add note ...")
    m_add_note = re.match(r"^(?:add|create|new|take)\s+(?:a\s+)?note\b(.*)$", cmd)
    if m_add_note:
        note_text = m_add_note.group(1).strip()
        if note_text:
            return VoiceCommand("add_note", {"text": note_text.capitalize()}, raw_text=raw_text, cleaned_text=cmd)
        return VoiceCommand("create_note", {}, raw_text=raw_text, cleaned_text=cmd)

    if re.search(r"\bnotes?\b", cmd):
        return VoiceCommand("show_notes", {}, raw_text=raw_text, cleaned_text=cmd)

    # 6. Weather ("Ticky weather", "Ticky show weather", "Ticky forecast")
    if re.search(r"\b(?:weather|forecast|temperature|rain)\b", cmd):
        return VoiceCommand("show_weather", {}, raw_text=raw_text, cleaned_text=cmd)

    # 6.5 Gaming Mode ("Ticky gaming mode", "Ticky enable gaming mode", "Ticky turn off gaming mode")
    if re.search(r"\b(?:gaming|game)\s+mode\b", cmd):
        if re.search(r"\b(?:off|disable|exit|stop|quit)\b", cmd):
            return VoiceCommand("toggle_gaming_mode", {"enabled": False}, raw_text=raw_text, cleaned_text=cmd)
        if re.search(r"\b(?:on|enable|start|enter)\b", cmd):
            return VoiceCommand("toggle_gaming_mode", {"enabled": True}, raw_text=raw_text, cleaned_text=cmd)
        return VoiceCommand("toggle_gaming_mode", {"enabled": None}, raw_text=raw_text, cleaned_text=cmd)

    # 7. Hardware / System Telemetry
    if re.search(r"\b(?:hardware|system\s*stats|stats|telemetry|cpu|gpu|ram|memory|battery|performance)\b", cmd):
        return VoiceCommand("show_hardware", {}, raw_text=raw_text, cleaned_text=cmd)

    # 8. Timer / Stopwatch
    if re.search(r"\b(?:pause|stop)\s+(?:the\s+)?(?:timer|stopwatch)\b", cmd):
        return VoiceCommand("pause_timer", {}, raw_text=raw_text, cleaned_text=cmd)
    if re.search(r"\bstart\s+(?:the\s+)?(?:timer|stopwatch)\b", cmd):
        return VoiceCommand("start_timer", {}, raw_text=raw_text, cleaned_text=cmd)
    if re.search(r"\b(?:timer|stopwatch)\b", cmd):
        return VoiceCommand("open_timer", {}, raw_text=raw_text, cleaned_text=cmd)

    # 9. Music / Media
    if re.search(r"\b(?:next\s+(?:song|track|music)|skip\s+(?:song|track)?)\b", cmd):
        return VoiceCommand("media_next", {}, raw_text=raw_text, cleaned_text=cmd)
    if re.search(r"\b(?:previous|prev|last)\s+(?:song|track|music)\b", cmd):
        return VoiceCommand("media_prev", {}, raw_text=raw_text, cleaned_text=cmd)
    if cmd in ("play", "pause", "resume", "play music", "pause music", "toggle music", "play pause", "stop music"):
        return VoiceCommand("media_play_pause", {}, raw_text=raw_text, cleaned_text=cmd)
    if re.search(r"\b(?:music|media|spotify|player|song)\b", cmd):
        return VoiceCommand("show_media", {}, raw_text=raw_text, cleaned_text=cmd)

    # 10. Calendar
    if re.search(r"\b(?:calendar|schedule|events?|date)\b", cmd):
        return VoiceCommand("show_calendar", {}, raw_text=raw_text, cleaned_text=cmd)

    # 11. Ticky Drop ("Ticky drop", "Ticky share", "Ticky send file") & Bucket
    if re.search(r"\b(?:ticky\s*drop|drop\s*share|send\s*files?|share\s*files?|transfer)\b", cmd) or cmd == "drop" or cmd == "share":
        return VoiceCommand("show_ticky_drop", {}, raw_text=raw_text, cleaned_text=cmd)

    # 11b. Bucket
    if re.search(r"\b(?:bucket|drop\s*box|dropped\s*files?|shelf)\b", cmd):
        return VoiceCommand("show_bucket", {}, raw_text=raw_text, cleaned_text=cmd)

    # 12. AI Chat
    m_ask = re.match(r"^(?:ask(?:\s+ai)?)\s+(.+)$", cmd)
    if m_ask:
        return VoiceCommand("ask_ai", {"query": m_ask.group(1).strip()}, raw_text=raw_text, cleaned_text=cmd)
    if re.search(r"\b(?:ai\s*chat|chat|assistant|ask)\b", cmd):
        return VoiceCommand("show_ai_chat", {}, raw_text=raw_text, cleaned_text=cmd)

    # 13. App Search ("open chrome", "search spotify")
    m_app = re.match(r"^(?:launch|search\s+apps?|app\s+search|search\s+for)\s*(.*)$", cmd)
    if m_app:
        return VoiceCommand("app_search", {"query": m_app.group(1).strip()}, raw_text=raw_text, cleaned_text=cmd)

    # 14. Dashboard / Home / Collapse
    if re.search(r"\b(?:dashboard|home|main\s*view)\b", cmd):
        return VoiceCommand("show_dashboard", {}, raw_text=raw_text, cleaned_text=cmd)
    if cmd in ("close", "hide", "collapse", "exit", "cancel", "never mind", "nevermind", "go away", "dismiss"):
        return VoiceCommand("collapse", {}, raw_text=raw_text, cleaned_text=cmd)

    # 15. Open-ended questions -> hand to Ticky AI instead of doing nothing.
    # This is what makes "what's this about?", "how do I set this up?" and
    # "read this" work as voice queries. Deterministic commands above always win.
    if len(cmd.split()) >= 2 and re.search(
        r"\b(?:what|why|how|when|where|who|explain|describe|read|tell|summari[sz]e|translate|setup|set up|about)\b",
        cmd,
    ):
        query = re.sub(r"^(?:ticky|sticky|kitty|tiky|tacky)\s+", "", (raw_text or "").strip(), flags=re.I)
        query = query.strip() or raw_text.strip()
        return VoiceCommand("ask_ai", {"query": query}, raw_text=raw_text, cleaned_text=cmd)

    return None


def parse_voice_command(
    raw_text: str,
    require_wake_word: bool = True,
    now: Optional[datetime.datetime] = None,
) -> Optional[VoiceCommand]:
    """
    Parse spoken transcription into a structured VoiceCommand, or None.

    When require_wake_word=True (passive listening):
      - Rejects Whisper hallucinations & casual sentences.
      - Accepts strict 'Ticky' phonetic variants + any known command.
      - Accepts soft phonetic variants ('sticky time', 'hey tick tasks') ONLY when they
        resolve to a recognized command or are preceded by a greeting.
    When require_wake_word=False (push-to-command hotkey):
      - Strips 'Ticky' if spoken, otherwise parses the command directly.
    """
    norm = _normalize_text(raw_text)
    if _is_hallucination(norm):
        return None

    remainder, is_strict = strip_wake_word(norm)
    if require_wake_word:
        if remainder is None:
            return None
        # A soft wake-word substitution ("sticky", "kitty", ...) is only trusted when
        # it was greeted ("hey sticky ...") or the body is more specific than a single
        # generic noun. Otherwise ordinary conversation can fire commands.
        body_words = remainder.split()
        if not is_strict and len(body_words) == 1 and body_words[0] in AMBIGUOUS_BARE_INTENTS:
            return None
        parsed = _parse_intent_body(remainder, raw_text=raw_text, now=now)
        if parsed is not None:
            return parsed
        return None

    # Push-to-command mode (hotkey): optional wake-word
    body = remainder if remainder is not None else norm
    return _parse_intent_body(body, raw_text=raw_text, now=now)
