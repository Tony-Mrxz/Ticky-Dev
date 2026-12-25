"""
Ticky Drop service: zero-app LAN file/text transfer over local HTTP + QR code.

Features:
- Lossless binary transfer (zero re-encoding, bit-for-byte original quality).
- Zero-copy PC -> Phone streaming (HTTP 206 Range + 256 KB chunks; no file size cap).
- Chunked binary Phone -> PC uploads (4 MB slices -> ~10 MB peak RAM, 2 GiB default cap + free-disk check).
- Accepts any file or folder on disk, clipboard text/links, or Bucket items.
- Optional Windows Mobile Hotspot WinRT toggle (SSID/passphrase + Wi-Fi QR).
"""

from __future__ import annotations

import json
import mimetypes
import os
import posixpath
import re
import secrets
import shutil
import socket
import subprocess
import sys
import threading
import time
import urllib.parse
import uuid
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Dict, List, Optional

import psutil
import segno
from PySide6.QtCore import QObject, QRectF, Qt, Signal
from PySide6.QtGui import QBrush, QColor, QPainter, QPixmap

from utils import bucket_service

DROP_RECEIVED_DIR = os.path.join(os.path.expanduser("~"), "Downloads", "Ticky Drop")
DEFAULT_MAX_UPLOAD_BYTES = 2 * 1024 * 1024 * 1024  # 2 GiB safe browser chunked cap
MIN_FREE_DISK_HEADROOM = 512 * 1024 * 1024         # Keep at least 512 MB free on disk
STREAM_CHUNK_BYTES = 256 * 1024
UPLOAD_SLICE_BYTES = 4 * 1024 * 1024


def format_bytes(n: int) -> str:
    n = max(0, int(n or 0))
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024 or unit == "TB":
            return f"{int(n)} B" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024.0
    return "0 B"


def get_lan_ip(prefer_hotspot: bool = False) -> str:
    """Resolve the active local Wi-Fi/LAN IPv4 address (or Windows Hotspot 192.168.137.1)."""
    hotspot_ip = None
    candidates: List[str] = []
    try:
        for iface, addrs in psutil.net_if_addrs().items():
            low_iface = iface.lower()
            for a in addrs:
                if getattr(a, "family", None) == socket.AF_INET:
                    ip = str(a.address or "")
                    if not ip or ip.startswith("127.") or ip.startswith("169.254."):
                        continue
                    if ip == "192.168.137.1":
                        hotspot_ip = ip
                    elif "vethernet" not in low_iface and "wsl" not in low_iface and "virtual" not in low_iface:
                        candidates.append(ip)
    except Exception:
        pass

    if prefer_hotspot and hotspot_ip:
        return hotspot_ip

    # Outbound socket trick determines which interface holds the real LAN route (sends 0 packets)
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.settimeout(0.2)
        sock.connect(("8.8.8.8", 80))
        route_ip = sock.getsockname()[0]
        sock.close()
        if route_ip and not route_ip.startswith("127."):
            return route_ip
    except Exception:
        pass

    if candidates:
        return candidates[0]
    if hotspot_ip:
        return hotspot_ip
    return "127.0.0.1"


def render_qr_pixmap(payload: str, size: int = 132) -> QPixmap:
    """Render a crisp white-backed QR code QPixmap from any payload string."""
    qr = segno.make(payload or "https://ticky.local", error="m")
    matrix = qr.matrix
    dim = len(matrix)
    quiet = 2
    total_modules = dim + quiet * 2

    canvas = QPixmap(size, size)
    canvas.fill(Qt.GlobalColor.transparent)
    painter = QPainter(canvas)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)

    # White rounded background ensures dark-mode notch contrast works on every phone camera
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QBrush(QColor("#FFFFFF")))
    painter.drawRoundedRect(QRectF(0.0, 0.0, float(size), float(size)), 10.0, 10.0)

    # Snap module size cleanly for razor-sharp edges
    mod_px = (size - 8.0) / float(total_modules)
    offset = 4.0
    painter.setBrush(QBrush(QColor("#090D16")))
    for r_idx, row in enumerate(matrix):
        for c_idx, cell in enumerate(row):
            if cell:
                rx = offset + (c_idx + quiet) * mod_px
                ry = offset + (r_idx + quiet) * mod_px
                painter.drawRect(QRectF(rx, ry, mod_px + 0.35, mod_px + 0.35))

    painter.end()
    return canvas


def build_wifi_qr_payload(ssid: str, password: str) -> str:
    """Format standard WIFI: QR URI accepted by iOS and Android cameras."""
    def _esc(s: str) -> str:
        return re.sub(r'([\\;,:"])', r'\\\1', s or "")
    sec = "WPA" if password else "nopass"
    return f"WIFI:T:{sec};S:{_esc(ssid)};P:{_esc(password)};;"


