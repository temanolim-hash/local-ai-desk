#!/usr/bin/env python3
"""Build the portable Windows GUI executable with PyInstaller."""

from __future__ import annotations

import os
from pathlib import Path
import sys


ROOT_DIR = Path(__file__).resolve().parent


def main() -> int:
    if sys.platform != "win32":
        print(
            "Для выпуска Windows .exe запускайте сборку на Windows "
            "(например, через GitHub Actions).",
            file=sys.stderr,
        )
        return 2
    try:
        from PyInstaller.__main__ import run as pyinstaller_run
    except ImportError:
        print(
            "PyInstaller не установлен. Выполните "
            "`python -m pip install pyinstaller`.",
            file=sys.stderr,
        )
        return 2

    separator = os.pathsep
    data_items = [
        (ROOT_DIR / "assistant.py", "."),
        (ROOT_DIR / "run.py", "."),
        (ROOT_DIR / "requirements.txt", "."),
        (ROOT_DIR / "assets" / "app.ico", "assets"),
        (ROOT_DIR / "backend", "backend"),
        (ROOT_DIR / "web", "web"),
        (ROOT_DIR / "scripts" / "install-llama-server.ps1", "scripts"),
        (ROOT_DIR / "scripts" / "install-llama-server.sh", "scripts"),
    ]
    arguments = [
        "--noconfirm",
        "--clean",
        "--onefile",
        "--windowed",
        "--icon",
        str(ROOT_DIR / "assets" / "app.ico"),
        "--name",
        "LocalAIDesk",
        "--distpath",
        str(ROOT_DIR / "dist"),
        "--workpath",
        str(ROOT_DIR / "build" / "pyinstaller"),
        "--specpath",
        str(ROOT_DIR / "build" / "pyinstaller"),
        "--paths",
        str(ROOT_DIR),
        "--hidden-import",
        "run",
        "--hidden-import",
        "assistant",
        "--hidden-import",
        "rag",
        "--hidden-import",
        "backend",
        "--hidden-import",
        "backend.agents",
        "--hidden-import",
        "app_logging",
        "--collect-all",
        "docx",
    ]
    for source, destination in data_items:
        arguments.extend(
            ["--add-data", f"{source}{separator}{destination}"]
        )
    arguments.append(str(ROOT_DIR / "launcher_gui.py"))
    pyinstaller_run(arguments)
    executable = ROOT_DIR / "dist" / "LocalAIDesk.exe"
    if not executable.is_file():
        print(f"PyInstaller завершился без файла {executable}.", file=sys.stderr)
        return 1
    print(f"Windows-приложение собрано: {executable}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
