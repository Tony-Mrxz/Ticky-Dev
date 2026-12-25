"""On-demand screen context for Ticky AI.

This module deliberately does *not* stream the desktop. It captures one frame only
when a user asks about "this"/"that"/"my screen" or clicks the attach button.

Capture is Windows/GDI based so no extra image dependency (Pillow/mss/cv2) is needed.
"""

from __future__ import annotations

import base64
import ctypes
import hashlib
import os
import re
import time
from ctypes import wintypes
from dataclasses import dataclass, asdict
from typing import Optional

from PySide6.QtCore import QBuffer, QByteArray, Qt
from PySide6.QtGui import QImage

from utils import config

SRCCOPY = 0x00CC0020
CAPTUREBLT = 0x40000000
DIB_RGB_COLORS = 0


class ScreenCaptureError(RuntimeError):
    """Raised when a screenshot cannot or should not be taken."""


@dataclass
class ScreenAttachment:
    data_uri: str
    base64_data: str
    mime_type: str
    width: int
    height: int
    app_name: str
    window_title: str
    captured_at: float
    digest: str
    reason: str = "manual"

    def as_dict(self):
        return asdict(self)


_EXPLICIT_SCREEN = re.compile(
    r"\b(?:screen|screenshot|screen\s*shot|on\s+my\s+screen|in\s+front\s+of\s+me|"
    r"this\s+(?:screen|window|page|app|application|error|message|code|task|note|file)|"
    r"read\s+this|look\s+at\s+this|what\s*(?:'s|\s+is)\s+on\s+(?:this|my)\b)",
    re.I,
)

_DEICTIC_QUESTION = re.compile(
    r"\b(?:what|why|how|when|where|who|explain|describe|read|tell|summari[sz]e|translate|"
    r"set\s*up|setup|about)\b[\s\S]*\b(?:this|that|here)\b",
    re.I,
)


def should_attach_screen(text: str) -> bool:
    """True when a prompt is asking about something currently on screen."""
    if not config.load_screen_awareness_enabled():
        return False
    value = (text or "").strip()
    if not value:
        return False
    return bool(_EXPLICIT_SCREEN.search(value) or _DEICTIC_QUESTION.search(value))


def attachment_for_prompt(text: str) -> Optional[ScreenAttachment]:
    """Capture only when the prompt asks about the screen. Never captures silently."""
    if not should_attach_screen(text):
        return None
    return capture_screen(reason="prompt")


def _decode_image(pixels: bytes, width: int, height: int) -> QImage:
    # GetDIBits returns bottom-up BGRA when biHeight is positive; we request a
    # negative height above, so rows are already top-down.
    image = QImage(bytes(pixels), width, height, QImage.Format.Format_ARGB32)
    if image.isNull():
        raise ScreenCaptureError("Could not read the captured screen image.")
    return image.copy()


def _encode_jpeg(image: QImage) -> bytes:
    out = QByteArray()
    buf = QBuffer(out)
    if not buf.open(QBuffer.OpenModeFlag.WriteOnly):
        raise ScreenCaptureError("Could not encode the screenshot.")
    try:
        if not image.save(buf, "JPEG", 72):
            raise ScreenCaptureError("Could not encode the screenshot.")
    finally:
        buf.close()
    return bytes(out.data())


class _BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [
        ("biSize", wintypes.DWORD),
        ("biWidth", wintypes.LONG),
        ("biHeight", wintypes.LONG),
        ("biPlanes", wintypes.WORD),
        ("biBitCount", wintypes.WORD),
        ("biCompression", wintypes.DWORD),
        ("biSizeImage", wintypes.DWORD),
        ("biXPelsPerMeter", wintypes.LONG),
        ("biYPelsPerMeter", wintypes.LONG),
        ("biClrUsed", wintypes.DWORD),
        ("biClrImportant", wintypes.DWORD),
    ]


class _BITMAPINFO(ctypes.Structure):
    _fields_ = [("bmiHeader", _BITMAPINFOHEADER), ("bmiColors", wintypes.DWORD * 3)]


