from __future__ import annotations

import subprocess
import sys
import os
import shutil
from pathlib import Path


def main() -> int:
    root = Path(__file__).resolve().parents[1]
    command = [
        sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--windowed",
        "--name", "Brand Price Monitor", "--collect-submodules", "keyring.backends",
        "--icon", str(root / "assets" / "pazariq_icon.png"),
        "--exclude-module", "matplotlib.tests", "--exclude-module", "keyring.testing",
        "--add-data", f"{root / 'app' / 'reporting' / 'templates'}{os.pathsep}app/reporting/templates",
        "--add-data", f"{root / 'app' / 'demo'}{os.pathsep}app/demo",
        "--add-data", f"{root / 'assets'}{os.pathsep}assets", str(root / "run.py"),
    ]
    environment = dict(os.environ)
    environment.setdefault("PYINSTALLER_CONFIG_DIR", str(root / "build" / ".pyinstaller-cache"))
    environment.setdefault("MPLCONFIGDIR", str(root / "build" / ".matplotlib"))
    result = subprocess.call(command, cwd=root, env=environment)
    if result == 0 and sys.platform == "darwin":
        # PyInstaller leaves the intermediate onedir bundle beside the .app;
        # it is redundant once the macOS application bundle is assembled.
        shutil.rmtree(root / "dist" / "Brand Price Monitor", ignore_errors=True)
    return result


if __name__ == "__main__":
    raise SystemExit(main())
