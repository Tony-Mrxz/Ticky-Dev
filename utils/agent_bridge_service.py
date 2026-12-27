"""
Ticky Agent Bridge Service: connects external background AI agents (Antigravity,
Claude Code, OpenCode, Qoder, and user-linked custom agents) to Ticky's Notch.

Provides:
- Loopback HTTP server (`127.0.0.1`) with bearer token stored in `~/.ticky_agent_bridge.json`
- Async event notifications (`completed`) and blocking approval/input gates (`permission`, `input`)
- Reliable Win32 window lookup & foreground focusing (`Switch` / navigate action)
- Non-destructive auto-linkers and copyable snippets for Antigravity, Claude Code, MCP, & custom webhooks
"""

from __future__ import annotations

import json
import os
import re
import secrets
import shutil
import sys
import threading
import urllib.parse
import uuid
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Dict, List, Optional

import psutil
from PySide6.QtCore import QObject, Signal

from utils import config

BRIDGE_INFO_PATH = os.path.join(os.path.expanduser("~"), ".ticky_agent_bridge.json")

AGENT_COLORS = {
    "antigravity": "#38BDF8",
    "claude code": "#F59E0B",
    "claude": "#F59E0B",
    "opencode": "#10B981",
    "qoder": "#A855F7",
}

_PRESET_KEY_MAP = {
    "antigravity": "antigravity",
    "claude code": "claude_code",
    "claude": "claude_code",
    "opencode": "opencode",
    "qoder": "qoder",
}


def _is_client_disconnect(exc: BaseException) -> bool:
    return isinstance(exc, (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, TimeoutError)) or (
        isinstance(exc, OSError) and getattr(exc, "winerror", None) in (10053, 10054)
    )


def _agent_color(agent_name: str, explicit_color: str = "") -> str:
    if explicit_color and re.match(r"^#[0-9A-Fa-f]{6}$", explicit_color.strip()):
        return explicit_color.strip()
    key = (agent_name or "").strip().lower()
    if key in AGENT_COLORS:
        return AGENT_COLORS[key]
    for custom in config.load_agent_bridge_custom_agents():
        if str(custom.get("name") or "").strip().lower() == key:
            c = str(custom.get("color") or "").strip()
            if re.match(r"^#[0-9A-Fa-f]{6}$", c):
                return c
    return "#38BDF8"


def _agent_allows_event(agent_name: str, kind: str) -> bool:
    key = (agent_name or "").strip().lower()
    preset_id = _PRESET_KEY_MAP.get(key)
    flag_key = {
        "completed": "notify_done",
        "permission": "gate_permissions",
        "input": "alert_input",
    }.get(kind, "notify_done")

    if preset_id:
        presets = config.load_agent_bridge_presets()
        cfg = presets.get(preset_id, {})
        return bool(cfg.get("enabled", True)) and bool(cfg.get(flag_key, True))

    for custom in config.load_agent_bridge_custom_agents():
        if str(custom.get("name") or "").strip().lower() == key:
            if not custom.get("enabled", True):
                return False
            return bool(custom.get(flag_key, True))
    return True


# ----------------------------------------------------------------------
# Win32 Window Discovery & Foreground Switching
# ----------------------------------------------------------------------

