# PyInstaller build script for the VMS server
# Usage: python build_server.py

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def main() -> None:
  cmd = [
    sys.executable,
    "-m",
    "PyInstaller",
    "--onefile",
    "--name",
    "vms-server",
    "--add-data",
    f"{ROOT / 'config'}{';' if sys.platform == 'win32' else ':'}{ROOT / 'config'}",
    "--hidden-import",
    "uvicorn.logging",
    "--hidden-import",
    "uvicorn.loops",
    "--hidden-import",
    "uvicorn.loops.auto",
    "--hidden-import",
    "uvicorn.protocols",
    "--hidden-import",
    "uvicorn.protocols.http",
    "--hidden-import",
    "uvicorn.protocols.http.auto",
    "--hidden-import",
    "uvicorn.protocols.websockets",
    "--hidden-import",
    "uvicorn.protocols.websockets.auto",
    "--hidden-import",
    "uvicorn.lifespan",
    "--hidden-import",
    "uvicorn.lifespan.on",
    str(ROOT / "run_server.py"),
  ]
  subprocess.check_call(cmd, cwd=ROOT)
  print(f"\nBuild complete: {ROOT / 'dist' / 'vms-server.exe'}")


if __name__ == "__main__":
  main()