def _win_ps_hotspot(action: str) -> Dict[str, Any]:
    """Query, start, or stop Windows Mobile Hotspot via built-in WinRT API (hidden process)."""
    if sys.platform != "win32":
        return {"ok": False, "state": "Unsupported", "ssid": "", "password": "", "error": "Windows only"}

    script = (
        "$ErrorActionPreference='Stop';"
        "[Windows.Networking.Connectivity.NetworkInformation,Windows.Networking.Connectivity,ContentType=WindowsRuntime]|Out-Null;"
        "[Windows.Networking.NetworkOperators.NetworkOperatorTetheringManager,Windows.Networking.NetworkOperators,ContentType=WindowsRuntime]|Out-Null;"
        "$p=[Windows.Networking.Connectivity.NetworkInformation]::GetInternetConnectionProfile();"
        "if(-not $p){Write-Output 'NO_PROFILE'; exit 0};"
        "$tm=[Windows.Networking.NetworkOperators.NetworkOperatorTetheringManager]::CreateFromConnectionProfile($p);"
    )
    if action == "start":
        script += (
            "if($tm.TetheringOperationalState -ne 'On'){"
            "$op=$tm.StartTetheringAsync();"
            "while($op.Status -eq 'Started'){Start-Sleep -Milliseconds 120};"
            "};"
        )
    elif action == "stop":
        script += (
            "if($tm.TetheringOperationalState -ne 'Off'){"
            "$op=$tm.StopTetheringAsync();"
            "while($op.Status -eq 'Started'){Start-Sleep -Milliseconds 120};"
            "};"
        )
    script += (
        "$cfg=$tm.GetCurrentAccessPointConfiguration();"
        "$out=@{state=$tm.TetheringOperationalState.ToString();ssid=$cfg.Ssid;password=$cfg.Passphrase};"
        "$out | ConvertTo-Json -Compress"
    )

    try:
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        res = subprocess.run(
            ["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", script],
            capture_output=True, text=True, timeout=14, creationflags=flags
        )
        out = (res.stdout or "").strip()
        if out == "NO_PROFILE":
            return {"ok": False, "state": "Unavailable", "ssid": "", "password": "", "error": "Connect to Wi-Fi/Ethernet first"}
        if out.startswith("{"):
            data = json.loads(out)
            return {
                "ok": True,
                "state": str(data.get("state", "Off")),
                "ssid": str(data.get("ssid", "")),
                "password": str(data.get("password", "")),
                "error": "",
            }
        err = (res.stderr or out or "Hotspot query failed").strip()
        return {"ok": False, "state": "Error", "ssid": "", "password": "", "error": err[:120]}
    except Exception as exc:
        return {"ok": False, "state": "Error", "ssid": "", "password": "", "error": str(exc)[:120]}


def _sanitize_filename(name: str) -> str:
    base = os.path.basename((name or "").strip().replace("\\", "/"))
    base = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", base).strip(". ")
    return base[:160] or f"drop_{int(time.time())}.bin"


def _unique_received_path(filename: str) -> str:
    os.makedirs(DROP_RECEIVED_DIR, exist_ok=True)
    clean = _sanitize_filename(filename)
    stem, ext = os.path.splitext(clean)
    candidate = os.path.join(DROP_RECEIVED_DIR, clean)
    n = 1
    while os.path.exists(candidate) or os.path.exists(candidate + ".part"):
        candidate = os.path.join(DROP_RECEIVED_DIR, f"{stem} ({n}){ext}")
        n += 1
    return candidate


