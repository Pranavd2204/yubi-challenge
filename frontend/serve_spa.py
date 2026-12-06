"""SPA-aware static HTTP server for frontend/dist on port 5173."""
import http.server
import os
import socketserver
from pathlib import Path

DIST_DIR = Path(__file__).resolve().parent / "dist"


class SPAHandler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(DIST_DIR), **kwargs)

    def do_GET(self):
        path = self.path.split("?", 1)[0].lstrip("/")
        target = DIST_DIR / path
        if path and target.exists() and target.is_file():
            return super().do_GET()
        self.path = "/index.html"
        return super().do_GET()


if __name__ == "__main__":
    os.chdir(DIST_DIR)
    socketserver.TCPServer.allow_reuse_address = True
    with socketserver.TCPServer(("127.0.0.1", 5173), SPAHandler) as httpd:
        print("Serving SPA on http://127.0.0.1:5173")
        httpd.serve_forever()
