"""Single Vercel function entrypoint for the deployed site.

Routes /api/* requests to the deterministic checker and serves the
prebuilt React files from frontend/dist for everything else, so the
same handler works whether Vercel sends only unmatched paths or all
requests to the function.
"""

import json
import mimetypes
import sys
from http.server import BaseHTTPRequestHandler
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
DIST = ROOT / "frontend" / "dist"

from checker import check_answer
from examples import EXAMPLES

MAX_BODY_BYTES = 1_500_000
MAX_TEXT_LENGTH = 100_000


def _path(handler):
    return handler.path.split("?", 1)[0].rstrip("/") or "/"


class handler(BaseHTTPRequestHandler):
    def _json(self, data, status=200):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def _static(self):
        rel = _path(self).lstrip("/")
        if rel.startswith("api/") or rel == "api":
            self._json({"error": "Unknown endpoint."}, 404)
            return
        target = (DIST / rel).resolve() if rel else DIST / "index.html"
        if not str(target).startswith(str(DIST.resolve())) or not target.is_file():
            target = DIST / "index.html"
            if not target.is_file():
                self._json({"error": "Frontend build missing."}, 503)
                return
        body = target.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", mimetypes.guess_type(str(target))[0] or "application/octet-stream")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-cache" if target.name == "index.html" else "public, max-age=31536000, immutable")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = _path(self)
        if path == "/api/examples":
            body = json.dumps({"examples": EXAMPLES}, ensure_ascii=False).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)
        elif path == "/api/health":
            self._json({"status": "ready", "engine": "deterministic-python"})
        elif path.startswith("/api/"):
            self._json({"error": "Unknown endpoint."}, 404)
        else:
            self._static()

    def do_POST(self):
        path = _path(self)
        if path != "/api/check":
            self._json({"error": "Unknown endpoint."}, 404)
            return
        if self.headers.get_content_type() != "application/json":
            self._json({"error": "Send JSON with Content-Type: application/json."}, 415)
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            self._json({"error": "Invalid Content-Length."}, 400)
            return
        if length <= 0:
            self._json({"error": "A JSON request body is required."}, 400)
            return
        if length > MAX_BODY_BYTES:
            self._json({"error": "Request too large."}, 413)
            return
        try:
            data = json.loads(self.rfile.read(length).decode("utf-8"))
        except (UnicodeError, ValueError):
            self._json({"error": "Invalid UTF-8 JSON."}, 400)
            return
        if not isinstance(data, dict) or not all(
            isinstance(data.get(key), str) for key in ("reference", "answer")
        ):
            self._json({"error": "reference and answer must both be strings."}, 400)
            return
        if any(len(data[key]) > MAX_TEXT_LENGTH for key in ("reference", "answer")):
            self._json({"error": f"Each input must be at most {MAX_TEXT_LENGTH:,} characters."}, 413)
            return

        self._json(check_answer(data["reference"], data["answer"]))