MOBILE_WEB_HTML = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1">
<title>Ticky Drop</title>
<style>
  :root{--bg:#06060A;--card:#0F172A;--border:rgba(255,255,255,.1);--acc:#38BDF8;--ok:#22C55E;--txt:#F8FAFC;--sub:#94A3B8}
  *{box-sizing:border-box;margin:0;padding:0;font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif}
  body{background:var(--bg);color:var(--txt);padding:18px 16px 40px;max-width:520px;margin:0 auto}
  .head{display:flex;align-items:center;justify-content:space-between;margin-bottom:18px}
  .logo{font-size:20px;font-weight:700;letter-spacing:-.4px}.logo span{color:var(--acc)}
  .badge{font-size:11px;padding:4px 10px;border-radius:999px;background:rgba(56,189,248,.12);color:var(--acc);border:1px solid rgba(56,189,248,.3)}
  .card{background:var(--card);border:1px solid var(--border);border-radius:16px;padding:16px;margin-bottom:14px}
  .title{font-size:12px;text-transform:uppercase;letter-spacing:1px;color:var(--sub);margin-bottom:12px;font-weight:700}
  .btn{display:inline-flex;align-items:center;justify-content:center;gap:8px;width:100%;padding:12px 14px;border-radius:12px;border:1px solid rgba(56,189,248,.4);background:rgba(56,189,248,.15);color:#fff;font-size:14px;font-weight:600;cursor:pointer;text-decoration:none}
  .btn-ok{border-color:rgba(34,197,94,.4);background:rgba(34,197,94,.16)}
  .row{display:flex;align-items:center;justify-content:space-between;gap:10px;padding:10px 12px;border-radius:12px;background:rgba(255,255,255,.04);border:1px solid rgba(255,255,255,.06);margin-bottom:8px}
  .meta{min-width:0;flex:1}.name{font-size:13.5px;font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
  .size{font-size:11.5px;color:var(--sub);margin-top:2px}
  .dl{padding:7px 12px;border-radius:9px;background:var(--acc);color:#06060A;font-size:12px;font-weight:700;text-decoration:none;white-space:nowrap;border:none;cursor:pointer}
  textarea{width:100%;min-height:68px;background:rgba(255,255,255,.04);border:1px solid var(--border);border-radius:12px;color:#fff;padding:10px;font-size:13.5px;resize:vertical;margin-bottom:10px}
  .bar-wrap{height:7px;background:rgba(255,255,255,.08);border-radius:99px;overflow:hidden;margin-top:10px;display:none}
  .bar{height:100%;width:0;background:var(--acc);transition:width .12s}
  .status{font-size:12px;color:var(--sub);margin-top:8px;min-height:18px}
  input[type=file]{display:none}
</style>
</head>
<body>
  <div class="head">
    <div class="logo">Ticky <span>Drop</span></div>
    <div class="badge">Lossless Wi-Fi</div>
  </div>

  <div class="card">
    <div class="title">Send Files to PC (Original Quality)</div>
    <label class="btn" for="picker">Choose Photos, Videos or Files</label>
    <input id="picker" type="file" multiple>
    <div class="bar-wrap" id="barWrap"><div class="bar" id="bar"></div></div>
    <div class="status" id="upStatus">Up to 2 GiB per file via streamed chunks.</div>
  </div>

  <div class="card">
    <div class="title">Send Text / Link to PC Clipboard</div>
    <textarea id="txtInput" placeholder="Paste link or message to beam straight to PC..."></textarea>
    <button class="btn btn-ok" id="sendTxt">Send to PC Clipboard</button>
    <div class="status" id="txtStatus"></div>
  </div>

  <div class="card">
    <div class="title">From PC <button id="refreshBtn" style="float:right;background:none;border:none;color:#38BDF8;font-size:12px;font-weight:700;cursor:pointer">Refresh</button></div>
    <div id="list"><div class="size">Loading shared items...</div></div>
  </div>

<script>
const BASE = location.pathname.replace(/\\/$/, '');
const listEl = document.getElementById('list');
const barWrap = document.getElementById('barWrap');
const bar = document.getElementById('bar');
const upStatus = document.getElementById('upStatus');

function fmt(b){
  const u=['B','KB','MB','GB']; let i=0;
  while(b>=1024 && i<u.length-1){b/=1024;i++}
  return (i===0?b:b.toFixed(1))+' '+u[i];
}

async function loadItems(){
  const r = await fetch(BASE+'/api/items');
  const d = await r.json();
  if(!d.items || !d.items.length){
    listEl.innerHTML = '<div class="size">No files shared from PC yet. Drag files onto Ticky on your desktop.</div>';
    return;
  }
  listEl.innerHTML = '';
  d.items.forEach(it => {
    const row = document.createElement('div');
    row.className = 'row';
    const meta = document.createElement('div');
    meta.className = 'meta';
    const nm = document.createElement('div');
    nm.className = 'name';
    nm.textContent = it.name;
    const sz = document.createElement('div');
    sz.className = 'size';
    sz.textContent = it.kind === 'text' ? (it.preview || 'Text snippet') : fmt(it.size);
    meta.appendChild(nm); meta.appendChild(sz);
    row.appendChild(meta);

    if(it.kind === 'text'){
      const btn = document.createElement('button');
      btn.className = 'dl';
      btn.textContent = 'Copy';
      btn.onclick = async () => {
        try { await navigator.clipboard.writeText(it.text); btn.textContent='Copied'; setTimeout(()=>btn.textContent='Copy',1400); }
        catch(_) { prompt('Copy text:', it.text); }
      };
      row.appendChild(btn);
    } else {
      const a = document.createElement('a');
      a.className = 'dl';
      a.href = BASE + '/download/' + encodeURIComponent(it.id);
      a.download = it.name;
      a.textContent = 'Save';
      row.appendChild(a);
    }
    listEl.appendChild(row);
  });
}

document.getElementById('refreshBtn').onclick = loadItems;
loadItems();
setInterval(loadItems, 4000);

document.getElementById('sendTxt').onclick = async () => {
  const val = document.getElementById('txtInput').value.trim();
  if(!val) return;
  const st = document.getElementById('txtStatus');
  st.textContent = 'Sending...';
  const r = await fetch(BASE+'/api/text',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({text:val})});
  st.textContent = r.ok ? 'Copied to PC clipboard.' : 'Failed to send.';
  if(r.ok) document.getElementById('txtInput').value='';
};

document.getElementById('picker').onchange = async (e) => {
  const files = Array.from(e.target.files || []);
  if(!files.length) return;
  barWrap.style.display = 'block';
  bar.style.width = '0%';
  const totalBytes = files.reduce((s, f) => s + (f.size || 0), 0);
  upStatus.textContent = 'Waiting for approval on PC (' + files.length + ' file' + (files.length>1?'s':'') + ' · ' + fmt(totalBytes) + ')...';

  const offerR = await fetch(BASE+'/api/upload/offer',{
    method:'POST',
    headers:{'Content-Type':'application/json'},
    body:JSON.stringify({files: files.map(f => ({name:f.name, size:f.size||0}))})
  });
  const offerD = await offerR.json();
  if(!offerR.ok){ upStatus.textContent = offerD.error || 'Transfer rejected'; e.target.value=''; return; }

  const offerId = offerD.offer_id;
  let decision = offerD.status || 'pending';
  const deadline = Date.now() + 180000;
  while(decision === 'pending' && Date.now() < deadline){
    await new Promise(r => setTimeout(r, 350));
    const pollR = await fetch(BASE+'/api/upload/offer?id='+encodeURIComponent(offerId));
    if(!pollR.ok){ decision = 'declined'; break; }
    const pollD = await pollR.json();
    decision = pollD.status || 'declined';
  }
  if(decision !== 'accepted'){
    barWrap.style.display = 'none';
    upStatus.textContent = decision === 'declined' ? 'Blocked: Declined on PC.' : 'Timed out waiting for PC approval.';
    e.target.value = '';
    return;
  }

  for(const file of files){
    bar.style.width = '0%';
    upStatus.textContent = 'Starting ' + file.name + ' (' + fmt(file.size) + ')...';
    const initR = await fetch(BASE+'/api/upload/init',{
      method:'POST',
      headers:{'Content-Type':'application/json'},
      body:JSON.stringify({name:file.name,size:file.size,offer_id:offerId})
    });
    const initD = await initR.json();
    if(!initR.ok){ upStatus.textContent = initD.error || 'Upload blocked'; e.target.value=''; return; }

    const chunkSize = initD.chunk_size || (4*1024*1024);
    const uid = initD.upload_id;
    let offset = 0;
    const t0 = performance.now();
    while(offset < file.size || (file.size === 0 && offset === 0)){
      const slice = file.slice(offset, Math.min(file.size, offset + chunkSize));
      const putR = await fetch(BASE+'/api/upload/chunk?id='+encodeURIComponent(uid)+'&offset='+offset,{
        method:'POST',
        headers:{'Content-Type':'application/octet-stream'},
        body:slice
      });
      if(!putR.ok){ upStatus.textContent = 'Transfer interrupted.'; e.target.value=''; return; }
      offset += slice.size;
      if(file.size === 0) break;
      const pct = Math.min(100, (offset / file.size) * 100);
      const sec = Math.max(0.1, (performance.now() - t0)/1000);
      const mbps = (offset / (1024*1024)) / sec;
      bar.style.width = pct.toFixed(1) + '%';
      upStatus.textContent = file.name + ' · ' + pct.toFixed(0) + '% (' + mbps.toFixed(1) + ' MB/s)';
    }
    const finR = await fetch(BASE+'/api/upload/finish?id='+encodeURIComponent(uid),{method:'POST'});
    if(finR.ok){
      bar.style.width = '100%';
      upStatus.textContent = 'Saved on PC: Downloads/Ticky Drop/' + file.name;
    } else {
      upStatus.textContent = 'Finalizing failed.';
    }
  }
  e.target.value = '';
};
</script>
</body>
</html>
"""


def _is_client_disconnect(exc: BaseException) -> bool:
    """True when a LAN peer closed or reset its TCP/HTTP keep-alive connection."""
    return isinstance(exc, (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, TimeoutError)) or (
        isinstance(exc, OSError) and getattr(exc, "winerror", None) in (10053, 10054)
    )


class _DropHTTPServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, server_address, handler_class, drop_service: "TickyDropService"):
        self.drop_service = drop_service
        super().__init__(server_address, handler_class)

    def handle_error(self, request, client_address):
        _, exc, _ = sys.exc_info()
        if exc is not None and _is_client_disconnect(exc):
            return
        super().handle_error(request, client_address)


class _DropHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, format, *args):
        # Silence console spam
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

    def _service(self) -> "TickyDropService":
        return self.server.drop_service  # type: ignore[attr-defined]

    def _strip_prefix(self) -> Optional[str]:
        svc = self._service()
        prefix = f"/d/{svc.token}"
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path == prefix or parsed.path == prefix + "/":
            return "/"
        if parsed.path.startswith(prefix + "/"):
            return parsed.path[len(prefix):]
        return None

    def _send_json(self, obj: dict, status: int = 200) -> None:
        raw = json.dumps(obj).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        rel = self._strip_prefix()
        if rel is None:
            self.send_error(HTTPStatus.FORBIDDEN, "Invalid Ticky Drop token")
            return

        svc = self._service()
        if rel == "/":
            raw = MOBILE_WEB_HTML.encode("utf-8")
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(raw)
            return

        if rel == "/api/items":
            self._send_json({"items": svc.public_manifest(), "mode": svc.mode})
            return

        if rel == "/api/upload/offer":
            parsed = urllib.parse.urlparse(self.path)
            query = urllib.parse.parse_qs(parsed.query)
            oid = (query.get("id") or [""])[0]
            st = svc.get_offer_status(oid)
            if st is None:
                self._send_json({"error": "Unknown offer"}, 404)
                return
            self._send_json({"offer_id": oid, "status": st})
            return

        if rel.startswith("/download/"):
            item_id = urllib.parse.unquote(rel[len("/download/"):])
            self._serve_download(svc, item_id)
            return

        self.send_error(HTTPStatus.NOT_FOUND)

    def _serve_download(self, svc: "TickyDropService", item_id: str) -> None:
        item = svc.get_item(item_id)
        if not item:
            self.send_error(HTTPStatus.NOT_FOUND, "File no longer in Ticky Drop")
            return

        if item.get("kind") == "text":
            raw = str(item.get("text") or "").encode("utf-8")
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)
            return

        path = item.get("path", "")
        if not path or not os.path.isfile(path):
            self.send_error(HTTPStatus.NOT_FOUND, "File missing on PC")
            return

        total = os.path.getsize(path)
        start, end = 0, max(0, total - 1)
        status = HTTPStatus.OK
        rng = self.headers.get("Range")
        if rng and rng.startswith("bytes=") and total > 0:
            try:
                part = rng[6:].split(",")[0].strip()
                s_str, e_str = part.split("-", 1)
                start = int(s_str) if s_str else max(0, total - int(e_str))
                end = int(e_str) if (s_str and e_str) else total - 1
                start = max(0, min(start, total - 1))
                end = max(start, min(end, total - 1))
                status = HTTPStatus.PARTIAL_CONTENT
            except Exception:
                start, end = 0, total - 1
                status = HTTPStatus.OK

        length = (end - start + 1) if total > 0 else 0
        ctype, _ = mimetypes.guess_type(path)
        fname = _sanitize_filename(item.get("name") or os.path.basename(path))
        quoted = urllib.parse.quote(fname)

        self.send_response(status)
        self.send_header("Content-Type", ctype or "application/octet-stream")
        self.send_header("Content-Disposition", f"attachment; filename*=UTF-8''{quoted}")
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(length))
        if status == HTTPStatus.PARTIAL_CONTENT:
            self.send_header("Content-Range", f"bytes {start}-{end}/{total}")
        self.end_headers()

        sent = 0
        try:
            with open(path, "rb") as fh:
                fh.seek(start)
                remaining = length
                while remaining > 0:
                    chunk = fh.read(min(STREAM_CHUNK_BYTES, remaining))
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    sent += len(chunk)
                    remaining -= len(chunk)
                    if total > 0:
                        svc.transfer_progress.emit("send", fname, min(total, start + sent), total)
            if total > 0 and start + sent >= total:
                svc.transfer_finished.emit("send", fname, path, total)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass

    def do_POST(self):
        rel = self._strip_prefix()
        if rel is None:
            self.send_error(HTTPStatus.FORBIDDEN)
            return

        svc = self._service()
        parsed = urllib.parse.urlparse(self.path)
        query = urllib.parse.parse_qs(parsed.query)

        if rel == "/api/text":
            try:
                clen = min(256 * 1024, max(0, int(self.headers.get("Content-Length", "0"))))
                body = self.rfile.read(clen) if clen else b"{}"
                payload = json.loads(body.decode("utf-8"))
                txt = str(payload.get("text") or "").strip()
                if not txt:
                    self._send_json({"error": "Empty text"}, 400)
                    return
                svc.on_phone_text(txt)
                self._send_json({"ok": True})
            except Exception as exc:
                self._send_json({"error": str(exc)}, 400)
            return

        if rel == "/api/upload/offer":
            try:
                clen = min(128 * 1024, max(0, int(self.headers.get("Content-Length", "0"))))
                payload = json.loads((self.rfile.read(clen) if clen else b"{}").decode("utf-8"))
                files_meta = payload.get("files") or []
                ok, info = svc.create_upload_offer(files_meta)
                if not ok:
                    self._send_json({"error": info.get("error", "Rejected")}, 413)
                    return
                self._send_json(info)
            except Exception as exc:
                self._send_json({"error": str(exc)}, 400)
            return

        if rel == "/api/upload/init":
            try:
                clen = min(64 * 1024, max(0, int(self.headers.get("Content-Length", "0"))))
                payload = json.loads((self.rfile.read(clen) if clen else b"{}").decode("utf-8"))
                name = str(payload.get("name") or "file.bin")
                total_bytes = int(payload.get("size") or 0)
                offer_id = str(payload.get("offer_id") or "")
                ok, info = svc.begin_upload(name, total_bytes, offer_id=offer_id)
                if not ok:
                    status_code = int(info.get("status_code") or 413)
                    self._send_json({"error": info.get("error", "Upload rejected")}, status_code)
                    return
                self._send_json(info)
            except Exception as exc:
                self._send_json({"error": str(exc)}, 400)
            return

        if rel == "/api/upload/chunk":
            uid = (query.get("id") or [""])[0]
            offset = int((query.get("offset") or ["0"])[0])
            clen = int(self.headers.get("Content-Length", "0"))
            if clen < 0 or clen > UPLOAD_SLICE_BYTES * 2:
                self._send_json({"error": "Invalid chunk size"}, 400)
                return
            data = self.rfile.read(clen) if clen > 0 else b""
            ok, err = svc.write_upload_chunk(uid, offset, data)
            if not ok:
                self._send_json({"error": err}, 400)
                return
            self._send_json({"ok": True, "written": len(data)})
            return

        if rel == "/api/upload/finish":
            uid = (query.get("id") or [""])[0]
            ok, res = svc.finish_upload(uid)
            if not ok:
                self._send_json({"error": res.get("error", "Failed")}, 400)
                return
            self._send_json(res)
            return

        self.send_error(HTTPStatus.NOT_FOUND)


class TickyDropService(QObject):
    """Owns the active Ticky Drop session, queue, LAN server, and upload assembly."""

    items_changed = Signal()
    server_state_changed = Signal(bool)
    incoming_offer = Signal(dict)                    # {offer_id, files, total_count, total_bytes}
    transfer_progress = Signal(str, str, int, int)    # direction('send'|'receive'), name, done, total
    transfer_finished = Signal(str, str, str, int)    # direction, name, path, total
    file_received = Signal(str, str, int)             # path, name, total
    text_received = Signal(str)
    hotspot_changed = Signal(dict)

    def __init__(self, max_upload_bytes: int = DEFAULT_MAX_UPLOAD_BYTES, parent=None):
        super().__init__(parent)
        self.token = secrets.token_urlsafe(9)
        self.max_upload_bytes = int(max_upload_bytes)
        self._lock = threading.Lock()
        self._items: List[Dict[str, Any]] = []
        self._uploads: Dict[str, Dict[str, Any]] = {}
        self._offers: Dict[str, Dict[str, Any]] = {}
        self.mode: str = "send"
        self._server: Optional[_DropHTTPServer] = None
        self._thread: Optional[threading.Thread] = None
        self.port: int = 0
        self.hotspot_active: bool = False
        self.hotspot_ssid: str = ""
        self.hotspot_password: str = ""
        self._hotspot_started_by_ticky: bool = False

    def is_running(self) -> bool:
        return self._server is not None and self.port > 0

    def share_url(self) -> str:
        ip = get_lan_ip(prefer_hotspot=self.hotspot_active)
        return f"http://{ip}:{self.port}/d/{self.token}" if self.port else ""

    def wifi_qr_payload(self) -> str:
        if self.hotspot_active and self.hotspot_ssid:
            return build_wifi_qr_payload(self.hotspot_ssid, self.hotspot_password)
        return ""

    def start_server(self) -> str:
        if self.is_running():
            return self.share_url()
        self.token = secrets.token_urlsafe(9)
        srv = _DropHTTPServer(("0.0.0.0", 0), _DropHandler, self)
        self._server = srv
        self.port = int(srv.server_address[1])
        self._thread = threading.Thread(target=srv.serve_forever, name="TickyDropHTTP", daemon=True)
        self._thread.start()
        self.server_state_changed.emit(True)
        return self.share_url()

    def stop_server(self) -> None:
        srv = self._server
        self._server = None
        self.port = 0
        if srv is not None:
            try:
                srv.shutdown()
                srv.server_close()
            except Exception:
                pass
        with self._lock:
            for up in list(self._uploads.values()):
                try:
                    up["fh"].close()
                except Exception:
                    pass
                part = up.get("part_path", "")
                if part and os.path.exists(part):
                    try:
                        os.remove(part)
                    except OSError:
                        pass
            self._uploads.clear()
            self._offers.clear()

        if self._hotspot_started_by_ticky:
            self._hotspot_started_by_ticky = False
            self.hotspot_active = False
            threading.Thread(target=_win_ps_hotspot, args=("stop",), daemon=True).start()
        self.server_state_changed.emit(False)

    def toggle_hotspot_async(self, enable: Optional[bool] = None) -> None:
        target = (not self.hotspot_active) if enable is None else bool(enable)

        def _worker():
            info = _win_ps_hotspot("start" if target else "stop")
            if info.get("ok"):
                is_on = info.get("state", "").lower() == "on"
                self.hotspot_active = is_on
                self.hotspot_ssid = info.get("ssid", "")
                self.hotspot_password = info.get("password", "")
                self._hotspot_started_by_ticky = bool(is_on and target)
            self.hotspot_changed.emit(info)

        threading.Thread(target=_worker, daemon=True).start()

    # ------------------------------------------------------------------
    # Queue Management (Any file, folder, clipboard, or Bucket item)
    # ------------------------------------------------------------------
    def list_items(self) -> List[Dict[str, Any]]:
        with self._lock:
            return list(self._items)

    def get_item(self, item_id: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            for it in self._items:
                if it.get("id") == item_id:
                    return dict(it)
            return None

    def public_manifest(self) -> List[Dict[str, Any]]:
        with self._lock:
            out = []
            for it in self._items:
                out.append({
                    "id": it["id"],
                    "kind": it["kind"],
                    "name": it["name"],
                    "size": it.get("size", 0),
                    "preview": (it.get("text", "")[:70] if it["kind"] == "text" else ""),
                    "text": it.get("text", "") if it["kind"] == "text" else "",
                })
            return out

    def add_paths(self, paths: List[str]) -> int:
        """Queue any files (or files inside dropped folders) with zero copying."""
        expanded: List[str] = []
        for p in paths or []:
            if not p:
                continue
            if os.path.isfile(p):
                expanded.append(p)
            elif os.path.isdir(p):
                count = 0
                for root, _dirs, files in os.walk(p):
                    for f in files:
                        expanded.append(os.path.join(root, f))
                        count += 1
                        if count >= 200:
                            break
                    if count >= 200:
                        break

        added = 0
        with self._lock:
            existing_paths = {it.get("path") for it in self._items if it.get("kind") == "file"}
            for p in expanded:
                ap = os.path.abspath(p)
                if ap in existing_paths:
                    continue
                try:
                    sz = os.path.getsize(ap)
                except OSError:
                    continue
                self._items.insert(0, {
                    "id": uuid.uuid4().hex[:10],
                    "kind": "file",
                    "name": os.path.basename(ap),
                    "path": ap,
                    "size": sz,
                    "ext": os.path.splitext(ap)[1].lower(),
                })
                existing_paths.add(ap)
                added += 1
        if added:
            self.items_changed.emit()
        return added

    def add_text(self, text: str, title: str = "Shared Text") -> bool:
        cleaned = (text or "").strip()
        if not cleaned:
            return False
        with self._lock:
            self._items.insert(0, {
                "id": uuid.uuid4().hex[:10],
                "kind": "text",
                "name": title[:40] or "Shared Text",
                "text": cleaned,
                "size": len(cleaned.encode("utf-8")),
            })
        self.items_changed.emit()
        return True

    def import_from_bucket(self) -> int:
        bucket_items = bucket_service.load_items()
        paths = []
        texts = []
        for entry in bucket_items:
            kind = entry.get("kind")
            if kind in ("file", "image") and os.path.isfile(entry.get("path", "")):
                paths.append(entry["path"])
            elif kind in ("link", "text") and (entry.get("text") or entry.get("url")):
                texts.append((entry.get("title") or kind.title(), entry.get("url") or entry.get("text") or ""))
        added = self.add_paths(paths)
        for t_title, t_val in texts:
            if self.add_text(t_val, title=t_title):
                added += 1
        return added

    def remove_item(self, item_id: str) -> None:
        with self._lock:
            self._items = [it for it in self._items if it.get("id") != item_id]
        self.items_changed.emit()

    def clear_items(self) -> None:
        with self._lock:
            self._items.clear()
        self.items_changed.emit()

    # ------------------------------------------------------------------
    # Upload Consent, Chunked Assembly & Phone Text Reception
    # ------------------------------------------------------------------
    def set_mode(self, mode: str) -> None:
        self.mode = "receive" if mode == "receive" else "send"

    def create_upload_offer(self, files_meta: list) -> tuple[bool, Dict[str, Any]]:
        normalized = []
        total_bytes = 0
        for f in files_meta or []:
            if not isinstance(f, dict):
                continue
            nm = _sanitize_filename(str(f.get("name") or "file.bin"))
            sz = max(0, int(f.get("size") or 0))
            if self.max_upload_bytes > 0 and sz > self.max_upload_bytes:
                return False, {"error": f"{nm} exceeds {format_bytes(self.max_upload_bytes)} limit"}
            normalized.append({"name": nm, "size": sz})
            total_bytes += sz

        if not normalized:
            return False, {"error": "No files selected"}

        os.makedirs(DROP_RECEIVED_DIR, exist_ok=True)
        try:
            usage = shutil.disk_usage(DROP_RECEIVED_DIR)
            if usage.free < total_bytes + MIN_FREE_DISK_HEADROOM:
                return False, {"error": "Not enough free disk space on PC"}
        except Exception:
            pass

        oid = uuid.uuid4().hex[:12]
        offer = {
            "offer_id": oid,
            "files": normalized,
            "total_count": len(normalized),
            "total_bytes": total_bytes,
            "status": "pending",
        }
        with self._lock:
            self._offers[oid] = offer
        self.incoming_offer.emit({
            "offer_id": oid,
            "files": list(normalized),
            "total_count": len(normalized),
            "total_bytes": total_bytes,
        })
        return True, {"offer_id": oid, "status": "pending", "total_count": len(normalized), "total_bytes": total_bytes}

    def get_offer_status(self, offer_id: str) -> Optional[str]:
        with self._lock:
            offer = self._offers.get(offer_id)
            return str(offer["status"]) if offer else None

    def resolve_offer(self, offer_id: str, accepted: bool) -> bool:
        with self._lock:
            offer = self._offers.get(offer_id)
            if not offer:
                return False
            offer["status"] = "accepted" if accepted else "declined"
            return True

    def on_phone_text(self, text: str) -> None:
        self.text_received.emit(text)

    def begin_upload(self, name: str, total_bytes: int, offer_id: str = "") -> tuple[bool, Dict[str, Any]]:
        with self._lock:
            offer = self._offers.get(offer_id) if offer_id else None
            if not offer or offer.get("status") != "accepted":
                return False, {"error": "Blocked: PC declined or did not accept transfer", "status_code": 403}

        if total_bytes < 0 or (self.max_upload_bytes > 0 and total_bytes > self.max_upload_bytes):
            return False, {"error": f"File exceeds {format_bytes(self.max_upload_bytes)} limit"}

        os.makedirs(DROP_RECEIVED_DIR, exist_ok=True)
        try:
            usage = shutil.disk_usage(DROP_RECEIVED_DIR)
            if usage.free < total_bytes + MIN_FREE_DISK_HEADROOM:
                return False, {"error": "Not enough free disk space on PC"}
        except Exception:
            pass

        final_path = _unique_received_path(name)
        part_path = final_path + ".part"
        try:
            fh = open(part_path, "wb")
        except OSError as exc:
            return False, {"error": str(exc)}

        uid = uuid.uuid4().hex[:12]
        with self._lock:
            self._uploads[uid] = {
                "id": uid,
                "name": os.path.basename(final_path),
                "final_path": final_path,
                "part_path": part_path,
                "fh": fh,
                "total": total_bytes,
                "written": 0,
            }
        self.transfer_progress.emit("receive", os.path.basename(final_path), 0, total_bytes)
        return True, {"upload_id": uid, "chunk_size": UPLOAD_SLICE_BYTES}

    def write_upload_chunk(self, uid: str, offset: int, data: bytes) -> tuple[bool, str]:
        with self._lock:
            up = self._uploads.get(uid)
            if not up:
                return False, "Unknown upload session"
            fh = up["fh"]
            try:
                fh.seek(offset)
                fh.write(data)
                up["written"] = max(up["written"], offset + len(data))
                name = up["name"]
                written = up["written"]
                total = up["total"]
            except OSError as exc:
                return False, str(exc)

        self.transfer_progress.emit("receive", name, written, total)
        return True, ""

    def finish_upload(self, uid: str) -> tuple[bool, Dict[str, Any]]:
        with self._lock:
            up = self._uploads.pop(uid, None)
        if not up:
            return False, {"error": "Upload session not found"}

        part_path = up["part_path"]
        final_path = up["final_path"]
        name = up["name"]
        total = up["written"]
        try:
            up["fh"].flush()
            up["fh"].close()
            if os.path.exists(final_path):
                final_path = _unique_received_path(name)
            os.replace(part_path, final_path)
        except OSError as exc:
            return False, {"error": str(exc)}

        self.transfer_finished.emit("receive", name, final_path, total)
        self.file_received.emit(final_path, name, total)
        return True, {"ok": True, "name": os.path.basename(final_path), "size": total}
