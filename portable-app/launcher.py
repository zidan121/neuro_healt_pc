"""NEURO PC CHECK Portable launcher.

Starts a loopback-only local web server and opens the bundled UI in the default browser.
No installation, account, cloud upload, or external server is required.
"""
from __future__ import annotations

import os
import sys
import threading
import time
import webbrowser
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from functools import partial


def bundled_root() -> Path:
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS)
    return Path(__file__).resolve().parent.parent


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, fmt: str, *args: object) -> None:
        print("[NEURO PC CHECK] " + (fmt % args))


def main() -> None:
    root = bundled_root()
    if not (root / "index.html").is_file():
        print("File aplikasi tidak ditemukan. Ekstrak ulang paket portable.")
        input("Tekan Enter untuk keluar...")
        return

    handler = partial(QuietHandler, directory=str(root))
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    server.daemon_threads = True
    port = server.server_address[1]
    url = f"http://127.0.0.1:{port}/index.html"

    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    print("=" * 58)
    print("  NEURO PC CHECK PORTABLE")
    print("=" * 58)
    print("Aplikasi berjalan hanya di komputer ini.")
    print(f"Alamat lokal : {url}")
    print("Browser akan dibuka otomatis.")
    print("Jangan tutup jendela ini selama aplikasi digunakan.")
    print("Tekan Ctrl+C pada jendela ini untuk menutup aplikasi.")
    print("=" * 58)

    try:
        time.sleep(0.8)
        webbrowser.open(url, new=2)
        while thread.is_alive():
            time.sleep(1)
    except KeyboardInterrupt:
        print("\nMenutup NEURO PC CHECK...")
    finally:
        server.shutdown()
        server.server_close()


if __name__ == "__main__":
    main()