def find_agent_hwnd(pid: Optional[int] = None, hint: str = "", workspace: str = "") -> int:
    """Locate the best visible GUI window HWND for the calling AI agent."""
    if sys.platform != "win32":
        return 0
    try:
        import ctypes
        from ctypes import wintypes

        user32 = ctypes.windll.user32
        own_pid = os.getpid()
        ancestor_pids: List[int] = []
        if pid:
            try:
                proc = psutil.Process(int(pid))
                ancestor_pids.append(proc.pid)
                for parent in proc.parents():
                    if parent.pid != own_pid:
                        ancestor_pids.append(parent.pid)
            except Exception:
                ancestor_pids.append(int(pid))

        candidates: List[tuple[int, int]] = []  # (score, hwnd)
        ws_base = os.path.basename(workspace.rstrip("\\/")) if workspace else ""
        hint_low = (hint or "").strip().lower()
        ws_low = ws_base.lower()

        WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, ctypes.c_ssize_t)

        def _enum_cb(hwnd, _lparam):
            if not user32.IsWindowVisible(hwnd):
                return True
            tlen = user32.GetWindowTextLengthW(hwnd)
            if tlen <= 0:
                return True
            wpid = wintypes.DWORD(0)
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(wpid))
            if int(wpid.value) == own_pid:
                return True

            buf = ctypes.create_unicode_buffer(tlen + 1)
            user32.GetWindowTextW(hwnd, buf, tlen + 1)
            title = buf.value or ""
            title_low = title.lower()
            if title_low in ("program manager", "default ime", "msctfime ui"):
                return True

            score = 0
            if int(wpid.value) in ancestor_pids:
                depth = ancestor_pids.index(int(wpid.value))
                score += max(40, 120 - depth * 12)

            if ws_low and ws_low in title_low:
                score += 65
            if hint_low and hint_low in title_low:
                score += 45
            else:
                try:
                    pname = psutil.Process(int(wpid.value)).name().lower()
                    if hint_low and hint_low in pname:
                        score += 50
                except Exception:
                    pass

            if score > 0:
                candidates.append((score, int(hwnd)))
            return True

        cb = WNDENUMPROC(_enum_cb)
        user32.EnumWindows(cb, 0)
        if not candidates:
            return 0
        candidates.sort(key=lambda pair: pair[0], reverse=True)
        return candidates[0][1]
    except Exception:
        return 0


def focus_agent_window(hwnd: int = 0, hint: str = "", workspace: str = "") -> bool:
    """Restore and bring an agent's IDE/Terminal window into foreground focus."""
    if sys.platform != "win32":
        return False
    try:
        import ctypes
        from ctypes import wintypes

        user32 = ctypes.windll.user32
        kernel32 = ctypes.windll.kernel32
        target = int(hwnd or 0)
        if not target or not user32.IsWindow(target):
            target = find_agent_hwnd(pid=None, hint=hint, workspace=workspace)
        if not target or not user32.IsWindow(target):
            return False

        SW_RESTORE = 9
        if user32.IsIconic(target):
            user32.ShowWindow(target, SW_RESTORE)

        fg = user32.GetForegroundWindow()
        cur_tid = kernel32.GetCurrentThreadId()
        fg_tid = user32.GetWindowThreadProcessId(fg, None) if fg else 0
        tgt_tid = user32.GetWindowThreadProcessId(target, None)

        attached_fg = False
        attached_tgt = False
        try:
            if fg_tid and fg_tid != cur_tid:
                attached_fg = bool(user32.AttachThreadInput(wintypes.DWORD(cur_tid), wintypes.DWORD(fg_tid), True))
            if tgt_tid and tgt_tid != cur_tid:
                attached_tgt = bool(user32.AttachThreadInput(wintypes.DWORD(cur_tid), wintypes.DWORD(tgt_tid), True))
            user32.BringWindowToTop(target)
            user32.SetForegroundWindow(target)
        finally:
            if attached_tgt:
                user32.AttachThreadInput(wintypes.DWORD(cur_tid), wintypes.DWORD(tgt_tid), False)
            if attached_fg:
                user32.AttachThreadInput(wintypes.DWORD(cur_tid), wintypes.DWORD(fg_tid), False)
        return True
    except Exception:
        return False


# ----------------------------------------------------------------------
# Loopback HTTP Bridge Server
# ----------------------------------------------------------------------

class _BridgeHTTPServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, server_address, handler_class, bridge_service: "AgentBridgeService"):
        self.bridge_service = bridge_service
        super().__init__(server_address, handler_class)

    def handle_error(self, request, client_address):
        _, exc, _ = sys.exc_info()
        if exc is not None and _is_client_disconnect(exc):
            return
        super().handle_error(request, client_address)


