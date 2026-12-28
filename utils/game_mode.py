"""
Windows Fullscreen / Game detector for Ticky Gaming Mode.

Uses shell32.SHQueryUserNotificationState() plus a lightweight borderless
fullscreen bounds check (excluding desktop/Explorer and Ticky's own windows)
to detect active games without hooking processes or polling heavy APIs.
"""

from __future__ import annotations

import ctypes
import os
import sys
import threading
from ctypes import wintypes

from PySide6.QtCore import QThread, Signal

# QUERY_USER_NOTIFICATION_STATE: only D3D exclusive fullscreen reliably means a game
_QUNS_RUNNING_D3D_FULL_SCREEN = 3

_DESKTOP_CLASSES = {"progman", "workerw", "shell_traywnd", "shell_secondarytraywnd"}
_NON_GAME_EXES = {
    "explorer.exe", "shellexperiencehost.exe", "searchhost.exe", "startmenuexperiencehost.exe",
    "applicationframehost.exe", "lockapp.exe",
    "chrome.exe", "msedge.exe", "brave.exe", "firefox.exe", "opera.exe", "vivaldi.exe", "arc.exe",
    "code.exe", "antigravity.exe", "cursor.exe", "qoder.exe", "windsurf.exe", "pycharm64.exe",
    "idea64.exe", "devenv.exe", "windowsterminal.exe", "cmd.exe", "powershell.exe", "pwsh.exe",
    "discord.exe", "spotify.exe", "slack.exe", "teams.exe", "ms-teams.exe", "zoom.exe",
    "obs64.exe", "vlc.exe", "mpv.exe",
}


if sys.platform == "win32":
    class _MONITORINFO(ctypes.Structure):
        _fields_ = [
            ("cbSize", wintypes.DWORD),
            ("rcMonitor", wintypes.RECT),
            ("rcWork", wintypes.RECT),
            ("dwFlags", wintypes.DWORD),
        ]

    _user32 = ctypes.windll.user32
    _shell32 = ctypes.windll.shell32
    _kernel32 = ctypes.windll.kernel32


def _process_exe_name(pid: int) -> str:
    if sys.platform != "win32" or not pid:
        return ""
    PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
    h_proc = _kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, wintypes.DWORD(pid))
    if not h_proc:
        return ""
    try:
        buf = ctypes.create_unicode_buffer(512)
        size = wintypes.DWORD(512)
        if _kernel32.QueryFullProcessImageNameW(h_proc, 0, buf, ctypes.byref(size)):
            return os.path.basename(buf.value).lower()
    except Exception:
        pass
    finally:
        _kernel32.CloseHandle(h_proc)
    return ""


def is_fullscreen_app_active() -> bool:
    """True only when an actual third-party fullscreen/exclusive game owns the foreground."""
    if sys.platform != "win32":
        return False

    try:
        hwnd = _user32.GetForegroundWindow()
        if not hwnd:
            return False

        # Never treat Ticky's own windows or the Windows desktop/taskbar/browsers/IDEs as a game
        pid = wintypes.DWORD()
        _user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if not pid.value or pid.value == os.getpid():
            return False

        cls_buf = ctypes.create_unicode_buffer(64)
        _user32.GetClassNameW(hwnd, cls_buf, 64)
        if cls_buf.value.strip().lower() in _DESKTOP_CLASSES:
            return False

        if _process_exe_name(int(pid.value)) in _NON_GAME_EXES:
            return False

        # 1. Direct3D exclusive fullscreen (ignore QUNS_BUSY / Presentation Mode)
        quns = ctypes.c_int(0)
        if _shell32.SHQueryUserNotificationState(ctypes.byref(quns)) == 0:
            if quns.value == _QUNS_RUNNING_D3D_FULL_SCREEN:
                return True

        # 2. True borderless fullscreen check (covering entire monitor with no caption or maximize box)
        if not _user32.IsWindowVisible(hwnd) or _user32.IsIconic(hwnd):
            return False

        rect = wintypes.RECT()
        if not _user32.GetWindowRect(hwnd, ctypes.byref(rect)):
            return False

        hmon = _user32.MonitorFromWindow(hwnd, 2)  # MONITOR_DEFAULTTONEAREST
        if not hmon:
            return False
        mi = _MONITORINFO()
        mi.cbSize = ctypes.sizeof(_MONITORINFO)
        if not _user32.GetMonitorInfoW(hmon, ctypes.byref(mi)):
            return False

        m = mi.rcMonitor
        covers_monitor = (
            rect.left <= m.left
            and rect.top <= m.top
            and rect.right >= m.right
            and rect.bottom >= m.bottom
        )
        if covers_monitor:
            GWL_STYLE = -16
            WS_CAPTION = 0x00C00000
            WS_MAXIMIZEBOX = 0x00010000
            style = _user32.GetWindowLongW(hwnd, GWL_STYLE)
            if (style & WS_CAPTION) != WS_CAPTION and (style & WS_MAXIMIZEBOX) == 0:
                return True
    except Exception:
        return False

    return False


def set_click_through(hwnd: int, enabled: bool) -> None:
    """Toggle Win32 WS_EX_TRANSPARENT so a Mini HUD overlay never intercepts clicks."""
    if sys.platform != "win32" or not hwnd:
        return
    try:
        GWL_EXSTYLE = -20
        WS_EX_TRANSPARENT = 0x00000020
        WS_EX_LAYERED = 0x00080000
        style = _user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
        if enabled:
            _user32.SetWindowLongW(hwnd, GWL_EXSTYLE, style | WS_EX_TRANSPARENT | WS_EX_LAYERED)
        else:
            _user32.SetWindowLongW(hwnd, GWL_EXSTYLE, style & ~WS_EX_TRANSPARENT)
    except Exception:
        pass


class GameModeMonitor(QThread):
    """Lightweight background monitor emitting when fullscreen games start or exit."""

    fullscreen_changed = Signal(bool)

    def __init__(self, poll_interval_s: float = 1.5, parent=None):
        super().__init__(parent)
        self._poll_interval = max(0.8, float(poll_interval_s))
        self._stop_event = threading.Event()
        self._last_state = False

    def stop(self) -> None:
        self._stop_event.set()

    def _poll_once(self) -> None:
        cur = is_fullscreen_app_active()
        if cur != self._last_state:
            self._last_state = cur
            self.fullscreen_changed.emit(cur)

    def run(self) -> None:
        if sys.platform != "win32":
            return
        while not self._stop_event.is_set():
            try:
                self._poll_once()
            except Exception:
                pass
            self._stop_event.wait(self._poll_interval)
