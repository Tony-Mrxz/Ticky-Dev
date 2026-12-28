import os
import json

CONFIG_FILE = os.path.expanduser("~/.ticky_config.json")

def load_config():
    """Load all config parameters as a dictionary."""
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, 'r') as f:
                return json.load(f)
        except Exception:
            pass
    return {}

def save_config(config_data):
    """Save/update config parameters."""
    try:
        current = load_config()
        current.update(config_data)
        with open(CONFIG_FILE, 'w') as f:
            json.dump(current, f, indent=4)
    except Exception:
        pass

def load_position(default_x=100, default_y=100):
    """Load the window position (x, y) from configuration."""
    data = load_config()
    return data.get("x", default_x), data.get("y", default_y)

def save_position(x, y):
    """Save the window position (x, y) to configuration."""
    save_config({"x": x, "y": y})

def load_always_on_top(default_value=True):
    """Load the always_on_top boolean setting."""
    return load_config().get("always_on_top", default_value)

def save_always_on_top(value):
    """Save the always_on_top boolean setting."""
    save_config({"always_on_top": value})

def load_accent_color(default_hex="#0A84FF"):
    """Load the accent color hex value."""
    return load_config().get("accent_color", default_hex)

def save_accent_color(value):
    """Save the accent color hex value."""
    save_config({"accent_color": value})

def load_use_24h(default_value=True):
    """Load whether to use 24-hour clock format."""
    return load_config().get("use_24h", default_value)

def save_use_24h(value):
    """Save whether to use 24-hour clock format."""
    save_config({"use_24h": value})

def load_show_date(default_value=True):
    """Load whether to display the date."""
    return load_config().get("show_date", default_value)

def save_show_date(value):
    """Save whether to display the date."""
    save_config({"show_date": value})

def load_task_font_size(default_value=13):
    """Load task font size."""
    return load_config().get("task_font_size", default_value)

def save_task_font_size(value):
    """Save task font size."""
    save_config({"task_font_size": value})

def load_pin_position(default_value=False):
    """Load whether main window position dragging is pinned/locked."""
    return load_config().get("pin_position", default_value)

def save_pin_position(value):
    """Save whether main window position dragging is pinned/locked."""
    save_config({"pin_position": value})

def load_spotify_credentials():
    """Load Spotify API Client ID and Secret."""
    data = load_config()
    return data.get("spotify_client_id", ""), data.get("spotify_client_secret", "")

def save_spotify_credentials(client_id, client_secret):
    """Save Spotify API Client ID and Secret."""
    save_config({
        "spotify_client_id": client_id,
        "spotify_client_secret": client_secret
    })

def load_spotify_tokens():
    """Load saved access and refresh tokens."""
    data = load_config()
    return data.get("spotify_access_token", ""), data.get("spotify_refresh_token", "")

def save_spotify_tokens(access_token, refresh_token):
    """Save access and refresh tokens."""
    save_config({
        "spotify_access_token": access_token,
        "spotify_refresh_token": refresh_token
    })

def load_spotify_demo_mode(default_value=False):
    """Load whether Spotify demo mode is enabled."""
    return load_config().get("spotify_demo_mode", default_value)

def save_spotify_demo_mode(value):
    """Save whether Spotify demo mode is enabled."""
    save_config({"spotify_demo_mode": value})

def load_spotify_backend_mode(default_value="gsmtc"):
    """Load Spotify backend mode ('gsmtc' or 'api')."""
    return load_config().get("spotify_backend_mode", default_value)

def save_spotify_backend_mode(value):
    """Save Spotify backend mode ('gsmtc' or 'api')."""
    save_config({"spotify_backend_mode": value})

def load_theme(default_value="Amoled Pure"):
    """Load the selected UI color theme name."""
    return load_config().get("ui_theme", default_value)

def save_theme(value):
    """Save the selected UI color theme name."""
    save_config({"ui_theme": value})

def load_tasks():
    """Load the list of active tasks."""
    tasks = load_config().get("tasks")
    if tasks is None or tasks == ["Ticky!"]:
        return ["Explore Ticky!"]
    return tasks

def save_tasks(tasks_list):
    """Save the list of active tasks."""
    save_config({"tasks": tasks_list})

def load_font_family(default_value="DM Sans"):
    """Load the selected font family."""
    return load_config().get("font_family", default_value)

def save_font_family(value):
    """Save the selected font family."""
    save_config({"font_family": value})

