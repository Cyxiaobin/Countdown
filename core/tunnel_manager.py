import os
import re
import shutil
import subprocess
import sys
import threading
import urllib.request
from typing import Callable, Optional

CLOUDFLARED_URL_RE = re.compile(r"https://[a-zA-Z0-9-]+\.trycloudflare\.com")
CLOUDFLARED_DOWNLOAD_URL = (
    "https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-windows-amd64.exe"
)


def find_cloudflared(base_dir: str) -> Optional[str]:
    """Locate cloudflared binary in app directory, PATH, or standard Windows install paths."""
    local_bin = os.path.join(base_dir, "cloudflared.exe")
    if os.path.isfile(local_bin):
        return local_bin
    in_path = shutil.which("cloudflared")
    if in_path:
        return in_path
    candidates = [
        os.path.join(os.environ.get("ProgramFiles", r"C:\Program Files"), "cloudflared", "cloudflared.exe"),
        os.path.join(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"), "cloudflared", "cloudflared.exe"),
        os.path.join(
            os.environ.get("LOCALAPPDATA", ""),
            "Microsoft", "WinGet", "Links", "cloudflared.exe",
        ),
    ]
    for c in candidates:
        if c and os.path.isfile(c):
            return c
    return None


def download_cloudflared_async(
    base_dir: str,
    on_progress: Callable[[int], None],
    on_done: Callable[[str], None],
    on_error: Callable[[str], None],
) -> threading.Thread:
    target = os.path.join(base_dir, "cloudflared.exe")
    tmp = target + ".downloading"

    def _worker():
        try:
            req = urllib.request.Request(
                CLOUDFLARED_DOWNLOAD_URL,
                headers={"User-Agent": "Countdown-App"},
            )
            with urllib.request.urlopen(req, timeout=60) as resp:
                total = int(resp.headers.get("Content-Length", "0") or 0)
                downloaded = 0
                with open(tmp, "wb") as f:
                    while True:
                        chunk = resp.read(65536)
                        if not chunk:
                            break
                        f.write(chunk)
                        downloaded += len(chunk)
                        if total > 0:
                            on_progress(min(99, int(downloaded * 100 / total)))
            os.replace(tmp, target)
            on_progress(100)
            on_done(target)
        except Exception as exc:
            try:
                if os.path.exists(tmp):
                    os.remove(tmp)
            except OSError:
                pass
            on_error(str(exc))

    t = threading.Thread(target=_worker, daemon=True)
    t.start()
    return t


class CloudflareTunnel:
    """Manages a Cloudflare Quick Tunnel subprocess exposing 127.0.0.1:<port> over public HTTPS."""

    def __init__(
        self,
        on_ready: Callable[[str], None],
        on_error: Callable[[str], None],
        on_stopped: Optional[Callable[[], None]] = None,
    ):
        self._on_ready = on_ready
        self._on_error = on_error
        self._on_stopped = on_stopped
        self._proc: Optional[subprocess.Popen] = None
        self._public_url: str = ""
        self._stop_flag = threading.Event()

    @property
    def public_url(self) -> str:
        return self._public_url

    @property
    def is_running(self) -> bool:
        return self._proc is not None and self._proc.poll() is None

    def start(self, cloudflared_exe: str, local_port: int) -> None:
        self.stop()
        self._stop_flag.clear()
        self._public_url = ""

        cmd = [
            cloudflared_exe,
            "tunnel",
            "--no-autoupdate",
            "--url",
            f"http://127.0.0.1:{local_port}",
        ]
        creationflags = 0
        if sys.platform == "win32":
            creationflags = subprocess.CREATE_NO_WINDOW

        try:
            self._proc = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
                creationflags=creationflags,
            )
        except Exception as exc:
            self._on_error(f"无法启动 cloudflared：{exc}")
            return

        threading.Thread(target=self._read_output, daemon=True).start()

    def _read_output(self) -> None:
        proc = self._proc
        if proc is None or proc.stdout is None:
            return
        found = False
        last_lines = []
        try:
            for line in proc.stdout:
                if self._stop_flag.is_set():
                    break
                text = line.strip()
                if text:
                    last_lines.append(text)
                    if len(last_lines) > 8:
                        last_lines.pop(0)
                if not found:
                    m = CLOUDFLARED_URL_RE.search(line)
                    if m:
                        found = True
                        self._public_url = m.group(0)
                        self._on_ready(self._public_url)
        except Exception:
            pass
        finally:
            rc = proc.poll()
            if not self._stop_flag.is_set():
                if not found:
                    tail = " | ".join(last_lines[-2:]) if last_lines else f"exit={rc}"
                    self._on_error(f"未能建立 Cloudflare 公网通道（{tail}）")
                elif self._on_stopped:
                    self._on_stopped()

    def stop(self) -> None:
        self._stop_flag.set()
        self._public_url = ""
        if self._proc is not None:
            try:
                self._proc.terminate()
                self._proc.wait(timeout=3)
            except Exception:
                try:
                    self._proc.kill()
                except Exception:
                    pass
            self._proc = None
