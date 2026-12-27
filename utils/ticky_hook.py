"""
Ultra-lightweight hook CLI and MCP stdio bridge for Ticky Agent Bridge.

Invoked via `Ticky.exe --ticky-hook` / `python main.py --ticky-hook` (zero Qt import)
so Antigravity, Claude Code, OpenCode, Qoder, and custom CLI tools execute in <40ms.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.request
from typing import Any, Dict, List, Optional

BRIDGE_INFO_PATH = os.path.join(os.path.expanduser("~"), ".ticky_agent_bridge.json")


def _load_bridge_info() -> Optional[dict]:
    if not os.path.isfile(BRIDGE_INFO_PATH):
        return None
    try:
        with open(BRIDGE_INFO_PATH, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        if int(data.get("port") or 0) > 0 and data.get("token"):
            return data
    except Exception:
        pass
    return None


def _http_post_json(url: str, token: str, obj: dict, timeout: float = 3.0) -> Optional[dict]:
    req = urllib.request.Request(
        url,
        data=json.dumps(obj).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {token}",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except Exception:
        return None


def _http_get_json(url: str, token: str, timeout: float = 35.0) -> Optional[dict]:
    req = urllib.request.Request(
        url,
        headers={"Authorization": f"Bearer {token}"},
        method="GET",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except Exception:
        return None


def _clean_summary(text: str, max_len: int = 140) -> str:
    txt = re.sub(r"```[\s\S]*?```", " ", str(text or ""))
    txt = re.sub(r"[`*_#>|]", " ", txt)
    txt = re.sub(r"\s+", " ", txt).strip()
    if len(txt) <= max_len:
        return txt
    return txt[: max_len - 1].rstrip() + "…"


def extract_antigravity_summary(transcript_path: str) -> str:
    """Read tail lines of an Antigravity transcript.jsonl to extract a brief response."""
    if not transcript_path or not os.path.isfile(transcript_path):
        return ""
    try:
        size = os.path.getsize(transcript_path)
        read_bytes = min(size, 64 * 1024)
        with open(transcript_path, "rb") as fh:
            if size > read_bytes:
                fh.seek(size - read_bytes)
            tail = fh.read().decode("utf-8", errors="replace")
        for line in reversed(tail.splitlines()):
            line = line.strip()
            if not line or not line.startswith("{"):
                continue
            try:
                obj = json.loads(line)
            except Exception:
                continue
            src = str(obj.get("source") or obj.get("role") or "").upper()
            typ = str(obj.get("type") or "").upper()
            if src in ("MODEL", "ASSISTANT") and typ in ("PLANNER_RESPONSE", "FINAL_RESPONSE", "TEXT", "MESSAGE", ""):
                for key in ("content", "response", "text", "message"):
                    val = obj.get(key)
                    if isinstance(val, str) and val.strip():
                        return _clean_summary(val)
        return ""
    except Exception:
        return ""


def _ancestor_hwnd_for_current_process() -> int:
    if sys.platform != "win32":
        return 0
    try:
        from utils.agent_bridge_service import find_agent_hwnd
        return int(find_agent_hwnd(pid=os.getppid()))
    except Exception:
        return 0


def _normalize_hook_event(agent: str, kind_override: str, summary_override: str, stdin_obj: dict) -> Optional[dict]:
    """Convert raw hook JSON (Antigravity / Claude Code / generic CLI) into Ticky Bridge event."""
    hook_event = str(
        stdin_obj.get("hookEventName") or stdin_obj.get("hook_event_name") or ""
    ).strip()

    ws_list = stdin_obj.get("workspacePaths") or []
    workspace = ""
    if isinstance(ws_list, list) and ws_list:
        workspace = str(ws_list[0])
    elif stdin_obj.get("cwd"):
        workspace = str(stdin_obj.get("cwd"))

    if kind_override in ("completed", "permission", "input"):
        return {
            "agent": agent,
            "kind": kind_override,
            "title": str(stdin_obj.get("title") or ""),
            "summary": summary_override or str(stdin_obj.get("summary") or stdin_obj.get("message") or "Update from agent"),
            "choices": stdin_obj.get("choices") or [],
            "workspace": workspace,
            "blocking": kind_override in ("permission", "input"),
        }

    # --- Antigravity Stop / Claude Code Stop ---
    if hook_event == "Stop" or "terminationReason" in stdin_obj or "stop_hook_active" in stdin_obj:
        reason = str(stdin_obj.get("terminationReason") or "")
        if reason in ("USER_CANCELED",) or stdin_obj.get("continuationActive"):
            return None
        summary = summary_override
        if not summary:
            summary = str(stdin_obj.get("last_assistant_message") or stdin_obj.get("summary") or "").strip()
        if not summary and stdin_obj.get("transcriptPath"):
            summary = extract_antigravity_summary(str(stdin_obj["transcriptPath"]))
        if not summary and stdin_obj.get("transcript_path"):
            summary = extract_antigravity_summary(str(stdin_obj["transcript_path"]))
        if not summary:
            summary = "Task completed"
        return {
            "agent": agent,
            "kind": "completed",
            "title": "Task Complete",
            "summary": _clean_summary(summary),
            "workspace": workspace,
            "blocking": False,
        }

    # --- Antigravity PreToolUse or Claude PermissionRequest / PreToolUse ---
    tool_call = stdin_obj.get("toolCall") if isinstance(stdin_obj.get("toolCall"), dict) else None
    tool_name = str(
        (tool_call or {}).get("name")
        or stdin_obj.get("tool_name")
        or stdin_obj.get("toolName")
        or ""
    ).strip()
    tool_args = (tool_call or {}).get("args") or stdin_obj.get("tool_input") or stdin_obj.get("args") or {}
    if not isinstance(tool_args, dict):
        tool_args = {}

    if hook_event in ("PreToolUse", "PermissionRequest") or tool_name:
        if tool_name in ("ask_question", "AskUserQuestion"):
            qs = tool_args.get("questions")
            q_text = ""
            choices: List[str] = []
            if isinstance(qs, list) and qs and isinstance(qs[0], dict):
                q_text = str(qs[0].get("question") or qs[0].get("header") or "").strip()
                opts = qs[0].get("options") or []
                if isinstance(opts, list):
                    choices = [str(o.get("label") if isinstance(o, dict) else o).strip() for o in opts[:4]]
            else:
                q_text = str(tool_args.get("question") or "Agent is waiting for your input").strip()
            return {
                "agent": agent,
                "kind": "input",
                "title": "Waiting for Input",
                "summary": _clean_summary(q_text or "Agent needs clarification"),
                "choices": choices,
                "workspace": workspace,
                "blocking": False,
            }

        target_desc = ""
        if "CommandLine" in tool_args or "command" in tool_args:
            target_desc = f"Run: {tool_args.get('CommandLine') or tool_args.get('command')}"
        elif "Path" in tool_args or "TargetFile" in tool_args or "file_path" in tool_args:
            fpath = str(tool_args.get("Path") or tool_args.get("TargetFile") or tool_args.get("file_path"))
            target_desc = f"{tool_name}: {os.path.basename(fpath) or fpath}"
        elif tool_name:
            target_desc = f"Allow {tool_name}?"
        else:
            target_desc = str(stdin_obj.get("message") or "Permission requested")

        return {
            "agent": agent,
            "kind": "permission",
            "title": "Permission Request",
            "summary": _clean_summary(target_desc),
            "workspace": workspace,
            "blocking": True,
            "_raw_event": hook_event,
        }

    # --- Generic Notification / Input ---
    msg = summary_override or str(stdin_obj.get("message") or stdin_obj.get("summary") or "")
    if hook_event == "Notification" or msg:
        is_wait = "wait" in msg.lower() or "input" in msg.lower() or "question" in msg.lower()
        return {
            "agent": agent,
            "kind": "input" if is_wait else "completed",
            "title": "Waiting for Input" if is_wait else "Update",
            "summary": _clean_summary(msg or "Agent notification"),
            "workspace": workspace,
            "blocking": False,
        }

    return None


def _format_hook_stdout(agent: str, raw_event: str, decision: str) -> dict:
    dec = decision if decision in ("allow", "deny", "ask") else "ask"
    if raw_event == "PermissionRequest" or ("claude" in agent.lower() and raw_event == "PermissionRequest"):
        if dec == "ask":
            return {}
        return {
            "hookSpecificOutput": {
                "hookEventName": "PermissionRequest",
                "decision": {"behavior": "allow" if dec == "allow" else "deny"},
            }
        }
    return {"decision": dec, "reason": "Decision selected in Ticky Notch"}


def run_hook_cli(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--ticky-hook", action="store_true")
    parser.add_argument("--agent", default="Antigravity")
    parser.add_argument("--kind", default="auto")
    parser.add_argument("--summary", default="")
    parser.add_argument("--timeout", type=float, default=28.0)
    args, _unknown = parser.parse_known_args(argv)

    stdin_obj: dict = {}
    try:
        if sys.stdin is not None and not sys.stdin.isatty():
            raw_in = sys.stdin.read()
            if raw_in and raw_in.strip().startswith("{"):
                stdin_obj = json.loads(raw_in)
    except Exception:
        stdin_obj = {}

    info = _load_bridge_info()
    if not info:
        sys.stdout.write("{}\n")
        return 0

    ev = _normalize_hook_event(args.agent, args.kind, args.summary, stdin_obj)
    if not ev:
        sys.stdout.write("{}\n")
        return 0

    raw_event = str(ev.pop("_raw_event", ""))
    ev["window_hwnd"] = _ancestor_hwnd_for_current_process()
    ev["window_hint"] = args.agent
    ev["timeout_sec"] = float(args.timeout)

    base = f"http://127.0.0.1:{int(info['port'])}"
    res = _http_post_json(f"{base}/v1/event", str(info["token"]), ev, timeout=3.0)
    if not res or not res.get("ok") or res.get("ignored") or not res.get("requires_decision"):
        sys.stdout.write("{}\n")
        return 0

    eid = str(res["id"])
    dec_res = _http_get_json(
        f"{base}/v1/decision?id={eid}&timeout={float(args.timeout):.1f}",
        str(info["token"]),
        timeout=float(args.timeout) + 2.0,
    )
    decision = str((dec_res or {}).get("decision") or "ask")
    out_obj = _format_hook_stdout(args.agent, raw_event, decision)
    sys.stdout.write(json.dumps(out_obj) + "\n")
    sys.stdout.flush()
    return 0


# ----------------------------------------------------------------------
# Minimal JSON-RPC 2.0 MCP Stdio Bridge (--ticky-mcp)
# ----------------------------------------------------------------------

_MCP_TOOLS = [
    {
        "name": "ticky_notify_done",
        "description": "Send a short task completion summary to Ticky Notch with a Switch button back to this window.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "summary": {"type": "string", "description": "Brief 1-2 line summary of completed work."},
                "agent": {"type": "string", "description": "Agent display name (e.g. OpenCode, Qoder)."},
            },
            "required": ["summary"],
        },
    },
    {
        "name": "ticky_request_permission",
        "description": "Ask the user for Allow / Deny permission directly in Ticky Notch and wait for their choice.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "action": {"type": "string", "description": "Action requiring approval (e.g. Access C:\\foo or run command)."},
                "agent": {"type": "string"},
                "timeout_sec": {"type": "number"},
            },
            "required": ["action"],
        },
    },
    {
        "name": "ticky_ask_user",
        "description": "Prompt the user for a quick reply or choice inside Ticky Notch.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "question": {"type": "string"},
                "choices": {"type": "array", "items": {"type": "string"}},
                "agent": {"type": "string"},
                "timeout_sec": {"type": "number"},
            },
            "required": ["question"],
        },
    },
]


def _call_mcp_tool(name: str, arguments: dict) -> dict:
    info = _load_bridge_info()
    if not info:
        return {"content": [{"type": "text", "text": "Ticky Agent Bridge is offline."}], "isError": True}

    base = f"http://127.0.0.1:{int(info['port'])}"
    token = str(info["token"])
    hwnd = _ancestor_hwnd_for_current_process()
    agent = str(arguments.get("agent") or "Agent")

    if name == "ticky_notify_done":
        ev = {
            "agent": agent,
            "kind": "completed",
            "title": "Task Complete",
            "summary": _clean_summary(arguments.get("summary") or "Task completed"),
            "window_hwnd": hwnd,
            "blocking": False,
        }
        _http_post_json(f"{base}/v1/event", token, ev, timeout=3.0)
        return {"content": [{"type": "text", "text": "Notification displayed in Ticky Notch."}]}

    timeout_s = max(5.0, min(115.0, float(arguments.get("timeout_sec") or 45.0)))
    if name == "ticky_request_permission":
        ev = {
            "agent": agent,
            "kind": "permission",
            "title": "Permission Request",
            "summary": _clean_summary(arguments.get("action") or "Permission requested"),
            "window_hwnd": hwnd,
            "blocking": True,
            "timeout_sec": timeout_s,
        }
        res = _http_post_json(f"{base}/v1/event", token, ev, timeout=3.0)
        if not res or not res.get("id"):
            return {"content": [{"type": "text", "text": "decision: ask"}]}
        dec = _http_get_json(f"{base}/v1/decision?id={res['id']}&timeout={timeout_s:.1f}", token, timeout=timeout_s + 2.0)
        return {"content": [{"type": "text", "text": json.dumps(dec or {"decision": "ask"})}]}

    if name == "ticky_ask_user":
        ev = {
            "agent": agent,
            "kind": "input",
            "title": "Input Needed",
            "summary": _clean_summary(arguments.get("question") or "Waiting for reply"),
            "choices": arguments.get("choices") or [],
            "window_hwnd": hwnd,
            "blocking": True,
            "timeout_sec": timeout_s,
        }
        res = _http_post_json(f"{base}/v1/event", token, ev, timeout=3.0)
        if not res or not res.get("id"):
            return {"content": [{"type": "text", "text": "No response (bridge unavailable)."}]}
        dec = _http_get_json(f"{base}/v1/decision?id={res['id']}&timeout={timeout_s:.1f}", token, timeout=timeout_s + 2.0)
        return {"content": [{"type": "text", "text": json.dumps(dec or {"resolved": False})}]}

    return {"content": [{"type": "text", "text": f"Unknown tool: {name}"}], "isError": True}


def run_mcp_stdio() -> int:
    while True:
        line = sys.stdin.readline()
        if not line:
            break
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except Exception:
            continue

        method = msg.get("method")
        mid = msg.get("id")
        params = msg.get("params") or {}

        if method == "notifications/initialized" or mid is None:
            continue

        result: Any = {}
        if method == "initialize":
            result = {
                "protocolVersion": "2024-11-05",
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "ticky-agent-bridge", "version": "1.0.0"},
            }
        elif method == "tools/list":
            result = {"tools": _MCP_TOOLS}
        elif method == "tools/call":
            result = _call_mcp_tool(str(params.get("name") or ""), params.get("arguments") or {})

        reply = {"jsonrpc": "2.0", "id": mid, "result": result}
        sys.stdout.write(json.dumps(reply) + "\n")
        sys.stdout.flush()
    return 0


if __name__ == "__main__":
    if "--mcp" in sys.argv or "--ticky-mcp" in sys.argv:
        sys.exit(run_mcp_stdio())
    sys.exit(run_hook_cli(sys.argv[1:]))
