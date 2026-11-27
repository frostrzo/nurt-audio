"""Where the app lives: the project folder when run from source, the .exe's folder when packaged."""
from __future__ import annotations

import sys
from pathlib import Path

FROZEN = bool(getattr(sys, "frozen", False))      # True inside the PyInstaller-built NurtAudio.exe
APP_DIR = Path(sys.executable).resolve().parent if FROZEN else Path(__file__).resolve().parent.parent
