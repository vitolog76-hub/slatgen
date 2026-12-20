"""Entry point per l'eseguibile PyInstaller: avvia la GUI Streamlit.

Quando congelato (``sys.frozen``), ``app.py`` e il package ``slatgen`` sono
estratti nella cartella ``sys._MEIPASS``; altrimenti si usa la radice del
progetto (utile per provare lo script senza compilare).
"""
from __future__ import annotations

import os
import sys


def _resource(rel: str) -> str:
    if getattr(sys, "frozen", False):
        base = sys._MEIPASS  # type: ignore[attr-defined]
    else:
        base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, rel)


def main() -> None:
    from streamlit.web import cli as stcli

    sys.argv = [
        "streamlit", "run", _resource("app.py"),
        "--global.developmentMode=false",
        "--server.fileWatcherType=none",
        "--browser.gatherUsageStats=false",
    ]
    sys.exit(stcli.main())


if __name__ == "__main__":
    main()