def load_clock_weight(default_value="700"):
    """Load the clock font weight."""
    return load_config().get("clock_weight", default_value)

def save_clock_weight(value):
    """Save the clock font weight."""
    save_config({"clock_weight": value})

def load_show_seconds(default_value=True):
    """Load whether to show seconds on clock."""
    return load_config().get("show_seconds", default_value)

def save_show_seconds(value):
    """Save whether to show seconds on clock."""
    save_config({"show_seconds": value})

def load_clock_style(default_value="neon"):
    """Load the selected clock display style (retired styles fall back to the default)."""
    value = load_config().get("clock_style", default_value)
    return value if value in ("classic", "casio", "minimal", "neon") else default_value

def save_clock_style(value):
    """Save the selected clock display style."""
    save_config({"clock_style": value})

def load_clock_box_bg(default_value=False):
    """Load whether to show the glass background box behind the clock."""
    return load_config().get("clock_box_bg", default_value)

def save_clock_box_bg(value):
    """Save whether to show the glass background box behind the clock."""
    save_config({"clock_box_bg": value})

def load_stick_on_desktop(default_value=False):
    """Load whether stick on desktop mode is enabled."""
    return load_config().get("stick_on_desktop", default_value)

def save_stick_on_desktop(value):
    """Save whether stick on desktop mode is enabled."""
    save_config({"stick_on_desktop": value})

def load_minimize_on_idle(default_value=False):
    """Load whether to minimize the widget on user idle."""
    return load_config().get("minimize_on_idle", default_value)

def save_minimize_on_idle(value):
    """Save whether to minimize the widget on user idle."""
    save_config({"minimize_on_idle": value})

def load_idle_minutes(default_value=5):
    """Load the number of minutes of idle time before minimizing."""
    return load_config().get("idle_minutes", default_value)

def save_idle_minutes(value):
    """Save the number of minutes of idle time before minimizing."""
    save_config({"idle_minutes": value})

def load_start_on_startup(default_value=True):
    """Load whether Ticky should start automatically on Windows startup."""
    return load_config().get("start_on_startup", default_value)

def save_start_on_startup(value):
    """Save whether Ticky should start automatically on Windows startup."""
    save_config({"start_on_startup": value})

def load_gemini_api_key():
    """Load saved Gemini API Key."""
    return load_config().get("gemini_api_key", "")

def save_gemini_api_key(api_key):
    """Save Gemini API Key."""
    save_config({"gemini_api_key": api_key})

def load_ai_provider(default_value="Gemini"):
    """Load selected AI Provider."""
    return load_config().get("ai_provider", default_value)

def save_ai_provider(value):
    """Save selected AI Provider."""
    save_config({"ai_provider": value})

def load_ai_api_key():
    """Load saved AI API Key (falls back to Gemini API key for backward compatibility)."""
    data = load_config()
    return data.get("ai_api_key", data.get("gemini_api_key", ""))

def save_ai_api_key(value):
    """Save AI API Key."""
    save_config({"ai_api_key": value})

def load_ai_model(default_value="gemini-1.5-flash"):
    """Load selected AI Model."""
    return load_config().get("ai_model", default_value)

def save_ai_model(value):
    """Save selected AI Model."""
    save_config({"ai_model": value})

# Providers that talk to a local OpenAI-compatible server instead of a cloud API.
LOCAL_AI_PROVIDERS = {
    "Ollama": "http://localhost:11434",
    "LM Studio": "http://localhost:1234",
    "Custom (OpenAI-compatible)": "http://localhost:8080",
}

def is_local_ai_provider(provider):
    """True when the provider runs against a user-hosted server (no API key)."""
    name = (provider or "").strip().casefold()
    return any(name == known.casefold() for known in LOCAL_AI_PROVIDERS)

def load_local_llm_url(provider):
    """Server base URL for a local provider; falls back to its well-known default."""
    default = LOCAL_AI_PROVIDERS.get((provider or "").strip(), "")
    saved = load_config().get("local_llm_urls", {}).get(provider, "")
    return (saved or default).rstrip("/")

def save_local_llm_url(provider, url):
    """Persist the server base URL for a local provider."""
    urls = load_config().get("local_llm_urls", {})
    urls[provider] = (url or "").strip().rstrip("/")
    save_config({"local_llm_urls": urls})

# --- Screen-aware answers -------------------------------------------------
# Screen capture is always on demand; these only tune the optional attachment.

