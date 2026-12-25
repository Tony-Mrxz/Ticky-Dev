"""
Windows Bluetooth & Charger connection monitor for Ticky notch notifications.

Uses native Win32 SetupAPI (BTHENUM / BTHLE / BTHLEDevice) and
kernel32.GetSystemPowerStatus with near-zero CPU overhead and zero subprocesses.
"""

from __future__ import annotations

import ctypes
import re
import sys
import threading
import time
import uuid
from ctypes import wintypes
from typing import Dict, List, Optional, Tuple

from PySide6.QtCore import QThread, Signal

# Generic profile/driver suffixes Windows attaches to Bluetooth sub-nodes
_PROFILE_SUFFIX_RE = re.compile(
    r"\s+(?:Avrcp\s+Transport|Hands-Free(?:\s+AG)?|Stereo|Headphones|Headset|Audio(?:\s+Sink)?|"
    r"LE\s+Device|Transport)\s*$",
    re.IGNORECASE,
)

_IGNORED_BT_NAMES = {
    "microsoft bluetooth enumerator",
    "microsoft bluetooth le enumerator",
    "bluetooth device (rfcomm protocol tdi)",
    "bluetooth device (personal area network)",
    "bluetooth hid device",
}


def _clean_bt_name(raw_name: str) -> str:
    """Strip Windows Bluetooth profile suffixes for a clean display name."""
    name = (raw_name or "").strip()
    if not name:
        return ""
    cleaned = _PROFILE_SUFFIX_RE.sub("", name).strip()
    return cleaned or name


def _rank_bt_candidate(raw_name: str) -> Tuple[int, int]:
    """Lower rank prefers the primary device name over sub-profile node names."""
    low = (raw_name or "").strip().lower()
    has_suffix = 1 if _PROFILE_SUFFIX_RE.search(raw_name or "") else 0
    generic_penalty = 2 if ("bluetooth" in low or "avrcp" in low or "hands-free" in low) else 0
    return (has_suffix + generic_penalty, len(raw_name or ""))