class _RECT(ctypes.Structure):
    _fields_ = [
        ("left", wintypes.LONG),
        ("top", wintypes.LONG),
        ("right", wintypes.LONG),
        ("bottom", wintypes.LONG),
    ]


def _window_info(user32, hwnd):
    title = ""
    pid = 0
    if not hwnd:
        return title, pid
    try:
        length = user32.GetWindowTextLengthW(hwnd)
        if length:
            title_buf = ctypes.create_unicode_buffer(length + 1)
            user32.GetWindowTextW(hwnd, title_buf, length + 1)
            title = title_buf.value
        pid_buf = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid_buf))
        pid = int(pid_buf.value)
    except Exception:
        pass
    return title, pid


def _process_name(pid: int) -> str:
    if not pid:
        return "Desktop"
    try:
        import psutil
        return psutil.Process(pid).name()
    except Exception:
        return "Unknown app"


def _configure_ctypes(user32, gdi32):
    """Declare 64-bit-safe signatures for the GDI calls we use."""
    user32.GetForegroundWindow.restype = wintypes.HWND
    user32.GetWindowTextLengthW.argtypes = [wintypes.HWND]
    user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(_RECT)]
    user32.GetDC.restype = wintypes.HDC
    user32.ReleaseDC.argtypes = [wintypes.HWND, wintypes.HDC]

    gdi32.CreateCompatibleDC.argtypes = [wintypes.HDC]
    gdi32.CreateCompatibleDC.restype = wintypes.HDC
    gdi32.CreateCompatibleBitmap.argtypes = [wintypes.HDC, ctypes.c_int, ctypes.c_int]
    gdi32.CreateCompatibleBitmap.restype = wintypes.HBITMAP
    gdi32.SelectObject.argtypes = [wintypes.HDC, wintypes.HGDIOBJ]
    gdi32.SelectObject.restype = wintypes.HGDIOBJ
    gdi32.BitBlt.argtypes = [
        wintypes.HDC, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
        wintypes.HDC, ctypes.c_int, ctypes.c_int, wintypes.DWORD,
    ]
    gdi32.GetDIBits.argtypes = [
        wintypes.HDC, wintypes.HBITMAP, wintypes.UINT, wintypes.UINT,
        ctypes.c_void_p, ctypes.POINTER(_BITMAPINFO), wintypes.UINT,
    ]
    gdi32.DeleteObject.argtypes = [wintypes.HGDIOBJ]
    gdi32.DeleteDC.argtypes = [wintypes.HDC]


def _hide_ticky_windows():
    """Temporarily hide Ticky so clicking Attach captures the window behind it."""
    hidden = []
    try:
        from PySide6.QtWidgets import QApplication
        app = QApplication.instance()
        if app is None:
            return hidden
        for window in app.topLevelWidgets():
            if window.isVisible():
                hidden.append(window)
                window.hide()
        app.processEvents()
    except Exception:
        pass
    return hidden


def _restore_ticky_windows(hidden):
    for window in reversed(hidden or []):
        try:
            window.show()
            window.raise_()
        except Exception:
            pass


def capture_screen(reason: str = "manual") -> ScreenAttachment:
    """Capture the foreground window (or desktop) once and return an AI attachment."""
    if os.name != "nt":
        raise ScreenCaptureError("Screen capture is only available on Windows.")

    # When Ticky itself is foreground (normal when using its buttons), hide it
    # briefly so the target app is what gets captured, then restore it.
    user32 = ctypes.windll.user32
    _configure_ctypes(user32, ctypes.windll.gdi32)
    hwnd = user32.GetForegroundWindow()
    _, pid = _window_info(user32, hwnd)
    hidden = _hide_ticky_windows() if pid and pid == os.getpid() else []
    try:
        return _capture_screen_impl(reason, hidden)
    finally:
        _restore_ticky_windows(hidden)


