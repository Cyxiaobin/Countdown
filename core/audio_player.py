import os
import sys

try:
    import winsound
except ImportError:
    winsound = None


class AudioPlayer:
    """Async WAV player with automatic fallback to local Wav/ directory when absolute paths are missing."""

    def __init__(self, base_dir: str):
        self.base_dir = base_dir
        self.wav_dir = os.path.join(base_dir, "Wav")

    def resolve_path(self, configured_path: str) -> str:
        if not configured_path:
            return ""
        p = configured_path.strip()
        if not p:
            return ""
        if os.path.isfile(p):
            return p
        # Try relative to base_dir
        rel = os.path.join(self.base_dir, p)
        if os.path.isfile(rel):
            return rel
        # Fallback: look up filename (case-insensitive) inside Wav/ (and _MEIPASS/Wav when frozen)
        basename = os.path.basename(p).lower()
        if basename:
            search_dirs = [self.wav_dir]
            meipass = getattr(sys, "_MEIPASS", None)
            if meipass:
                search_dirs.append(os.path.join(meipass, "Wav"))
            for wdir in search_dirs:
                if os.path.isdir(wdir):
                    for fn in os.listdir(wdir):
                        if fn.lower() == basename:
                            cand = os.path.join(wdir, fn)
                            if os.path.isfile(cand):
                                return cand
        return ""

    def play(self, configured_path: str) -> bool:
        path = self.resolve_path(configured_path)
        if not path or winsound is None:
            return False
        try:
            flags = winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT
            winsound.PlaySound(path, flags)
            return True
        except Exception:
            return False

    def stop(self) -> None:
        if winsound is not None:
            try:
                winsound.PlaySound(None, 0)
            except Exception:
                pass