def load_screen_awareness_enabled(default_value=True):
    """Whether on-demand screen attachments are allowed in AI chats."""
    return bool(load_config().get("screen_awareness_enabled", default_value))


def save_screen_awareness_enabled(value):
    save_config({"screen_awareness_enabled": bool(value)})


def load_screen_max_width(default_value=960):
    """Maximum screenshot width. Smaller = cheaper on low-end CPUs."""
    try:
        return max(640, int(load_config().get("screen_max_width", default_value)))
    except (TypeError, ValueError):
        return default_value


def save_screen_max_width(value):
    save_config({"screen_max_width": int(value)})


def load_screen_blocklist(default_value=None):
    """Window titles/apps that must never be captured."""
    if default_value is None:
        default_value = [
            "password", "keepass", "bitwarden", "1password",
            "credential", "vault", "bank",
        ]
    saved = load_config().get("screen_blocklist", None)
    return saved if isinstance(saved, list) else list(default_value)


def save_screen_blocklist(values):
    save_config({"screen_blocklist": [str(v).lower() for v in (values or [])]})


def load_mic_device_id(default_value=""):
    """Load preferred microphone device id for voice dictation (empty = system default)."""
    return load_config().get("mic_device_id", default_value)

def save_mic_device_id(value):
    """Save preferred microphone device id for voice dictation."""
    save_config({"mic_device_id": value})

def load_shortcuts(default_shortcuts=None):
    """Load keyboard shortcuts mapping. Default includes Alt+T, Alt+Q, Alt+D, Alt+W, Alt+V, and Alt+G."""
    if default_shortcuts is None:
        default_shortcuts = {
            "toggle_window": "Alt+T",
            "new_task": "Alt+Q",
            "voice_dictation": "Alt+D",
            "app_search": "Alt+W",
            "voice_command": "Alt+V",
            "gaming_mode": "Alt+G",
        }
    data = load_config()
    saved = data.get("shortcuts", {})
    merged = default_shortcuts.copy()
    merged.update(saved)
    return merged

def save_shortcuts(shortcuts):
    """Save keyboard shortcuts mapping."""
    save_config({"shortcuts": shortcuts})

def load_notes():
    """Load the list of active notes/notepads."""
    return load_config().get("notes", [])

def save_notes(notes_list):
    """Save the list of active notes/notepads."""
    save_config({"notes": notes_list})

def load_reminders():
    """Load the list of active reminders."""
    return load_config().get("reminders", [])

def save_reminders(reminders_list):
    """Save the list of active reminders."""
    save_config({"reminders": reminders_list})

def load_events():
    """Load user-created calendar events ({id, title, date, time})."""
    return load_config().get("events", [])

def save_events(events_list):
    """Save user-created calendar events."""
    save_config({"events": events_list})

def load_hide_while_streaming(default_value=False):
    """Load whether hide while streaming mode is enabled."""
    return load_config().get("hide_while_streaming", default_value)

def save_hide_while_streaming(value):
    """Save whether hide while streaming mode is enabled."""
    save_config({"hide_while_streaming": value})

def load_ui_style(default_value="notch"):
    """Load the selected UI style mode. Classic floating window is retired; Notch is the only UI."""
    return "notch"

def save_ui_style(value):
    """Deprecated: UI style is locked to the Notch; kept so old callers are harmless."""
    pass

def load_onboarding_version(default_value=0):
    """Highest onboarding flow version the user has completed (0 = never)."""
    try:
        return int(load_config().get("onboarding_version", default_value))
    except (TypeError, ValueError):
        return default_value

def save_onboarding_version(value):
    """Record that the onboarding flow of this version has been completed."""
    save_config({"onboarding_version": int(value)})

def load_check_for_updates(default_value=True):
    """Load whether Ticky asks GitHub for a newer release shortly after startup."""
    return load_config().get("check_for_updates", default_value)

def save_check_for_updates(value):
    """Save whether Ticky asks GitHub for a newer release shortly after startup."""
    save_config({"check_for_updates": bool(value)})

def load_weather_city(default_value=""):
    """Load manually configured weather city (empty string means auto-detect via IP)."""
    return load_config().get("weather_city", default_value)

def save_weather_city(city_str):
    """Save manually configured weather city."""
    save_config({"weather_city": city_str.strip()})

