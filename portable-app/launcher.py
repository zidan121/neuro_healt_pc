"""NEURO PC CHECK native desktop window (portable Windows build).

The UI is bundled locally and rendered inside an application window using WebView2.
No external browser tab is opened and no remote website is required.
"""
from __future__ import annotations

import sys
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from functools import partial

import webview


def bundled_root() -> Path:
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS)
    return Path(__file__).resolve().parent.parent


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, fmt: str, *args: object) -> None:
        print("[NEURO PC CHECK] " + (fmt % args))


def main() -> None:
    root = bundled_root()
    if not (root / "features.html").is_file():
        raise FileNotFoundError("File aplikasi index.html tidak ditemukan di paket portable.")

    handler = partial(QuietHandler, directory=str(root))
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    server.daemon_threads = True
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    url = f"http://127.0.0.1:{server.server_address[1]}/features.html"

    print("NEURO PC CHECK berjalan di jendela desktop lokal.")
    print("Tutup jendela aplikasi untuk keluar.")

    try:
        webview.create_window(
            "NEURO PC CHECK",
            url,
            width=1440,
            height=920,
            min_size=(1024, 680),
            resizable=True,
            text_select=True,
            background_color="#07111f",
        )
        # Edge WebView2 is embedded in the app window; no browser tab is opened.
        webview.start(gui="edgechromium", debug=False)
    finally:
        server.shutdown()
        server.server_close()


if __name__ == "__main__":
    main()
