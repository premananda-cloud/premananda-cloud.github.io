"""Serves site/ on its own port, so paths behave as they do live."""

import functools
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

PORT = 5001


class _Handler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")  # always show the newest build
        super().end_headers()


def start(folder, port=PORT):
    """Start serving in the background. Returns the server."""
    handler = functools.partial(_Handler, directory=str(folder))
    server = ThreadingHTTPServer(("127.0.0.1", port), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server