class _BridgeHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, format, *args):
        pass

    def handle(self):
        try:
            super().handle()
        except OSError as exc:
            if _is_client_disconnect(exc):
                self.close_connection = True
                return
            raise

    def finish(self):
        try:
            super().finish()
        except OSError as exc:
            if not _is_client_disconnect(exc):
                raise

    def _service(self) -> "AgentBridgeService":
        return self.server.bridge_service  # type: ignore[attr-defined]

    def _authorized(self) -> bool:
        svc = self._service()
        auth = self.headers.get("Authorization", "")
        token = self.headers.get("X-Ticky-Token", "")
        if auth.startswith("Bearer ") and secrets.compare_digest(auth[7:].strip(), svc.token):
            return True
        if token and secrets.compare_digest(token.strip(), svc.token):
            return True
        return False

    def _send_json(self, obj: dict, status: int = 200) -> None:
        raw = json.dumps(obj).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        if not self._authorized():
            self._send_json({"error": "Unauthorized"}, 401)
            return
        svc = self._service()
        parsed = urllib.parse.urlparse(self.path)
        query = urllib.parse.parse_qs(parsed.query)

        if parsed.path == "/v1/status":
            self._send_json({"ok": True, "port": svc.port})
            return

        if parsed.path == "/v1/decision":
            eid = (query.get("id") or [""])[0]
            try:
                timeout_s = max(1.0, min(120.0, float((query.get("timeout") or ["30"])[0])))
            except Exception:
                timeout_s = 30.0
            res = svc.wait_for_decision(eid, timeout_s=timeout_s)
            self._send_json(res, 200 if res.get("found", True) else 404)
            return

        self.send_error(HTTPStatus.NOT_FOUND)

    def do_POST(self):
        if not self._authorized():
            self._send_json({"error": "Unauthorized"}, 401)
            return
        svc = self._service()
        parsed = urllib.parse.urlparse(self.path)

        if parsed.path == "/v1/event":
            try:
                clen = min(256 * 1024, max(0, int(self.headers.get("Content-Length", "0"))))
                raw = self.rfile.read(clen) if clen else b"{}"
                payload = json.loads(raw.decode("utf-8"))
                info = svc.submit_event(payload)
                self._send_json(info, 200)
            except Exception as exc:
                self._send_json({"error": str(exc)}, 400)
            return

        self.send_error(HTTPStatus.NOT_FOUND)