if sys.platform == "win32":
    class _SYSTEM_POWER_STATUS(ctypes.Structure):
        _fields_ = [
            ("ACLineStatus", ctypes.c_ubyte),
            ("BatteryFlag", ctypes.c_ubyte),
            ("BatteryLifePercent", ctypes.c_ubyte),
            ("SystemStatusFlag", ctypes.c_ubyte),
            ("BatteryLifeTime", wintypes.DWORD),
            ("BatteryFullLifeTime", wintypes.DWORD),
        ]

    class _GUID(ctypes.Structure):
        _fields_ = [
            ("Data1", wintypes.DWORD),
            ("Data2", wintypes.WORD),
            ("Data3", wintypes.WORD),
            ("Data4", ctypes.c_ubyte * 8),
        ]

    class _DEVPROPKEY(ctypes.Structure):
        _fields_ = [("fmtid", _GUID), ("pid", wintypes.ULONG)]

    class _SP_DEVINFO_DATA(ctypes.Structure):
        _fields_ = [
            ("cbSize", wintypes.DWORD),
            ("ClassGuid", _GUID),
            ("DevInst", wintypes.DWORD),
            ("Reserved", ctypes.c_void_p),
        ]

    def _make_guid(guid_str: str) -> _GUID:
        u = uuid.UUID(guid_str)
        return _GUID(u.time_low, u.time_mid, u.time_hi_version, (ctypes.c_ubyte * 8)(*u.bytes[8:]))

    _K_NAME = _DEVPROPKEY(_make_guid("b725f130-47ef-101a-a5f1-02608c9eebac"), 10)
    _K_FRIENDLY = _DEVPROPKEY(_make_guid("a45c254e-df1c-4efd-8020-67d146a850e0"), 14)
    _K_CONNECTED = _DEVPROPKEY(_make_guid("83da6326-97a6-4088-9453-a1923f573b29"), 15)
    _K_BATTERY = _DEVPROPKEY(_make_guid("104ea319-6ee2-4701-bd47-8ddbf425bbe5"), 2)
    _K_CONTAINER = _DEVPROPKEY(_make_guid("8c7ed206-3f8a-4827-b3ab-ae9e1faefc6c"), 2)

    _setupapi = ctypes.windll.setupapi
    _setupapi.SetupDiGetClassDevsW.restype = ctypes.c_void_p
    _setupapi.SetupDiGetClassDevsW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR, wintypes.HWND, wintypes.DWORD]
    _setupapi.SetupDiEnumDeviceInfo.argtypes = [ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(_SP_DEVINFO_DATA)]
    _setupapi.SetupDiGetDevicePropertyW.argtypes = [
        ctypes.c_void_p, ctypes.POINTER(_SP_DEVINFO_DATA), ctypes.POINTER(_DEVPROPKEY),
        ctypes.POINTER(wintypes.ULONG), ctypes.c_void_p, wintypes.DWORD,
        ctypes.POINTER(wintypes.DWORD), wintypes.DWORD,
    ]
    _setupapi.SetupDiDestroyDeviceInfoList.argtypes = [ctypes.c_void_p]

    def _prop_str(handle, info, key) -> Optional[str]:
        pt = wintypes.ULONG()
        req = wintypes.DWORD()
        buf = ctypes.create_unicode_buffer(256)
        if _setupapi.SetupDiGetDevicePropertyW(
            handle, ctypes.byref(info), ctypes.byref(key), ctypes.byref(pt), buf, 512, ctypes.byref(req), 0
        ):
            return buf.value.strip() or None
        return None

    def _prop_byte(handle, info, key) -> Optional[int]:
        pt = wintypes.ULONG()
        req = wintypes.DWORD()
        val = ctypes.c_ubyte()
        if _setupapi.SetupDiGetDevicePropertyW(
            handle, ctypes.byref(info), ctypes.byref(key), ctypes.byref(pt), ctypes.byref(val), 1, ctypes.byref(req), 0
        ):
            return int(val.value)
        return None

    def _prop_guid(handle, info, key) -> Optional[str]:
        pt = wintypes.ULONG()
        req = wintypes.DWORD()
        buf = (ctypes.c_ubyte * 16)()
        if _setupapi.SetupDiGetDevicePropertyW(
            handle, ctypes.byref(info), ctypes.byref(key), ctypes.byref(pt), ctypes.byref(buf), 16, ctypes.byref(req), 0
        ):
            return str(uuid.UUID(bytes_le=bytes(buf)))
        return None


def query_power_status() -> Dict[str, object]:
    """Return current Windows AC/charger and battery percentage."""
    if sys.platform != "win32":
        return {"has_battery": False, "plugged": False, "charging": False, "battery_pct": None}
    try:
        sps = _SYSTEM_POWER_STATUS()
        if not ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(sps)):
            return {"has_battery": False, "plugged": False, "charging": False, "battery_pct": None}
        has_battery = (sps.BatteryFlag != 128) and (sps.BatteryFlag != 255)
        plugged = (sps.ACLineStatus == 1)
        charging = bool(sps.BatteryFlag & 8) or (plugged and has_battery)
        pct = int(sps.BatteryLifePercent) if sps.BatteryLifePercent <= 100 else None
        return {
            "has_battery": has_battery,
            "plugged": plugged,
            "charging": charging,
            "battery_pct": pct,
        }
    except Exception:
        return {"has_battery": False, "plugged": False, "charging": False, "battery_pct": None}


