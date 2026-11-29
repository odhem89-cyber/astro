"""Astro — avvio come applicazione desktop (Windows, macOS, Linux).

Avvia il server solo sul tuo computer (127.0.0.1) e apre il browser. Nessun login e nessun dato esce dal PC:
i temi salvati stanno in una cartella dell'utente. Chiudi questa finestra per uscire.
"""
from __future__ import annotations

import os
import socket
import sys
import threading
import time
import urllib.request
import webbrowser


def _base() -> str:
    return getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))


def _user_data_dir() -> str:
    if sys.platform.startswith("win"):
        root = os.environ.get("APPDATA") or os.path.expanduser("~")
    elif sys.platform == "darwin":
        root = os.path.expanduser("~/Library/Application Support")
    else:
        root = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
    return os.path.join(root, "Astro")


def _free_port(preferred: int = 8000) -> int:
    for p in (preferred, *range(preferred + 1, preferred + 50)):
        with socket.socket() as s:
            if s.connect_ex(("127.0.0.1", p)) != 0:      # nessuno in ascolto: libera
                return p
    raise SystemExit("Nessuna porta libera tra 8000 e 8049")


def main() -> None:
    base = _base()
    data = _user_data_dir()
    os.makedirs(data, exist_ok=True)
    # Percorsi (impostabili dall'esterno con le stesse variabili d'ambiente del server)
    os.environ.setdefault("ASTRO_AUTH", "off")
    os.environ.setdefault("ASTRO_EPHE_PATH", os.path.join(base, "ephe"))
    os.environ.setdefault("ASTRO_PLACES", os.path.join(base, "data", "places.sqlite3"))
    os.environ.setdefault("ASTRO_DB", os.path.join(data, "astro.sqlite3"))
    os.environ.setdefault("ASTRO_SOURCE_URL", "https://github.com/odhem89-cyber/astro")

    import uvicorn
    from api.main import app

    port = int(os.environ.get("ASTRO_PORT", "0")) or _free_port()
    url = f"http://127.0.0.1:{port}/"

    def open_when_ready() -> None:
        for _ in range(100):
            try:
                urllib.request.urlopen(url + "api/health", timeout=1).read()
                break
            except Exception:
                time.sleep(0.3)
        if os.environ.get("ASTRO_NO_BROWSER") != "1":
            webbrowser.open(url)

    threading.Thread(target=open_when_ready, daemon=True).start()
    print(f"Astro è in esecuzione su {url}")
    print(f"I tuoi dati sono in: {data}")
    print("Chiudi questa finestra (o premi Ctrl+C) per uscire.")
    uvicorn.run(app, host="127.0.0.1", port=port, log_level="warning")


if __name__ == "__main__":
    main()