def load_weather_unit(default_value="C"):
    """Load weather temperature unit: 'C' (Celsius) or 'F' (Fahrenheit)."""
    return load_config().get("weather_unit", default_value)

def save_weather_unit(value):
    """Save weather temperature unit ('C' or 'F')."""
    save_config({"weather_unit": value})

def load_weather_location():
    """Load saved weather location dict with city, lat, lon, etc."""
    return load_config().get("weather_location", None)

def save_weather_location(location_data):
    """Save cached or user-configured weather location."""
    save_config({"weather_location": location_data})

def load_hardware_show_top_consumers(default_value=False):
    """Load whether to show top resource consumers in notch hardware stage (default: False)."""
    return load_config().get("hardware_show_top_consumers", default_value)

def save_hardware_show_top_consumers(value: bool):
    """Save whether to show top resource consumers in notch hardware stage."""
    save_config({"hardware_show_top_consumers": bool(value)})


def load_notch_position(default_value="dynamic_island"):
    """Position mode for the notch: 'dynamic_island' (floating below top edge) or 'top_notch' (flush to top edge)."""
    return load_config().get("notch_position", default_value)


def save_notch_position(value: str):
    """Save notch position mode: 'dynamic_island' or 'top_notch'."""
    save_config({"notch_position": str(value)})


def load_dynamic_island_offset(default_value=14):
    """Vertical margin in pixels from screen top when in Dynamic Island mode."""
    try:
        return int(load_config().get("dynamic_island_offset", default_value))
    except (TypeError, ValueError):
        return default_value


def save_dynamic_island_offset(value: int):
    """Save vertical margin in pixels from screen top when in Dynamic Island mode."""
    save_config({"dynamic_island_offset": int(value)})


def load_idle_translucent_timeout(default_value=60):
    """Seconds of notch inactivity before fading into translucent idle state. 0 means disabled."""
    try:
        return int(load_config().get("idle_translucent_timeout", default_value))
    except (TypeError, ValueError):
        return default_value


def save_idle_translucent_timeout(value: int):
    """Save seconds of notch inactivity before fading into translucent idle state."""
    save_config({"idle_translucent_timeout": int(value)})


NOTCH_SHORTCUT_SLOTS = 6


def load_notch_shortcuts():
    """Load the notch dashboard shortcut tiles as exactly NOTCH_SHORTCUT_SLOTS {label, url} dicts."""
    raw = load_config().get("notch_shortcuts", [])
    slots = []
    if isinstance(raw, list):
        for item in raw:
            if not isinstance(item, dict):
                continue
            label = str(item.get("label", "")).strip()
            url = str(item.get("url", "")).strip()
            if label or url:
                slots.append({"label": label, "url": url})
    while len(slots) < NOTCH_SHORTCUT_SLOTS:
        slots.append({"label": "", "url": ""})
    return slots[:NOTCH_SHORTCUT_SLOTS]


def save_notch_shortcuts(shortcuts_list):
    """Save the notch dashboard shortcut tiles."""
    save_config({"notch_shortcuts": list(shortcuts_list or [])[:NOTCH_SHORTCUT_SLOTS]})


def load_voice_commands_enabled(default_value=True):
    """Load whether Ticky voice commands are enabled."""
    return bool(load_config().get("voice_commands_enabled", default_value))


def save_voice_commands_enabled(value: bool):
    """Save whether Ticky voice commands are enabled."""
    save_config({"voice_commands_enabled": bool(value)})


def load_voice_wake_word_enabled(default_value=True):
    """Load whether hands-free 'Ticky ...' wake-word listening is active in the background."""
    return bool(load_config().get("voice_wake_word_enabled", default_value))


def save_voice_wake_word_enabled(value: bool):
    """Save whether hands-free 'Ticky ...' wake-word listening is active in the background."""
    save_config({"voice_wake_word_enabled": bool(value)})


def load_gaming_mode_enabled(default_value=False):
    """Load manual Gaming Mode override state."""
    return bool(load_config().get("gaming_mode_enabled", default_value))


def save_gaming_mode_enabled(value: bool):
    """Save manual Gaming Mode override state."""
    save_config({"gaming_mode_enabled": bool(value)})


def load_gaming_mode_auto(default_value=False):
    """Load whether fullscreen games automatically trigger Gaming Mode."""
    return bool(load_config().get("gaming_mode_auto", default_value))


