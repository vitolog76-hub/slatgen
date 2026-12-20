# -*- mode: python ; coding: utf-8 -*-
"""Spec PyInstaller per l'eseguibile di SlatGen (GUI Streamlit).

Crea un unico eseguibile con dentro Python, le dipendenze e l'app.
Uso, dalla radice del progetto:

    pyinstaller --clean --noconfirm packaging/SlatGen.spec

L'eseguibile esce in ``dist/`` con nome per sistema (``SlatGen-windows.exe``,
``SlatGen-macos``, ``SlatGen-linux``). Va compilato sullo stesso sistema
operativo in cui girerà (PyInstaller non fa cross-compilazione): ci pensa il
workflow GitHub Actions.
"""
import os
import sys

from PyInstaller.utils.hooks import collect_all, collect_submodules, copy_metadata

ROOT = os.path.abspath(os.path.join(SPECPATH, ".."))
# Serve a collect_submodules per trovare il package locale `slatgen`.
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

# App e dati dell'app dentro il bundle.
datas = [
    (os.path.join(ROOT, "app.py"), "."),
    (os.path.join(ROOT, "slatgen"), "slatgen"),
]
binaries = []
# I moduli di slatgen sono eseguiti dinamicamente da Streamlit: vanno inclusi
# come hidden import (così PyInstaller ne analizza anche le dipendenze).
hiddenimports = list(collect_submodules("slatgen"))

# Streamlit carica dinamicamente molti moduli e legge i file statici.
streamlit_datas, streamlit_binaries, streamlit_hidden = collect_all("streamlit")
datas += streamlit_datas
binaries += streamlit_binaries
hiddenimports += streamlit_hidden

# Streamlit e alcune dipendenze leggono i propri metadati a runtime.
for _pkg in ("streamlit", "altair", "pandas", "pyarrow", "numpy", "pillow",
             "matplotlib", "ezdxf", "shapely", "tornado"):
    try:
        datas += copy_metadata(_pkg)
    except Exception:
        pass

# Nome distinto per sistema: i tre eseguibili convivono nella stessa release.
EXE_NAME = {
    "win32": "SlatGen-windows",
    "darwin": "SlatGen-macos",
}.get(sys.platform, "SlatGen-linux")

a = Analysis(
    [os.path.join(ROOT, "packaging", "run_app.py")],
    pathex=[ROOT],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name=EXE_NAME,
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=sys.platform != "darwin",
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)

# Su macOS si impacchetta un bundle .app: si apre con doppio clic dal Finder
# (un eseguibile Unix nudo in quarantena non è apribile).
if sys.platform == "darwin":
    app = BUNDLE(
        exe,
        name="SlatGen.app",
        icon=None,
        bundle_identifier="com.vitolog76.slatgen",
        info_plist={
            "CFBundleName": "SlatGen",
            "CFBundleDisplayName": "SlatGen",
            "NSHighResolutionCapable": True,
        },
    )
