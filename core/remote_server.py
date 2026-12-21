from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import queue
import secrets
import threading
from typing import Any, Callable, Dict, List, Optional
from urllib.parse import parse_qs, urlparse


FORBIDDEN_HTML = """<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>访问受限</title>
<style>body{background:#0b1120;color:#e2e8f0;font-family:system-ui,sans-serif;display:flex;align-items:center;justify-content:center;min-height:100vh;margin:0;padding:20px;text-align:center}
.card{background:#161e2e;border:1px solid #334155;border-radius:14px;padding:28px;max-width:360px}h2{margin:0 0 10px;color:#f87171}p{margin:0;color:#94a3b8;font-size:14px;line-height:1.6}</style>
</head><body><div class="card"><h2>访问密钥无效或已过期</h2><p>请在电脑端重新扫描「手机公网遥控」二维码以建立连接。</p></div></body></html>
"""


class RemoteServer:
    """Loopback-only (127.0.0.1) HTTP + SSE server for public-tunnel mobile remote control."""

    def __init__(
        self,
        html_provider: Callable[[str], str],
        on_action: Callable[[str, Any], None],
        on_clients_changed: Optional[Callable[[int], None]] = None,
        preferred_port: int = 18680,
    ):
        self._html_provider = html_provider
        self._on_action = on_action
        self._on_clients_changed = on_clients_changed
        self._preferred_port = preferred_port

        self._lock = threading.Lock()
        self._token: str = secrets.token_urlsafe(16)
        self._state: Dict[str, Any] = {}
        self._clients: List[queue.Queue] = []

        self._httpd: Optional[ThreadingHTTPServer] = None
        self._thread: Optional[threading.Thread] = None
        self._port: int = 0
        self._running: bool = False

    @property
    def token(self) -> str:
        with self._lock:
            return self._token

    @property
    def port(self) -> int:
        return self._port

    @property
    def is_running(self) -> bool:
        return self._running

    @property
    def client_count(self) -> int:
        with self._lock:
            return len(self._clients)

    def _validate_token(self, candidate: str) -> bool:
        if not candidate:
            return False
        with self._lock:
            return secrets.compare_digest(candidate, self._token)

    def rotate_token(self) -> str:
        with self._lock:
            self._token = secrets.token_urlsafe(16)
            new_tok = self._token
            # Kick all existing SSE clients
            for q in list(self._clients):
                try:
                    q.put_nowait(None)
                except queue.Full:
                    pass
        return new_tok

    def broadcast_state(self, state_dict: Dict[str, Any]) -> None:
        payload = json.dumps(state_dict, ensure_ascii=False)
        with self._lock:
            self._state = dict(state_dict)
            for q in list(self._clients):
                try:
                    q.put_nowait(payload)
                except queue.Full:
                    # Drop oldest and enqueue newest
                    try:
                        q.get_nowait()
                    except queue.Empty:
                        pass
                    try:
                        q.put_nowait(payload)
                    except queue.Full:
                        pass

    def get_state_json(self) -> str:
        with self._lock:
            return json.dumps(self._state, ensure_ascii=False)

    def _add_client(self, q: queue.Queue) -> None:
        with self._lock:
            self._clients.append(q)
            cnt = len(self._clients)
        if self._on_clients_changed:
            self._on_clients_changed(cnt)

    def _remove_client(self, q: queue.Queue) -> None:
        with self._lock:
            if q in self._clients:
                self._clients.remove(q)
            cnt = len(self._clients)
        if self._on_clients_changed:
            self._on_clients_changed(cnt)

    def start(self) -> int:
        if self._running:
            return self._port

        server_ref = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, format, *args):
                # Silence noisy stdout logging in GUI app
                return

            def _extract_token(self, parsed_url) -> str:
                hdr = self.headers.get("X-Remote-Token", "").strip()
                if hdr:
                    return hdr
                qs = parse_qs(parsed_url.query)
                vals = qs.get("token", [])
                return vals[0].strip() if vals else ""

            def _send_bytes(self, code: int, body: bytes, content_type: str):
                self.close_connection = True
                self.send_response(code)
                self.send_header("Content-Type", content_type)
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-store")
                self.send_header("Connection", "close")
                self.end_headers()
                self.wfile.write(body)
                self.wfile.flush()

            def _write_sse_chunk(self, text: str):
                data = text.encode("utf-8")
                self.wfile.write(f"{len(data):x}\r\n".encode("ascii") + data + b"\r\n")
                self.wfile.flush()

            def do_GET(self):
                parsed = urlparse(self.path)
                tok = self._extract_token(parsed)
                if not server_ref._validate_token(tok):
                    self._send_bytes(403, FORBIDDEN_HTML.encode("utf-8"), "text/html; charset=utf-8")
                    return

                if parsed.path in ("/", "/index.html"):
                    html = server_ref._html_provider(tok)
                    self._send_bytes(200, html.encode("utf-8"), "text/html; charset=utf-8")
                elif parsed.path == "/api/state":
                    body = server_ref.get_state_json().encode("utf-8")
                    self._send_bytes(200, body, "application/json; charset=utf-8")
                elif parsed.path == "/api/events":
                    self.close_connection = True
                    self.send_response(200)
                    self.send_header("Content-Type", "text/event-stream; charset=utf-8")
                    self.send_header("Cache-Control", "no-cache, no-transform")
                    self.send_header("Transfer-Encoding", "chunked")
                    self.send_header("Connection", "close")
                    self.send_header("X-Accel-Buffering", "no")
                    self.end_headers()

                    q: queue.Queue = queue.Queue(maxsize=32)
                    server_ref._add_client(q)
                    try:
                        # Send immediate snapshot
                        init_data = server_ref.get_state_json()
                        self._write_sse_chunk(f"data: {init_data}\n\n")

                        while server_ref.is_running:
                            try:
                                msg = q.get(timeout=12.0)
                            except queue.Empty:
                                # Keepalive comment for Cloudflare Tunnel
                                self._write_sse_chunk(": keepalive\n\n")
                                continue
                            if msg is None:
                                # Token rotated or server stopping
                                self._write_sse_chunk("event: revoked\ndata: {}\n\n")
                                break
                            self._write_sse_chunk(f"data: {msg}\n\n")
                        self.wfile.write(b"0\r\n\r\n")
                        self.wfile.flush()
                    except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
                        pass
                    finally:
                        server_ref._remove_client(q)
                else:
                    self._send_bytes(404, b'{"error":"not_found"}', "application/json")

            def do_POST(self):
                parsed = urlparse(self.path)
                tok = self._extract_token(parsed)
                if not server_ref._validate_token(tok):
                    self._send_bytes(403, b'{"ok":false,"error":"forbidden"}', "application/json")
                    return

                if parsed.path != "/api/action":
                    self._send_bytes(404, b'{"ok":false,"error":"not_found"}', "application/json")
                    return

                try:
                    length = int(self.headers.get("Content-Length", "0"))
                    raw = self.rfile.read(min(length, 65536)) if length > 0 else b"{}"
                    data = json.loads(raw.decode("utf-8"))
                    action = str(data.get("action", "")).strip()
                    value = data.get("value")
                    if not action:
                        self._send_bytes(400, b'{"ok":false,"error":"missing_action"}', "application/json")
                        return
                    server_ref._on_action(action, value)
                    self._send_bytes(200, b'{"ok":true}', "application/json")
                except Exception as exc:
                    err = json.dumps({"ok": False, "error": str(exc)}).encode("utf-8")
                    self._send_bytes(400, err, "application/json")

        # Bind strictly to 127.0.0.1 (no Windows Firewall inbound prompt!)
        httpd = None
        if self._preferred_port == 0:
            httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        else:
            for p in range(self._preferred_port, self._preferred_port + 40):
                try:
                    httpd = ThreadingHTTPServer(("127.0.0.1", p), Handler)
                    break
                except OSError:
                    continue
            if httpd is None:
                httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)

        httpd.daemon_threads = True
        self._httpd = httpd
        self._port = httpd.server_address[1]
        self._running = True
        self._thread = threading.Thread(target=httpd.serve_forever, kwargs={"poll_interval": 0.3}, daemon=True)
        self._thread.start()
        return self._port

    def stop(self) -> None:
        self._running = False
        with self._lock:
            for q in list(self._clients):
                try:
                    q.put_nowait(None)
                except queue.Full:
                    pass
        if self._httpd is not None:
            try:
                self._httpd.shutdown()
                self._httpd.server_close()
            except Exception:
                pass
            self._httpd = None
        self._port = 0
