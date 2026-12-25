"""Start ObsidianLinks from VS Code or the terminal."""

import os
from pathlib import Path
import subprocess
import sys


if __name__ == "__main__":
    root = Path(__file__).resolve().parent
    venv = root / ".venv"
    python = venv / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if not python.is_file():
        python = sys.executable

    env = {**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"}
    raise SystemExit(subprocess.call([str(python), "-X", "utf8", "-m", "tui.app"], cwd=root, env=env))
