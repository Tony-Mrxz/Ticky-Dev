"""
Windows native system volume (Core Audio COM) & display brightness (WMI + DDC/CI)
plus low-level volume key interception to replace the default Windows volume flyout
with Ticky's notch Volume HUD.
"""

from __future__ import annotations

import ctypes
import queue
import sys
import threading
import time
import uuid
from ctypes import wintypes
from typing import Optional, Tuple

from PySide6.QtCore import QObject, Signal

_CLSID_MMDeviceEnumerator = "{BCDE0395-E52F-467C-8E3D-C4579291692E}"
_IID_IMMDeviceEnumerator = "{A95664D2-9614-4F35-A746-DE8DB63617E6}"
_IID_IAudioEndpointVolume = "{5CDF2C82-841E-4546-9722-0CF74078229A}"

_VK_VOLUME_MUTE = 0xAD
_VK_VOLUME_DOWN = 0xAE
_VK_VOLUME_UP = 0xAF
_WH_KEYBOARD_LL = 13
_WM_KEYDOWN = 0x0100
_WM_KEYUP = 0x0101
_WM_SYSKEYDOWN = 0x0104
_WM_SYSKEYUP = 0x0105
_WM_QUIT = 0x0012


if sys.platform == "win32":
    LRESULT = ctypes.c_ssize_t
    WPARAM = ctypes.c_size_t
    LPARAM = ctypes.c_ssize_t
    HHOOK = ctypes.c_void_p

    class _GUID(ctypes.Structure):
        _fields_ = [
            ("Data1", wintypes.DWORD),
            ("Data2", wintypes.WORD),
            ("Data3", wintypes.WORD),
            ("Data4", ctypes.c_ubyte * 8),
        ]

    class _KBDLLHOOKSTRUCT(ctypes.Structure):
        _fields_ = [
            ("vkCode", wintypes.DWORD),
            ("scanCode", wintypes.DWORD),
            ("flags", wintypes.DWORD),
            ("time", wintypes.DWORD),
            ("dwExtraInfo", ctypes.c_size_t),
        ]

    class _PHYSICAL_MONITOR(ctypes.Structure):
        _fields_ = [
            ("hPhysicalMonitor", wintypes.HANDLE),
            ("szPhysicalMonitorDescription", wintypes.WCHAR * 128),
        ]

    def _make_guid(guid_str: str) -> _GUID:
        u = uuid.UUID(guid_str)
        return _GUID(u.time_low, u.time_mid, u.time_hi_version, (ctypes.c_ubyte * 8)(*u.bytes[8:]))

    _HOOKPROC = ctypes.WINFUNCTYPE(LRESULT, ctypes.c_int, WPARAM, LPARAM)
    _MONITORENUMPROC = ctypes.WINFUNCTYPE(
        wintypes.BOOL, wintypes.HMONITOR, wintypes.HDC, ctypes.POINTER(wintypes.RECT), LPARAM
    )


def _com_release(ptr: ctypes.c_void_p) -> None:
    if not ptr or not ptr.value:
        return
    try:
        vt = ctypes.cast(ctypes.cast(ptr, ctypes.POINTER(ctypes.c_void_p))[0], ctypes.POINTER(ctypes.c_void_p))
        release_fn = ctypes.WINFUNCTYPE(wintypes.ULONG, ctypes.c_void_p)(vt[2])
        release_fn(ptr)
    except Exception:
        pass


