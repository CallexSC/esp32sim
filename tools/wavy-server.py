"""Loopback workbench for Virtual Wavy."""
import argparse
import http.server
from pathlib import Path
import socket
import sys
import webbrowser

WEB = Path(__file__).resolve().parents[1] / "web"


class Handler(http.server.SimpleHTTPRequestHandler):
    extensions_map = dict(http.server.SimpleHTTPRequestHandler.extensions_map,
                          **{".mjs": "application/javascript", ".js": "application/javascript",
                             ".wasm": "application/wasm"})

    def log_message(self, *args):
        pass

    def send_head(self):
        path = Path(self.translate_path(self.path))
        if (self.headers.get("Host") != self.server.origin[7:] or not path.is_file()
                or any(p.is_symlink() or p.is_junction() for p in (path, *path.parents))
                or path.stat().st_nlink != 1 or not path.resolve().is_relative_to(WEB)
                or ":" in str(path.relative_to(WEB))):
            return self.send_error(404)
        return super().send_head()

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("X-Frame-Options", "DENY")
        super().end_headers()


class Server(http.server.ThreadingHTTPServer):
    allow_reuse_address = False

    def server_bind(self):
        if sys.platform == "win32":
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8790)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    if sys.version_info < (3, 12):
        parser.error("Use -Python with Python 3.12 or newer")
    for name in "run.html emu.js workbench.js touch-input.js wasm/worker.js wasm/experiments.mjs wasm/jit.mjs wasm/pacing.mjs wasm/esp32sim.wasm".split():
        asset = WEB / name
        if not asset.is_file() or not asset.stat().st_size:
            parser.error(f"Missing {asset}. Restore web files or build Wasm per .docs/DEVNOTES.md Round 3A")
    binary = asset.read_bytes()
    if not binary.startswith(b"\0asm\1\0\0\0") or b"waveshare-touch-lcd-3.49" not in binary:
        parser.error("Incompatible esp32sim.wasm. Rebuild per .docs/DEVNOTES.md Round 3A")
    try:
        server = Server(("127.0.0.1", args.port),
                        lambda *a: Handler(*a, directory=str(WEB)))
    except OSError as exc:
        parser.error(f"Cannot bind port {args.port}. Try -Port 8791. {exc}")
    with server:
        server.origin = f"http://127.0.0.1:{args.port}"
        url = server.origin + "/run.html?wasm"
        print(url, "Ready. Ctrl+C to stop.")
        try:
            if not args.no_browser:
                webbrowser.open(url)
            server.serve_forever()
        except KeyboardInterrupt:
            print("Stopped.")


if __name__ == "__main__":
    main()