class AgentBridgeService(QObject):
    """Manages background AI agent notifications, permission gates, and window focus."""

    event_received = Signal(dict)
    event_expired = Signal(str)
    state_changed = Signal(bool)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.token = secrets.token_urlsafe(16)
        self.port = 0
        self._server: Optional[_BridgeHTTPServer] = None
        self._thread: Optional[threading.Thread] = None
        self._lock = threading.Lock()
        self._gates: Dict[str, Dict[str, Any]] = {}

    def is_running(self) -> bool:
        return self._server is not None and self.port > 0

    def start(self) -> int:
        if self.is_running():
            return self.port
        self.token = secrets.token_urlsafe(16)
        self._server = _BridgeHTTPServer(("127.0.0.1", 0), _BridgeHandler, self)
        self.port = int(self._server.server_address[1])
        self._thread = threading.Thread(target=self._server.serve_forever, name="TickyAgentBridge", daemon=True)
        self._thread.start()
        self._write_discovery_file()
        self.state_changed.emit(True)
        return self.port

    def stop(self) -> None:
        srv = self._server
        self._server = None
        self.port = 0
        with self._lock:
            for gate in self._gates.values():
                gate["decision"] = gate.get("decision") or "ask"
                gate["event"].set()
            self._gates.clear()
        if srv is not None:
            try:
                srv.shutdown()
                srv.server_close()
            except Exception:
                pass
        self._remove_discovery_file()
        self.state_changed.emit(False)

    def refresh_from_config(self) -> None:
        if config.load_agent_bridge_enabled(True):
            if not self.is_running():
                self.start()
        else:
            if self.is_running():
                self.stop()

    def _write_discovery_file(self) -> None:
        try:
            tmp = BRIDGE_INFO_PATH + ".tmp"
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump({"port": self.port, "token": self.token, "pid": os.getpid()}, fh)
            os.replace(tmp, BRIDGE_INFO_PATH)
        except Exception:
            pass

    def _remove_discovery_file(self) -> None:
        try:
            if os.path.isfile(BRIDGE_INFO_PATH):
                with open(BRIDGE_INFO_PATH, "r", encoding="utf-8") as fh:
                    info = json.load(fh)
                if info.get("pid") == os.getpid():
                    os.remove(BRIDGE_INFO_PATH)
        except Exception:
            pass

    def submit_event(self, payload: dict) -> dict:
        if not isinstance(payload, dict):
            raise ValueError("Payload must be a JSON object")

        agent = str(payload.get("agent") or "Agent").strip()[:28] or "Agent"
        kind = str(payload.get("kind") or "completed").strip().lower()
        if kind not in ("completed", "permission", "input"):
            kind = "completed"

        if not _agent_allows_event(agent, kind):
            return {"ok": True, "ignored": True, "decision": "ask"}

        eid = uuid.uuid4().hex[:12]
        choices = payload.get("choices") or []
        if isinstance(choices, list):
            choices = [str(c).strip()[:36] for c in choices if str(c).strip()][:4]
        else:
            choices = []

        requires_decision = kind in ("permission", "input") and bool(payload.get("blocking", kind in ("permission", "input")))
        timeout_sec = max(2.0, min(120.0, float(payload.get("timeout_sec") or 28.0)))

        ev_obj = {
            "id": eid,
            "agent": agent,
            "color": _agent_color(agent, str(payload.get("color") or "")),
            "kind": kind,
            "title": str(payload.get("title") or "").strip()[:60],
            "summary": str(payload.get("summary") or "").strip()[:260],
            "choices": choices,
            "window_hwnd": int(payload.get("window_hwnd") or 0),
            "window_hint": str(payload.get("window_hint") or agent).strip(),
            "workspace": str(payload.get("workspace") or "").strip(),
            "requires_decision": requires_decision,
            "timeout_sec": timeout_sec,
        }

        if requires_decision:
            with self._lock:
                self._gates[eid] = {
                    "event": threading.Event(),
                    "decision": "",
                    "text": "",
                    "resolved": False,
                }

        self.event_received.emit(ev_obj)
        return {"ok": True, "id": eid, "requires_decision": requires_decision}

    def resolve_event(self, event_id: str, decision: str, text: str = "") -> bool:
        with self._lock:
            gate = self._gates.get(event_id)
            if not gate:
                return False
            gate["decision"] = str(decision or "allow").strip().lower()
            gate["text"] = str(text or "")
            gate["resolved"] = True
            gate["event"].set()
            return True

    def wait_for_decision(self, event_id: str, timeout_s: float = 28.0) -> dict:
        with self._lock:
            gate = self._gates.get(event_id)
        if not gate:
            return {"found": False, "resolved": False, "decision": "ask"}

        signaled = gate["event"].wait(timeout=max(1.0, float(timeout_s)))
        with self._lock:
            entry = self._gates.pop(event_id, None) or gate

        if not signaled or not entry.get("resolved"):
            self.event_expired.emit(event_id)
            return {"found": True, "resolved": False, "decision": "ask", "timeout": True}

        return {
            "found": True,
            "resolved": True,
            "decision": entry.get("decision") or "allow",
            "text": entry.get("text") or "",
        }

    def switch_to_event_window(self, event: dict) -> bool:
        return focus_agent_window(
            hwnd=int(event.get("window_hwnd") or 0),
            hint=str(event.get("window_hint") or event.get("agent") or ""),
            workspace=str(event.get("workspace") or ""),
        )


# ----------------------------------------------------------------------
# Agent Hook Command Formatting & Config Auto-Linkers
# ----------------------------------------------------------------------

def build_hook_command_args(agent_name: str, extra_flags: Optional[List[str]] = None) -> List[str]:
    flags = ["--ticky-hook", "--agent", agent_name]
    if extra_flags:
        flags.extend(extra_flags)
    if getattr(sys, "frozen", False):
        return [sys.executable] + flags
    repo_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return [sys.executable, os.path.join(repo_root, "main.py")] + flags


def build_hook_command_string(agent_name: str, extra_flags: Optional[List[str]] = None) -> str:
    args = build_hook_command_args(agent_name, extra_flags=extra_flags)
    return " ".join(f'"{a}"' if (" " in a or "\\" in a) else a for a in args)


def build_mcp_server_config() -> dict:
    """Return a universal MCP server config block compatible with OpenCode, Qoder, Claude Code, Antigravity."""
    if getattr(sys, "frozen", False):
        return {"command": sys.executable, "args": ["--ticky-mcp"]}
    repo_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return {"command": sys.executable, "args": [os.path.join(repo_root, "main.py"), "--ticky-mcp"]}


def build_webhook_snippet(agent_name: str, port: int = 0, token: str = "<TOKEN>") -> str:
    url = f"http://127.0.0.1:{port or '<PORT>'}/v1/event"
    return (
        f"POST {url}\n"
        f"Authorization: Bearer {token}\n"
        f'Body: {{"agent": "{agent_name}", "kind": "completed", "summary": "Finished build"}}'
    )