class _CoreAudioController:
    """Thin ctypes COM wrapper around IMMDeviceEnumerator + IAudioEndpointVolume."""

    def __init__(self):
        self._ole32 = ctypes.windll.ole32
        self._com_init = False
        self._enum_ptr = ctypes.c_void_p()
        self._clsid_enum = _make_guid(_CLSID_MMDeviceEnumerator)
        self._iid_enum = _make_guid(_IID_IMMDeviceEnumerator)
        self._iid_ep_vol = _make_guid(_IID_IAudioEndpointVolume)

    def _ensure_enum(self) -> bool:
        if not self._com_init:
            hr = self._ole32.CoInitializeEx(None, 0)
            # S_OK (0) or S_FALSE (1) or RPC_E_CHANGED_MODE (-2147417850) all mean COM is initialized
            self._com_init = True
        if self._enum_ptr.value:
            return True
        hr = self._ole32.CoCreateInstance(
            ctypes.byref(self._clsid_enum),
            None,
            23,  # CLSCTX_ALL
            ctypes.byref(self._iid_enum),
            ctypes.byref(self._enum_ptr),
        )
        return hr == 0 and bool(self._enum_ptr.value)

    def _with_endpoint(self, fn):
        if sys.platform != "win32" or not self._ensure_enum():
            return None
        dev_ptr = ctypes.c_void_p()
        ep_ptr = ctypes.c_void_p()
        try:
            evt = ctypes.cast(
                ctypes.cast(self._enum_ptr, ctypes.POINTER(ctypes.c_void_p))[0],
                ctypes.POINTER(ctypes.c_void_p),
            )
            get_default = ctypes.WINFUNCTYPE(
                ctypes.c_long, ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.POINTER(ctypes.c_void_p)
            )(evt[4])
            # eRender = 0, eMultimedia = 1
            if get_default(self._enum_ptr, 0, 1, ctypes.byref(dev_ptr)) != 0 or not dev_ptr.value:
                return None

            dvt = ctypes.cast(
                ctypes.cast(dev_ptr, ctypes.POINTER(ctypes.c_void_p))[0],
                ctypes.POINTER(ctypes.c_void_p),
            )
            activate = ctypes.WINFUNCTYPE(
                ctypes.c_long,
                ctypes.c_void_p,
                ctypes.POINTER(_GUID),
                wintypes.DWORD,
                ctypes.c_void_p,
                ctypes.POINTER(ctypes.c_void_p),
            )(dvt[3])
            if activate(dev_ptr, ctypes.byref(self._iid_ep_vol), 23, None, ctypes.byref(ep_ptr)) != 0 or not ep_ptr.value:
                return None

            vtable = ctypes.cast(
                ctypes.cast(ep_ptr, ctypes.POINTER(ctypes.c_void_p))[0],
                ctypes.POINTER(ctypes.c_void_p),
            )
            return fn(ep_ptr, vtable)
        finally:
            _com_release(ep_ptr)
            _com_release(dev_ptr)

    def get_state(self) -> Optional[Tuple[int, bool]]:
        def _read(ep, vt):
            get_vol = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, ctypes.POINTER(ctypes.c_float))(vt[9])
            get_mute = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, ctypes.POINTER(wintypes.BOOL))(vt[15])
            vol = ctypes.c_float(0.0)
            muted = wintypes.BOOL(0)
            if get_vol(ep, ctypes.byref(vol)) != 0:
                return None
            get_mute(ep, ctypes.byref(muted))
            pct = max(0, min(100, int(round(float(vol.value) * 100.0))))
            return pct, bool(muted.value)

        return self._with_endpoint(_read)

    def step_volume(self, delta_pct: int) -> Optional[Tuple[int, bool]]:
        def _apply(ep, vt):
            set_vol = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, ctypes.c_float, ctypes.c_void_p)(vt[7])
            get_vol = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, ctypes.POINTER(ctypes.c_float))(vt[9])
            set_mute = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, wintypes.BOOL, ctypes.c_void_p)(vt[14])
            vol = ctypes.c_float(0.0)
            if get_vol(ep, ctypes.byref(vol)) != 0:
                return None
            cur_pct = int(round(float(vol.value) * 100.0))
            if delta_pct > 0:
                new_pct = min(100, (cur_pct // 2) * 2 + delta_pct)
                if new_pct == cur_pct and cur_pct < 100:
                    new_pct = min(100, cur_pct + 2)
            else:
                new_pct = max(0, ((cur_pct + 1) // 2) * 2 + delta_pct)
                if new_pct == cur_pct and cur_pct > 0:
                    new_pct = max(0, cur_pct - 2)
            set_vol(ep, ctypes.c_float(new_pct / 100.0), None)
            # Match native Windows: volume up/down automatically unmutes audio
            set_mute(ep, wintypes.BOOL(0), None)
            return new_pct, False

        return self._with_endpoint(_apply)

    def toggle_mute(self) -> Optional[Tuple[int, bool]]:
        def _apply(ep, vt):
            get_vol = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, ctypes.POINTER(ctypes.c_float))(vt[9])
            set_mute = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, wintypes.BOOL, ctypes.c_void_p)(vt[14])
            get_mute = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, ctypes.POINTER(wintypes.BOOL))(vt[15])
            vol = ctypes.c_float(0.0)
            muted = wintypes.BOOL(0)
            if get_vol(ep, ctypes.byref(vol)) != 0:
                return None
            get_mute(ep, ctypes.byref(muted))
            next_muted = not bool(muted.value)
            set_mute(ep, wintypes.BOOL(1 if next_muted else 0), None)
            pct = max(0, min(100, int(round(float(vol.value) * 100.0))))
            return pct, next_muted

        return self._with_endpoint(_apply)

    def close(self) -> None:
        _com_release(self._enum_ptr)
        self._enum_ptr = ctypes.c_void_p()
        if self._com_init:
            try:
                self._ole32.CoUninitialize()
            except Exception:
                pass
            self._com_init = False


class VolumeKeyHookService(QObject):
    """
    Global WH_KEYBOARD_LL interceptor for VK_VOLUME_UP / DOWN / MUTE.

    Swallows native Windows volume keys before Explorer triggers its default
    on-screen flyout, adjusts Core Audio master volume directly, and emits
    `volume_changed(percent, muted)` for the Notch HUD.
    """

    volume_changed = Signal(int, bool)

    def __init__(self, enabled: bool = True, parent=None):
        super().__init__(parent)
        self._enabled = bool(enabled)
        self._running = False
        self._cmd_q: queue.SimpleQueue[str] = queue.SimpleQueue()
        self._hook_thread: Optional[threading.Thread] = None
        self._worker_thread: Optional[threading.Thread] = None
        self._hook_tid: int = 0
        self._hook_handle = None
        self._hook_proc_ref = None
        self._mute_held = False

    def set_enabled(self, enabled: bool) -> None:
        self._enabled = bool(enabled)
        if not self._enabled:
            self._mute_held = False

    def start(self) -> None:
        if sys.platform != "win32" or self._running:
            return
        self._running = True
        self._worker_thread = threading.Thread(target=self._worker_loop, name="TickyAudioWorker", daemon=True)
        self._worker_thread.start()
        self._hook_thread = threading.Thread(target=self._hook_loop, name="TickyVolHook", daemon=True)
        self._hook_thread.start()

    def stop(self) -> None:
        if not self._running:
            return
        self._running = False
        if self._hook_tid:
            try:
                ctypes.windll.user32.PostThreadMessageW(wintypes.DWORD(self._hook_tid), _WM_QUIT, 0, 0)
            except Exception:
                pass
        try:
            self._cmd_q.put_nowait("quit")
        except Exception:
            pass

    def _worker_loop(self) -> None:
        ctrl = _CoreAudioController()
        try:
            while self._running:
                try:
                    cmd = self._cmd_q.get(timeout=0.5)
                except queue.Empty:
                    continue
                if cmd == "quit" or not self._running:
                    break
                res = None
                if cmd == "up":
                    res = ctrl.step_volume(+2)
                elif cmd == "down":
                    res = ctrl.step_volume(-2)
                elif cmd == "mute":
                    res = ctrl.toggle_mute()
                if res is not None:
                    self.volume_changed.emit(int(res[0]), bool(res[1]))
        finally:
            ctrl.close()

    def _hook_loop(self) -> None:
        user32 = ctypes.windll.user32
        kernel32 = ctypes.windll.kernel32
        self._hook_tid = int(kernel32.GetCurrentThreadId())

        user32.SetWindowsHookExW.argtypes = [ctypes.c_int, _HOOKPROC, wintypes.HINSTANCE, wintypes.DWORD]
        user32.SetWindowsHookExW.restype = HHOOK
        user32.CallNextHookEx.argtypes = [HHOOK, ctypes.c_int, WPARAM, LPARAM]
        user32.CallNextHookEx.restype = LRESULT
        user32.UnhookWindowsHookEx.argtypes = [HHOOK]
        user32.UnhookWindowsHookEx.restype = wintypes.BOOL

        def _proc(nCode: int, wParam: int, lParam: int) -> int:
            if nCode == 0 and self._enabled and lParam:
                kb = ctypes.cast(lParam, ctypes.POINTER(_KBDLLHOOKSTRUCT)).contents
                vk = int(kb.vkCode)
                if vk in (_VK_VOLUME_MUTE, _VK_VOLUME_DOWN, _VK_VOLUME_UP):
                    is_down = wParam in (_WM_KEYDOWN, _WM_SYSKEYDOWN)
                    is_up = wParam in (_WM_KEYUP, _WM_SYSKEYUP)
                    if is_down:
                        if vk == _VK_VOLUME_UP:
                            self._cmd_q.put_nowait("up")
                        elif vk == _VK_VOLUME_DOWN:
                            self._cmd_q.put_nowait("down")
                        elif vk == _VK_VOLUME_MUTE:
                            if not self._mute_held:
                                self._mute_held = True
                                self._cmd_q.put_nowait("mute")
                        return 1
                    if is_up:
                        if vk == _VK_VOLUME_MUTE:
                            self._mute_held = False
                        return 1
            return int(user32.CallNextHookEx(self._hook_handle, nCode, wParam, lParam))

        self._hook_proc_ref = _HOOKPROC(_proc)
        self._hook_handle = user32.SetWindowsHookExW(_WH_KEYBOARD_LL, self._hook_proc_ref, None, 0)
        if not self._hook_handle:
            self._running = False
            return

        msg = wintypes.MSG()
        try:
            while self._running and user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
                user32.TranslateMessage(ctypes.byref(msg))
                user32.DispatchMessageW(ctypes.byref(msg))
        finally:
            if self._hook_handle:
                user32.UnhookWindowsHookEx(self._hook_handle)
                self._hook_handle = None
            self._hook_proc_ref = None
            self._hook_tid = 0


# ----------------------------------------------------------------------
# Display Brightness (WMI for laptops + DDC/CI dxva2 for desktop monitors)
# ----------------------------------------------------------------------

def _ddc_monitors() -> list:
    """Return list of physical HMONITOR handles; caller does not hold them across calls."""
    if sys.platform != "win32":
        return []
    user32 = ctypes.windll.user32
    monitors = []

    def _cb(hmon, _hdc, _rect, _lparam):
        monitors.append(hmon)
        return True

    cb = _MONITORENUMPROC(_cb)
    user32.EnumDisplayMonitors(None, None, cb, 0)
    if not monitors:
        pt = wintypes.POINT(100, 100)
        hmon = user32.MonitorFromPoint(pt, 1)
        if hmon:
            monitors.append(hmon)
    return monitors


def _ddc_get_brightness() -> Optional[int]:
    if sys.platform != "win32":
        return None
    dxva2 = ctypes.windll.dxva2
    for hmon in _ddc_monitors():
        cnt = wintypes.DWORD(0)
        if not dxva2.GetNumberOfPhysicalMonitorsFromHMONITOR(hmon, ctypes.byref(cnt)) or cnt.value <= 0:
            continue
        arr = (_PHYSICAL_MONITOR * cnt.value)()
        if not dxva2.GetPhysicalMonitorsFromHMONITOR(hmon, cnt.value, arr):
            continue
        try:
            for item in arr:
                lo, cur, hi = wintypes.DWORD(), wintypes.DWORD(), wintypes.DWORD()
                if dxva2.GetMonitorBrightness(item.hPhysicalMonitor, ctypes.byref(lo), ctypes.byref(cur), ctypes.byref(hi)):
                    span = max(1, int(hi.value) - int(lo.value))
                    pct = int(round((int(cur.value) - int(lo.value)) * 100.0 / span))
                    return max(0, min(100, pct))
        finally:
            dxva2.DestroyPhysicalMonitors(cnt.value, arr)
    return None


def _ddc_set_brightness(pct: int) -> bool:
    if sys.platform != "win32":
        return False
    pct = max(0, min(100, int(pct)))
    dxva2 = ctypes.windll.dxva2
    updated = False
    for hmon in _ddc_monitors():
        cnt = wintypes.DWORD(0)
        if not dxva2.GetNumberOfPhysicalMonitorsFromHMONITOR(hmon, ctypes.byref(cnt)) or cnt.value <= 0:
            continue
        arr = (_PHYSICAL_MONITOR * cnt.value)()
        if not dxva2.GetPhysicalMonitorsFromHMONITOR(hmon, cnt.value, arr):
            continue
        try:
            for item in arr:
                lo, cur, hi = wintypes.DWORD(), wintypes.DWORD(), wintypes.DWORD()
                if dxva2.GetMonitorBrightness(item.hPhysicalMonitor, ctypes.byref(lo), ctypes.byref(cur), ctypes.byref(hi)):
                    span = max(1, int(hi.value) - int(lo.value))
                    raw = int(lo.value) + int(round((pct / 100.0) * span))
                    if dxva2.SetMonitorBrightness(item.hPhysicalMonitor, wintypes.DWORD(raw)):
                        updated = True
        finally:
            dxva2.DestroyPhysicalMonitors(cnt.value, arr)
    return updated


def _wmi_get_brightness() -> Optional[int]:
    if sys.platform != "win32":
        return None
    try:
        import pythoncom
        import win32com.client

        pythoncom.CoInitialize()
        try:
            wmi = win32com.client.GetObject(r"winmgmts:\\.\root\wmi")
            items = list(wmi.ExecQuery("SELECT CurrentBrightness FROM WmiMonitorBrightness"))
            if items:
                return max(0, min(100, int(items[0].CurrentBrightness)))
        finally:
            pythoncom.CoUninitialize()
    except Exception:
        pass
    return None


def _wmi_set_brightness(pct: int) -> bool:
    if sys.platform != "win32":
        return False
    pct = max(0, min(100, int(pct)))
    try:
        import pythoncom
        import win32com.client

        pythoncom.CoInitialize()
        try:
            wmi = win32com.client.GetObject(r"winmgmts:\\.\root\wmi")
            methods = list(wmi.ExecQuery("SELECT * FROM WmiMonitorBrightnessMethods"))
            if methods:
                methods[0].WmiSetBrightness(1, pct)
                return True
        finally:
            pythoncom.CoUninitialize()
    except Exception:
        pass
    return False


def get_brightness() -> Optional[int]:
    """Read current display brightness (0-100), trying WMI then DDC/CI."""
    val = _wmi_get_brightness()
    if val is not None:
        return val
    return _ddc_get_brightness()


def set_brightness(pct: int) -> bool:
    """Set display brightness (0-100) via WMI (laptops) or DDC/CI (desktop monitors)."""
    if _wmi_set_brightness(pct):
        return True
    return _ddc_set_brightness(pct)


class BrightnessController(QObject):
    """Coalescing background worker so dragging the brightness slider stays 60fps smooth."""

    brightness_applied = Signal(int, bool)  # pct, supported

    def __init__(self, parent=None):
        super().__init__(parent)
        self._lock = threading.Lock()
        self._event = threading.Event()
        self._pending_pct: Optional[int] = None
        self._stopping = False
        self._thread: Optional[threading.Thread] = None

    def set_brightness_async(self, pct: int) -> None:
        clamped = max(0, min(100, int(pct)))
        with self._lock:
            self._pending_pct = clamped
            if not self._thread or not self._thread.is_alive():
                self._stopping = False
                self._thread = threading.Thread(target=self._run, name="TickyBrightnessWorker", daemon=True)
                self._thread.start()
        self._event.set()

    def stop(self) -> None:
        self._stopping = True
        self._event.set()

    def _run(self) -> None:
        while not self._stopping:
            self._event.wait(timeout=1.0)
            self._event.clear()
            if self._stopping:
                break
            while not self._stopping:
                with self._lock:
                    target = self._pending_pct
                    self._pending_pct = None
                if target is None:
                    break
                ok = set_brightness(target)
                self.brightness_applied.emit(target, ok)
                time.sleep(0.025)