def query_connected_bluetooth_devices() -> Dict[str, Dict[str, object]]:
    """Return connected Bluetooth devices keyed by ContainerId -> {name, battery}."""
    if sys.platform != "win32":
        return {}

    grouped: Dict[str, Dict[str, object]] = {}
    invalid_handle = ctypes.c_void_p(-1).value

    for enumerator in ("BTHENUM", "BTHLE", "BTHLEDevice"):
        handle = _setupapi.SetupDiGetClassDevsW(None, enumerator, None, 0x02 | 0x04)
        if not handle or handle == invalid_handle:
            continue
        try:
            info = _SP_DEVINFO_DATA()
            info.cbSize = ctypes.sizeof(_SP_DEVINFO_DATA)
            idx = 0
            while _setupapi.SetupDiEnumDeviceInfo(handle, idx, ctypes.byref(info)):
                idx += 1
                raw_name = _prop_str(handle, info, _K_FRIENDLY) or _prop_str(handle, info, _K_NAME)
                if not raw_name or raw_name.strip().lower() in _IGNORED_BT_NAMES:
                    continue

                conn = _prop_byte(handle, info, _K_CONNECTED)
                bat = _prop_byte(handle, info, _K_BATTERY)
                cid = _prop_guid(handle, info, _K_CONTAINER) or _clean_bt_name(raw_name).lower()

                entry = grouped.setdefault(cid, {
                    "connected": False,
                    "battery": None,
                    "names": [],
                })
                if conn and conn != 0:
                    entry["connected"] = True
                if bat is not None and 0 <= bat <= 100:
                    # Keep highest valid battery reading within the device container
                    prev_bat = entry["battery"]
                    if prev_bat is None or bat > prev_bat:
                        entry["battery"] = bat
                entry["names"].append(raw_name)
        finally:
            _setupapi.SetupDiDestroyDeviceInfoList(handle)

    connected: Dict[str, Dict[str, object]] = {}
    for cid, entry in grouped.items():
        if not entry["connected"]:
            continue
        names: List[str] = entry["names"]
        best_raw = min(names, key=_rank_bt_candidate) if names else "Bluetooth Device"
        connected[cid] = {
            "name": _clean_bt_name(best_raw) or best_raw,
            "battery": entry["battery"],
        }
    return connected


class DeviceNotificationMonitor(QThread):
    """Background monitor emitting signals when Bluetooth connects or AC charger plugs in."""

    bluetooth_connected = Signal(str, object)   # (device_name, battery_pct_or_None)
    bluetooth_updated = Signal(str, object)     # (device_name, battery_pct)
    charger_connected = Signal(object)          # (battery_pct_or_None)

    def __init__(self, poll_interval_s: float = 1.2, parent=None):
        super().__init__(parent)
        self._poll_interval = max(0.5, float(poll_interval_s))
        self._stop_event = threading.Event()
        self._prev_bt: Optional[Dict[str, Dict[str, object]]] = None
        self._prev_plugged: Optional[bool] = None
        self._recent_bt_connect: Dict[str, float] = {}

    def stop(self) -> None:
        self._stop_event.set()

    def _poll_once(self) -> None:
        now = time.monotonic()

        # 1. Power / Charger check
        pwr = query_power_status()
        plugged = bool(pwr["plugged"])
        has_battery = bool(pwr["has_battery"])
        if self._prev_plugged is None:
            self._prev_plugged = plugged
        else:
            if not self._prev_plugged and plugged and has_battery:
                self.charger_connected.emit(pwr["battery_pct"])
            self._prev_plugged = plugged

        # 2. Bluetooth connections check
        cur_bt = query_connected_bluetooth_devices()
        if self._prev_bt is None:
            self._prev_bt = cur_bt
            return

        for cid, info in cur_bt.items():
            name = str(info["name"])
            bat = info["battery"]
            if cid not in self._prev_bt:
                self._recent_bt_connect[cid] = now
                self.bluetooth_connected.emit(name, bat)
            else:
                prev_bat = self._prev_bt[cid].get("battery")
                if prev_bat is None and bat is not None:
                    # HFP/BLE battery property often populates 1-3s after initial link
                    conn_ts = self._recent_bt_connect.get(cid, 0.0)
                    if (now - conn_ts) <= 6.0:
                        self.bluetooth_updated.emit(name, bat)

        # Prune old recent connect timestamps
        stale = [cid for cid, ts in self._recent_bt_connect.items() if cid not in cur_bt or (now - ts) > 8.0]
        for cid in stale:
            self._recent_bt_connect.pop(cid, None)

        self._prev_bt = cur_bt

    def run(self) -> None:
        if sys.platform != "win32":
            return
        while not self._stop_event.is_set():
            try:
                self._poll_once()
            except Exception:
                pass
            self._stop_event.wait(self._poll_interval)
