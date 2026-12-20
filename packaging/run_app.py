"""Entry point per l'eseguibile PyInstaller: avvia la GUI Streamlit.

Quando congelato (``sys.frozen``), ``app.py`` e il package ``slatgen`` sono
estratti nella cartella ``sys._MEIPASS``; altrimenti si usa la radice del
progetto (utile per provare lo script senza compilare).
"""
from __future__ import annotations

import os
import socket
import sys


def _resource(rel: str) -> str:
    if getattr(sys, "frozen", False):
        base = sys._MEIPASS  # type: ignore[attr-defined]
    else:
        base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, rel)


def _free_port(start: int = 8501, tries: int = 50) -> int:
    """Prima porta libera in [start, start+tries): evita conflitti se 8501 è occupata."""
    for port in range(start, start + tries):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind(("127.0.0.1", port))
                return port
            except OSError:
                continue
    return start


def main() -> None:
    from streamlit.web import cli as stcli

    sys.argv = [
        "streamlit", "run", _resource("app.py"),
        f"--server.port={_free_port()}",
        "--global.developmentMode=false",
        "--server.fileWatcherType=none",
        "--browser.gatherUsageStats=false",
    ]
    sys.exit(stcli.main())


if __name__ == "__main__":
    main()
