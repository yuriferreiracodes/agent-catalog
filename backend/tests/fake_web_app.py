"""A tiny signed-in web app for recorder tests: pages that call a JSON API, like a SPA."""

from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

SESSION = "sid=s3cret-session-value"
PAGE = """<!doctype html><html><body>
<a href="/contacts">Contacts</a> <a href="/lists">Lists</a> <a href="/logout">Log out</a>
<a href="/contacts/delete-all">Delete all</a> <a href="https://elsewhere.test/x">Other site</a>
<script>
  fetch('/api/v1/me').then(r => r.json());
  if (location.pathname === '/contacts') {
    fetch('/api/v1/contacts?limit=10&sort=desc').then(r => r.json());
    fetch('/api/v1/contacts', {method: 'POST',
          headers: {'content-type': 'application/json', 'x-csrf-token': 'csrf-abc-123'},
          body: JSON.stringify({email: 'jane@example.com', listIds: [3]})});
  }
  if (location.pathname === '/lists') fetch('/api/v1/lists/12345/contacts').then(r => r.json());
</script></body></html>"""


class Handler(BaseHTTPRequestHandler):
    hits: list[str] = []

    def log_message(self, *args):  # quiet
        pass

    def _send(self, status, body, content_type="application/json", headers=None):
        data = body.encode()
        self.send_response(status)
        self.send_header("content-type", content_type)
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.send_header("content-length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        Handler.hits.append(f"GET {self.path}")
        if self.path.startswith("/login"):
            return self._send(200, "<html>login</html>", "text/html")
        if SESSION not in (self.headers.get("cookie") or ""):
            return self._send(302, "", headers={"location": "/login"})
        if self.path.startswith("/api/v1/me"):
            return self._send(200, json.dumps({"email": "owner@example.com", "plan": "free", "id": 7}))
        if self.path.startswith("/api/v1/contacts"):
            rows = [{"id": i, "email": f"c{i}@example.com", "listIds": [3]} for i in range(5)]
            return self._send(200, json.dumps({"contacts": rows, "count": 5}))
        if self.path.startswith("/api/v1/lists/"):
            return self._send(200, json.dumps([{"id": 1, "email": "x@example.com"}]))
        return self._send(200, PAGE, "text/html")

    def do_POST(self):
        Handler.hits.append(f"POST {self.path}")
        self._send(201, json.dumps({"id": 99}))


def start() -> tuple[str, ThreadingHTTPServer]:
    Handler.hits = []
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return f"http://localhost:{server.server_address[1]}", server
