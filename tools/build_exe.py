#!/usr/bin/env python3
"""Costruisce l'applicazione desktop con PyInstaller (cartella `dist/Astro/`).

Uso:   pip install -r requirements-desktop.txt && python tools/build_exe.py
Va eseguito sul sistema per cui si vuole l'eseguibile (un .exe si costruisce su Windows):
lo fa in automatico il workflow GitHub «Release» (.github/workflows/release.yml).
"""
import os
import sys

import PyInstaller.__main__ as pyi

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sep = os.pathsep
os.chdir(ROOT)
pyi.run([
    "launcher.py", "--name", "Astro", "--noconfirm", "--clean", "--onedir", "--console",
    "--add-data", f"web{sep}web",
    "--add-data", f"ephe{sep}ephe",
    "--add-data", f"data{os.sep}places.sqlite3{sep}data",
    "--hidden-import", "swisseph",
    "--collect-submodules", "uvicorn", "--collect-submodules", "api", "--collect-submodules", "astrocore",
    "--collect-data", "tzdata",
    "--exclude-module", "pytest", "--exclude-module", "tkinter",
])
print("Pronto: dist/" + "Astro" + os.sep + ("Astro.exe" if sys.platform.startswith("win") else "Astro"))
