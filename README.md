# Ticky — Premium Desktop Companion for Windows

[![Version](https://img.shields.io/badge/version-1.3.9-00E5FF.svg?style=flat-square)](https://github.com/Tony-Mrxz/Ticky-Dev/releases/latest)
[![Platform](https://img.shields.io/badge/platform-Windows%2010%20%7C%2011%20x64-0078D4.svg?style=flat-square)](https://github.com/Tony-Mrxz/Ticky-Dev)
[![Python](https://img.shields.io/badge/python-3.14-3776AB.svg?style=flat-square)](https://www.python.org/)
[![Framework](https://img.shields.io/badge/UI-PySide6%20%2F%20Qt-41CD52.svg?style=flat-square)](https://www.qt.io/)

**Ticky** is a fluid, modern, and intelligent desktop companion built natively for Windows. Designed around a responsive dynamic notch concept, Ticky introduces an interactive **Dynamic Island** and **Top Notch** directly to your desktop, blending daily task tracking, live hardware telemetry, atmospheric weather, calendar awareness, media controls, and AI chat into a clean, distraction-free overlay.

Developed by **Tony Mrxz**.

---

## 🌟 Key Features

### 🏝️ Dynamic Island & Top Notch
- **Dual Placement Modes**: Choose between **Dynamic Island** (floating pill hovering elegantly below the display bezel) or **Top Notch** (anchored flush to the top edge).
- **Multi-State Fluid Dynamics**:
  - **State 1 (Idle)**: Ultra-compact status pill showing live time, date, and animated status expressions.
  - **State 2 (Hover Expansion)**: Automatically expands on hover into an interactive multi-page workspace.
- **Smart Idle Translucency (Ghost Island)**:
  - Fades to a discrete translucent glass state during periods of inactivity (configurable in Settings: 30s, 1m, 2m, 5m, or Off).
  - Wakes back to full opacity instantly on mouse hover, random task peeks, time announcements, or active reminder alerts.
- **High-Contrast Border Outline**: Dynamically balanced border brightness maintains crisp separation and visibility across both vibrant wallpapers and jet-black backgrounds.

- **Multi-Page Interactive Carousel**: Slide between **Tasks & Action Hub**, **Live Weather & Festivals**, and **System Telemetry & Mem Reduct** with one-click **Gaming Mode** and quick action buttons for **Add**, **Drop Bucket**, **Quick Screen Capture**, and **Ticky Drop**.
- **Ticky Drop (Phone ↔ PC over Wi-Fi)**: Scan a QR code (or toggle Windows Mobile Hotspot + Wi-Fi QR) to transfer files at lossless quality via HTTP 206 streaming and 4 MB chunked uploads, with a **Send / Receive** mode toggle and **Accept / Decline** consent prompt.
- **Quick Screen Capture**: Drag-select any screen region from the dashboard header to copy to clipboard and save directly into Drop Bucket.
- **Gaming Mode & Pre-Game Boost**: Automatic fullscreen game detection plus a dashboard Gaming Mode toggle and optional Pre-Game Boost memory trim in Settings.
- **Bluetooth & Charger Notch Alerts**: Live notch notifications showing Bluetooth device name + battery icon charge level, plus AC charger connection status.

### ⏱️ Compact Floating Timer
- Streamlined floating timer pill with pause, resume, and reset controls.
- Optimized 50px height with balanced vertical spacing and adaptive width to keep your focus unobstructed.

### 🤖 Local & Cloud AI Assistant
- Integrated AI conversational companion supporting both local Ollama models and cloud AI providers.
- **Offline Voice Dictation**: Bundled with OpenAI's Whisper `base.en` speech recognition model, providing zero-latency speech-to-text with no cloud dependencies or subscriptions.

### 📅 Integrated Calendar & Reminders
- Compact, fluid monthly calendar with quick date selection, day-of-week highlights, and schedule integration.
- Custom desktop notifications and periodic task reminders that wake the Dynamic Island when action is required.

### 🎵 Media & Spotify Integration
- Embedded media controls with seekable timeline scrubbing, album metadata, and rotating vinyl cover art.

### 🛡️ Privacy & Streaming Protection
- **Window Capture Exclusion**: Automatically hide Ticky from OBS, Discord screenshares, and screen recordings via native Windows Graphics Capture API hooks.

---

## 🛠️ Tech Stack & Architecture

- **Core**: Python 3.14 + PySide6 (Qt 6 for Python)
- **Styling**: Custom QSS (Qt Style Sheets) hierarchy combined with real-time `QPainter` antialiased rendering and `QPropertyAnimation` dynamics.
- **Speech Engine**: OpenAI Whisper (`base.en`) running via direct C++/PyTorch bindings.
- **System APIs**: Windows `win32gui`, ctypes `user32` / `dwmapi` window attributes, and registry hooks for system startup.
- **Packaging Pipeline**: PyInstaller (onedir compilation) bundled into a standalone per-user installer via Inno Setup 6.

---

## 🚀 Installation

### Windows Installer (Recommended)
Download the latest `Ticky-Setup-1.3.9.exe` from [Releases](https://github.com/Tony-Mrxz/Ticky-Dev/releases/latest).

1. Run `Ticky-Setup-1.3.9.exe`.
2. Installs per-user into `%LOCALAPPDATA%\Programs\Ticky` (no administrator privileges required).
3. Completely self-contained: bundles the Python runtime, all Qt libraries, and the offline Whisper speech model.
4. Auto-update checks seamlessly alert you when newer builds are released.

---

## 💻 Building from Source

### Prerequisites
- Python 3.14+ (or 3.11+)
- Git
- [Inno Setup 6](https://jrsoftware.org/isinfo.php) (optional, for compiling the setup installer)

### Setup Virtual Environment
```powershell
# Clone the repository
git clone https://github.com/Tony-Mrxz/Ticky-Dev.git
cd Ticky-Dev

# Create and activate virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# Install dependencies
pip install -r requirements.txt
```

### Run Locally
```powershell
python main.py
```

### Compile Binary & Installer
```powershell
# Build standalone onedir bundle & installer
.\build_installer.ps1

# Fast build (skips packaging the 141 MB Whisper speech model):
.\build_installer.ps1 -SkipModel

# Skip initial smoke launch check:
.\build_installer.ps1 -SkipSmoke
```
The compiled installer will be written to `installer\output\Ticky-Setup-1.3.9.exe`.

---

## ⚙️ Configuration

Ticky stores user settings, custom themes, hotkeys, and task lists in your user profile:
```
~/.ticky_config.json
```
Settings are preserved across updates and clean uninstalls.

Key configurable options include:
- `notch_position`: `"dynamic_island"` (default) or `"top_notch"`
- `idle_translucent_timeout`: Seconds before inactivity fade (`60` default, `0` to disable)
- `dynamic_island_offset`: Vertical floating offset in pixels (`14` default)
- `stay_on_top`: Pinning behavior
- `hide_while_streaming`: Windows capture exclusion toggle

---

## 📜 What's New in v1.3.9

- **Visibility & Idle Notch Hotfix**:
  - Fixed unexpected auto-hiding on Windows desktops caused by Gaming Mode treating `QUNS_BUSY` / frameless desktop apps as fullscreen games (`gaming_mode_auto` now defaults to opt-in `False` and excludes browsers, IDEs, terminals, and Windows shell overlays).
  - Removed the stray dot on the idle notch interface (`_unread_agent_alert` idle dot) and prevented empty-text typing caret slivers during fade-out.

### Previous: v1.3.8

- **Ticky Agent Bridge (Background AI Control Center)**:
  - Connects **Antigravity**, **Claude Code**, **OpenCode**, **Qoder**, and custom user-linked agents via an authenticated local HTTP loopback bridge (`--ticky-hook`, `--ticky-mcp`, and webhooks).
  - Surfaces **Task Completed** summaries with a 1-click **`Switch`** button back to the agent's window, blocking **`Allow` / `Deny`** permission prompts, and 1-tap choice chips / inline text replies directly inside the notch with agent brand SVG emblems.
  - Added the **Settings → Agent Bridge** page with one-click hook linkers (`~/.gemini/config/hooks.json` & `~/.claude/settings.json`), copyable MCP/hook configs, custom agent linking, and live preview test buttons.
  - Active Agent Bridge cards and HUD toasts preempt idle typing echo cleanly so notifications never get swallowed while typing.
- **Notch Volume HUD (Suppresses Windows Flyout)**:
  - Intercepts `VK_VOLUME_UP`, `VK_VOLUME_DOWN`, and `VK_VOLUME_MUTE` before Explorer draws the default Windows volume flyout, adjusting Core Audio master volume directly and rendering a compact Dynamic Island volume pill (`Notch Volume HUD` toggle in Settings) with flicker-free key spam handling.
- **Display Brightness Subpage & Bounded Action Box**:
  - Grouped **Game Mode**, **Brightness**, **Bucket**, **Quick Screen Capture**, and **Ticky Drop** into a single bounded action box to the left of the clock in the dashboard header.
  - Clicking **Brightness** opens an interactive horizontal brightness slider subpage backed by WMI (laptops) and DDC/CI (`dxva2.dll`, external monitors).

### Previous: v1.3.7

- **Ticky Drop — Zero-App Phone ↔ PC File Transfer**:
  - Built-in local HTTP server with QR code pairing (plus optional Windows Mobile Hotspot toggle & Wi-Fi auto-connect QR).
  - Supports lossless PC → Phone streaming downloads (`HTTP 206 Range`, zero size cap) and Phone → PC 4 MB chunked uploads (up to 2 GiB + free-disk headroom check), clipboard text sharing, and one-click Bucket import.
  - Segmented **Send / Receive** toggle inside the notch with an incoming **Accept / Decline** consent prompt showing total file count and size, plus server-side `HTTP 403` blocking if declined.
- **Quick Screen Capture**:
  - Added a dedicated crosshair capture button beside Bucket in the dashboard header to freeze the screen, drag-select any region, copy it to clipboard, and stage it straight into Drop Bucket.
- **Gaming Mode & Pre-Game Boost**:
  - Detects fullscreen games cleanly via native Windows APIs alongside a dashboard Gaming Mode toggle (`Ctrl`/quick pill + Hardware tab), optional Pre-Game Boost RAM trim toggle in Settings, and Hardware Monitor polish.
- **Bluetooth & Charger Notch Notifications**:
  - Displays clean toast alerts in the notch when Bluetooth devices connect (with device name and live battery percentage gauge) and when a laptop charger is plugged or unplugged.
- **Calligraphic Startup Greeting & Icon Polish**:
  - Displays a smooth animated `"Hello"` (`Freehand` font) on startup before the idle eyes appear, plus enlarged 20px dashboard header icons and clean HTTP keep-alive disconnect handling (`WinError 10054`).
- **Packaged Whisper VAD Hotfix**:
  - Bundled `faster_whisper` package data (`silero_vad_v6.onnx`) inside `Ticky.spec` and added an automatic `vad_filter=False` fallback in `WhisperWorkerThread` so voice commands and dictation work reliably in the packaged `.exe`.

### Previous: v1.3.6

- **Voice Commands (`"Ticky ..."` Wake Word & `Alt+V`)**:
  - Hands-free offline wake-word control powered by your already-warm Whisper `base.en` model (zero extra RAM, near-zero idle CPU via RMS gating + circular pre-roll buffer) plus `Alt+V` push-to-command shortcut.
  - Supports `"Ticky time"`, `"Ticky show tasks"`, `"Ticky add task ..."`, `"Ticky set alarm at 7:30 PM"`, `"Ticky remind me in 15 minutes ..."`, `"Ticky weather"`, `"Ticky notes"`, `"Ticky music"`, `"Ticky calendar"`, `"Ticky bucket"`, `"Ticky hardware"`, and `"Ticky close"`.
  - Voice-opened temporary views automatically restore back to whatever exact notch state was active before (translucent idle, opaque idle, running timer, weather, etc.), unless hovered.
- **Live Synced Lyrics in the Notch Media Player**:
  - Added a dedicated Lyrics toggle button right beside media controls using free LRCLIB, NetEase Cloud Music, and Lyrics.ovh providers.
  - Shows a smooth 3-line view (previous, active brightened center line, next) with a silky vertical slide + crossfade animation.
  - Hovering over the album cover controls Play/Pause, with matching-width Previous/Next buttons directly below the artwork.
  - Automatic Spotify-style **Tenglish / Hinglish / Romanized** transliteration (`EN`) by default with a 1-click **`EN` / `OR`** script toggle and crisp `Nirmala UI` Indic OpenType shaping.

### Previous: v1.3.5
- Bucket Shelf drag & drop in/out, Hardware Telemetry persistent worker fix, Upcoming Reminders count on Dashboard, Dynamic Island as default, and Smart Idle Translucency.

---

## 📄 License & Credits

Designed and developed by **Tony Mrxz** ([@Tony-Mrxz](https://github.com/Tony-Mrxz)).  
All rights reserved.