def _capture_screen_impl(reason: str, hidden_windows) -> ScreenAttachment:
    user32 = ctypes.windll.user32
    gdi32 = ctypes.windll.gdi32
    _configure_ctypes(user32, gdi32)

    hwnd = user32.GetForegroundWindow()
    title, pid = _window_info(user32, hwnd)

    if pid and pid == os.getpid():
        if not hidden_windows:
            raise ScreenCaptureError("Switch to the window you want me to look at first — I can't capture Ticky itself.")
        # Ticky was hidden for this capture; take the whole desktop instead.
        hwnd, title, pid = None, "Desktop", 0

    haystack = f"{title} {_process_name(pid)}".lower()
    for blocked in config.load_screen_blocklist():
        needle = str(blocked).strip().lower()
        if needle and needle in haystack:
            raise ScreenCaptureError("That window is blocked from screen capture for privacy.")

    if hwnd:
        rect = _RECT()
        if not user32.GetWindowRect(hwnd, ctypes.byref(rect)):
            raise ScreenCaptureError("Could not read the focused window bounds.")
        left, top = int(rect.left), int(rect.top)
        width = int(rect.right) - left
        height = int(rect.bottom) - top
    else:
        left = int(user32.GetSystemMetrics(76))  # SM_XVIRTUALSCREEN
        top = int(user32.GetSystemMetrics(77))   # SM_YVIRTUALSCREEN
        width = int(user32.GetSystemMetrics(78)) # SM_CXVIRTUALSCREEN
        height = int(user32.GetSystemMetrics(79))# SM_CYVIRTUALSCREEN

    # Clamp very large displays so low-end CPUs don't encode a 4K image.
    max_w = config.load_screen_max_width()
    max_h = max(720, int(max_w * 0.75))
    width = max(1, min(width, max_w * 2))
    height = max(1, min(height, max_h * 2))

    hdc_screen = user32.GetDC(None)
    if not hdc_screen:
        raise ScreenCaptureError("Could not open the screen device context.")
    hdc_mem = None
    bitmap = None
    old_bitmap = None
    try:
        hdc_mem = gdi32.CreateCompatibleDC(hdc_screen)
        bitmap = gdi32.CreateCompatibleBitmap(hdc_screen, width, height)
        if not hdc_mem or not bitmap:
            raise ScreenCaptureError("Could not allocate the screenshot bitmap.")
        old_bitmap = gdi32.SelectObject(hdc_mem, bitmap)
        if not gdi32.BitBlt(hdc_mem, 0, 0, width, height, hdc_screen, left, top, SRCCOPY | CAPTUREBLT):
            raise ScreenCaptureError("Screen capture was blocked by Windows.")
        gdi32.SelectObject(hdc_mem, old_bitmap)
        old_bitmap = None

        info = _BITMAPINFO()
        info.bmiHeader.biSize = ctypes.sizeof(_BITMAPINFOHEADER)
        info.bmiHeader.biWidth = width
        info.bmiHeader.biHeight = -height  # top-down rows
        info.bmiHeader.biPlanes = 1
        info.bmiHeader.biBitCount = 32
        info.bmiHeader.biCompression = 0  # BI_RGB

        buffer = ctypes.create_string_buffer(width * height * 4)
        rows = gdi32.GetDIBits(
            hdc_screen, bitmap, 0, height, buffer, ctypes.byref(info), DIB_RGB_COLORS
        )
        if rows != height:
            raise ScreenCaptureError("Could not read the captured pixels.")
        raw_image = _decode_image(buffer.raw, width, height)
    finally:
        if old_bitmap is not None and hdc_mem is not None:
            gdi32.SelectObject(hdc_mem, old_bitmap)
        if bitmap is not None:
            gdi32.DeleteObject(bitmap)
        if hdc_mem is not None:
            gdi32.DeleteDC(hdc_mem)
        user32.ReleaseDC(None, hdc_screen)

    if raw_image.width() > max_w or raw_image.height() > max_h:
        raw_image = raw_image.scaled(
            max_w, max_h,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )

    jpeg = _encode_jpeg(raw_image)
    encoded = base64.b64encode(jpeg).decode("ascii")
    return ScreenAttachment(
        data_uri="data:image/jpeg;base64," + encoded,
        base64_data=encoded,
        mime_type="image/jpeg",
        width=raw_image.width(),
        height=raw_image.height(),
        app_name=_process_name(pid),
        window_title=title or "Desktop",
        captured_at=time.time(),
        digest=hashlib.sha256(jpeg).hexdigest()[:16],
        reason=reason,
    )