def _antigravity_hooks_path() -> str:
    return os.path.join(os.path.expanduser("~"), ".gemini", "config", "hooks.json")


def _claude_settings_path() -> str:
    return os.path.join(os.path.expanduser("~"), ".claude", "settings.json")


def _read_json_file(path: str) -> dict:
    if not os.path.isfile(path):
        return {}
    with open(path, "r", encoding="utf-8") as fh:
        data = json.load(fh)
    return data if isinstance(data, dict) else {}


def _write_json_file_with_backup(path: str, data: dict) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if os.path.isfile(path) and not os.path.isfile(path + ".ticky.bak"):
        shutil.copy2(path, path + ".ticky.bak")
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2)
    os.replace(tmp, path)


def is_antigravity_linked(path: Optional[str] = None) -> bool:
    p = path or _antigravity_hooks_path()
    try:
        data = _read_json_file(p)
        return "ticky-agent-notify" in data or "ticky-agent-gate" in data
    except Exception:
        return False


def link_antigravity_hooks(path: Optional[str] = None) -> str:
    p = path or _antigravity_hooks_path()
    data = _read_json_file(p)
    cmd = build_hook_command_string("Antigravity")

    data["ticky-agent-notify"] = {
        "enabled": True,
        "Stop": [
            {"type": "command", "command": cmd, "timeout": 10},
        ],
    }
    data["ticky-agent-gate"] = {
        "enabled": True,
        "PreToolUse": [
            {
                "matcher": "run_command|write_to_file|replace_file_content|multi_replace_file_content|ask_question",
                "hooks": [{"type": "command", "command": cmd, "timeout": 35}],
            }
        ],
    }
    _write_json_file_with_backup(p, data)
    return p


def unlink_antigravity_hooks(path: Optional[str] = None) -> str:
    p = path or _antigravity_hooks_path()
    if not os.path.isfile(p):
        return p
    data = _read_json_file(p)
    data.pop("ticky-agent-notify", None)
    data.pop("ticky-agent-gate", None)
    _write_json_file_with_backup(p, data)
    return p


def is_claude_code_linked(path: Optional[str] = None) -> bool:
    p = path or _claude_settings_path()
    try:
        data = _read_json_file(p)
        hooks = data.get("hooks", {})
        raw = json.dumps(hooks)
        return "--ticky-hook" in raw
    except Exception:
        return False


def _strip_ticky_claude_hooks(hook_list: list) -> list:
    cleaned = []
    for entry in hook_list or []:
        if not isinstance(entry, dict):
            cleaned.append(entry)
            continue
        inner = entry.get("hooks")
        if isinstance(inner, list):
            kept_inner = [h for h in inner if "--ticky-hook" not in str((h or {}).get("command", ""))]
            if kept_inner:
                copy_entry = dict(entry)
                copy_entry["hooks"] = kept_inner
                cleaned.append(copy_entry)
        elif "--ticky-hook" not in str(entry.get("command", "")):
            cleaned.append(entry)
    return cleaned


def link_claude_code_hooks(path: Optional[str] = None) -> str:
    p = path or _claude_settings_path()
    data = _read_json_file(p)
    hooks = data.setdefault("hooks", {})
    if not isinstance(hooks, dict):
        hooks = {}
        data["hooks"] = hooks

    cmd = build_hook_command_string("Claude Code")
    for event_key, timeout_s in (("Stop", 10), ("Notification", 10), ("PermissionRequest", 35)):
        lst = _strip_ticky_claude_hooks(hooks.get(event_key, []))
        lst.append({
            "matcher": "",
            "hooks": [{"type": "command", "command": cmd, "timeout": timeout_s}],
        })
        hooks[event_key] = lst

    _write_json_file_with_backup(p, data)
    return p


def unlink_claude_code_hooks(path: Optional[str] = None) -> str:
    p = path or _claude_settings_path()
    if not os.path.isfile(p):
        return p
    data = _read_json_file(p)
    hooks = data.get("hooks")
    if isinstance(hooks, dict):
        for event_key in list(hooks.keys()):
            if isinstance(hooks[event_key], list):
                hooks[event_key] = _strip_ticky_claude_hooks(hooks[event_key])
    _write_json_file_with_backup(p, data)
    return p
