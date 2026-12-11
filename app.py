"""FlowShift — Where Solana Money Is Moving (web server).

Stdlib only (Python 3.10+). No pip installs needed:
    python3 app.py
then open http://localhost:8002

Optional .env (copy .env.example -> .env):
COINGECKO_API_KEY=your_key_here   # raises rate limits; app works without it
"""

import json
import os
import threading
import time
import urllib.parse
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

import radar

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATIC_DIR = os.path.join(BASE_DIR, "static")

_env_path = os.path.join(BASE_DIR, ".env")
if os.path.exists(_env_path):
    for line in open(_env_path):
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip("\"'"))

_CACHE = {"at": 0.0, "report": None}
_CACHE_TTL = 300  # CoinGecko free tier: be polite, 5-minute cache
_LOCK = threading.Lock()


def get_report(force=False):
    with _LOCK:
        if not force and _CACHE["report"] and time.time() - _CACHE["at"] < _CACHE_TTL:
            return _CACHE["report"]
    report = radar.build_radar()
    with _LOCK:
        _CACHE["at"], _CACHE["report"] = time.time(), report
    return report


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=STATIC_DIR, **kw)

    def log_message(self, *a):
        pass

    def _send(self, body, content_type, status=200, extra=None):
        if isinstance(body, str):
            body = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path == "/api/health":
            return self._send(json.dumps(
                {"ok": True, "key_configured": bool(os.environ.get("COINGECKO_API_KEY"))}),
                "application/json")
        if parsed.path == "/api/radar":
            force = urllib.parse.parse_qs(parsed.query).get("refresh", ["0"])[0] == "1"
            try:
                return self._send(json.dumps(get_report(force)), "application/json")
            except Exception as e:  # noqa: BLE001 - surface, never crash
                return self._send(json.dumps({"error": f"Radar failed: {e}"}),
                                  "application/json", 500)
        if parsed.path == "/api/brief.md":
            try:
                report = get_report()
            except Exception as e:  # noqa: BLE001
                return self._send(f"Brief failed: {e}", "text/plain", 500)
            return self._send(report["brief_markdown"], "text/markdown; charset=utf-8",
                              extra={"Content-Disposition":
                                     'attachment; filename="flowshift-brief.md"'})
        if parsed.path in ("/", "/index.html"):
            self.path = "/index.html"
        return super().do_GET()


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8002"))
    srv = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    print(f"FlowShift — Where Solana Money Is Moving running at http://localhost:{port}")
    print("CoinGecko API key:", "configured" if os.environ.get("COINGECKO_API_KEY")
          else "none (public Demo API mode — works fine)")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
