"""Serve the prebuilt React dashboard and the original checker on localhost."""

import argparse
import json
import threading
import webbrowser
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict
from urllib.parse import urlsplit

from checker import check_answer
from examples import EXAMPLES

ROOT = Path(__file__).resolve().parent
DIST = ROOT / "frontend" / "dist"
HOST = "127.0.0.1"
MAX_BODY_BYTES = 1_500_000
MAX_TEXT_LENGTH = 100_000


class CheckerHandler(SimpleHTTPRequestHandler):
    """Handle JSON requests and serve only the compiled frontend files."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, directory=str(DIST), **kwargs)

    def send_json(self, data: Dict[str, Any], status: int = 200) -> None:
        """Write a UTF-8 JSON response with a consistent content type."""
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        """Return demos, server health, or a static React asset."""
        path = urlsplit(self.path).path
        if path == "/api/health":
            self.send_json({"status": "ready", "engine": "deterministic-python"})
        elif path == "/api/examples":
            self.send_json({"examples": EXAMPLES})
        elif path.startswith("/api/"):
            self.send_json({"error": "Unknown endpoint."}, 404)
        else:
            super().do_GET()

    def do_POST(self) -> None:
        """Validate the request and evaluate it using the original checker."""
        if urlsplit(self.path).path != "/api/check":
            self.send_json({"error": "Unknown endpoint."}, 404)
            return
        if self.headers.get_content_type() != "application/json":
            self.send_json({"error": "Send JSON with Content-Type: application/json."}, 415)
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            self.send_json({"error": "Invalid Content-Length."}, 400)
            return
        if length <= 0:
            self.send_json({"error": "A JSON request body is required."}, 400)
            return
        if length > MAX_BODY_BYTES:
            self.send_json({"error": "Request too large."}, 413)
            return
        try:
            data = json.loads(self.rfile.read(length).decode("utf-8"))
        except (UnicodeError, ValueError):
            self.send_json({"error": "Invalid UTF-8 JSON."}, 400)
            return
        if not isinstance(data, dict) or not all(
            isinstance(data.get(key), str) for key in ("reference", "answer")
        ):
            self.send_json({"error": "reference and answer must both be strings."}, 400)
            return
        if any(len(data[key]) > MAX_TEXT_LENGTH for key in ("reference", "answer")):
            self.send_json({"error": f"Each input must be at most {MAX_TEXT_LENGTH:,} characters."}, 413)
            return

        self.send_json(check_answer(data["reference"], data["answer"]))


def create_server(port: int = 8000) -> ThreadingHTTPServer:
    """Create a local HTTP server. Port zero lets the OS pick a free port."""
    return ThreadingHTTPServer((HOST, port), CheckerHandler)


def main() -> None:
    """Start the dashboard in one command, opening a browser by default."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8000, help="Local TCP port")
    parser.add_argument("--no-browser", action="store_true", help="Do not open the browser")
    args = parser.parse_args()
    if not (DIST / "index.html").is_file():
        parser.error("Prebuilt frontend missing. Run npm ci and npm run build inside frontend.")
    if not 0 <= args.port <= 65535:
        parser.error("Port must be between 0 and 65535.")
    try:
        server = create_server(args.port)
    except OSError:
        # A second instance or another local service may already use the port.
        if args.port != 8000:
            parser.error(f"Port {args.port} is unavailable.")
        server = create_server(0)

    url = f"http://{HOST}:{server.server_address[1]}"
    print(f"Grounded or Not is ready at {url}", flush=True)
    print("Press Ctrl+C to stop the server.", flush=True)
    if not args.no_browser:
        timer = threading.Timer(0.5, webbrowser.open, args=(url,))
        timer.daemon = True
        timer.start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nServer stopped.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
