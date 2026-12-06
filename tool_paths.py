from __future__ import annotations
from pathlib import Path
import shutil
import os

ROOT = Path(__file__).resolve().parent
LOCAL_BIN = ROOT / "tools" / "ffmpeg" / "bin"

def resolve_exe(name: str) -> str | None:
    exe_name = name + ".exe" if os.name == "nt" and not name.lower().endswith(".exe") else name
    local = LOCAL_BIN / exe_name
    if local.exists():
        return str(local)
    found = shutil.which(name)
    if found:
        return found
    if os.name == "nt":
        found = shutil.which(exe_name)
        if found:
            return found
    return None

def ffmpeg_location() -> str | None:
    ffmpeg = resolve_exe("ffmpeg")
    if not ffmpeg:
        return None
    return str(Path(ffmpeg).parent)