def save_gaming_mode_auto(value: bool):
    """Save whether fullscreen games automatically trigger Gaming Mode."""
    save_config({"gaming_mode_auto": bool(value)})


def load_gaming_mode_style(default_value="silent"):
    """Load Gaming Mode display style: 'silent' or 'mini_hud'."""
    val = str(load_config().get("gaming_mode_style", default_value) or default_value).strip().lower()
    return val if val in ("silent", "mini_hud") else "silent"


def save_gaming_mode_style(value: str):
    """Save Gaming Mode display style ('silent' or 'mini_hud')."""
    val = value if value in ("silent", "mini_hud") else "silent"
    save_config({"gaming_mode_style": val})


def load_gaming_mode_pre_boost(default_value=False):
    """Load whether entering Gaming Mode triggers Mem Reduct RAM cleanup."""
    return bool(load_config().get("gaming_mode_pre_boost", default_value))


def save_gaming_mode_pre_boost(value: bool):
    """Save whether entering Gaming Mode triggers Mem Reduct RAM cleanup."""
    save_config({"gaming_mode_pre_boost": bool(value)})


def load_idle_typing_echo_enabled(default_value=True):
    """Load whether typing echoes characters into the idle notch."""
    return bool(load_config().get("idle_typing_echo_enabled", default_value))


def save_idle_typing_echo_enabled(value: bool):
    """Save whether typing echoes characters into the idle notch."""
    save_config({"idle_typing_echo_enabled": bool(value)})


def load_startup_hello_enabled(default_value=True):
    """Load whether Ticky plays the Freehand 'Hello' greeting after startup."""
    return bool(load_config().get("startup_hello_enabled", default_value))


def save_startup_hello_enabled(value: bool):
    """Save whether Ticky plays the Freehand 'Hello' greeting after startup."""
    save_config({"startup_hello_enabled": bool(value)})


def load_device_notifications_enabled(default_value=True):
    """Load whether Bluetooth and Charger notifications appear in the notch."""
    return bool(load_config().get("device_notifications_enabled", default_value))


def save_device_notifications_enabled(value: bool):
    """Save whether Bluetooth and Charger notifications appear in the notch."""
    save_config({"device_notifications_enabled": bool(value)})


def load_volume_hud_enabled(default_value=True):
    """Load whether Ticky intercepts system volume keys to show its own notch HUD."""
    return bool(load_config().get("volume_hud_enabled", default_value))


def save_volume_hud_enabled(value: bool):
    """Save whether Ticky intercepts system volume keys to show its own notch HUD."""
    save_config({"volume_hud_enabled": bool(value)})


DEFAULT_AGENT_BRIDGE_PRESETS = {
    "antigravity": {"enabled": True, "notify_done": True, "gate_permissions": True, "alert_input": True},
    "claude_code": {"enabled": True, "notify_done": True, "gate_permissions": True, "alert_input": True},
    "opencode": {"enabled": True, "notify_done": True, "gate_permissions": True, "alert_input": True},
    "qoder": {"enabled": True, "notify_done": True, "gate_permissions": True, "alert_input": True},
}


def load_agent_bridge_enabled(default_value=True):
    """Load whether Ticky's local Agent Bridge HTTP server is enabled."""
    return bool(load_config().get("agent_bridge_enabled", default_value))


def save_agent_bridge_enabled(value: bool):
    save_config({"agent_bridge_enabled": bool(value)})


def load_agent_bridge_presets():
    """Load per-agent preset flags for Antigravity, Claude Code, OpenCode, and Qoder."""
    saved = load_config().get("agent_bridge_presets", {})
    out = {k: dict(v) for k, v in DEFAULT_AGENT_BRIDGE_PRESETS.items()}
    if isinstance(saved, dict):
        for k, v in saved.items():
            if k in out and isinstance(v, dict):
                for fk in ("enabled", "notify_done", "gate_permissions", "alert_input"):
                    if fk in v:
                        out[k][fk] = bool(v[fk])
    return out


def save_agent_bridge_presets(presets: dict):
    if isinstance(presets, dict):
        save_config({"agent_bridge_presets": presets})


def load_agent_bridge_custom_agents():
    """Load user-linked custom AI agents for Ticky Agent Bridge."""
    raw = load_config().get("agent_bridge_custom_agents", [])
    return list(raw) if isinstance(raw, list) else []


def save_agent_bridge_custom_agents(agents: list):
    save_config({"agent_bridge_custom_agents": list(agents or [])})





