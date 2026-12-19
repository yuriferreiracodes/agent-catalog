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
  try { const s = new WebSocket('ws://' + location.host + '/live'); s.onopen = () => s.send('{"do":"send"}'); }
  catch (e) {}
</script></body></html>"""


# A single-page app: most features appear only after a click (tabs, "show more", a modal).
SPA = """<!doctype html><html><head><title>Acme CRM</title></head><body>
<nav><a href="/app">Home</a> <a href="/app/reports">Reports</a> <a href="/app/deals">Deals</a>
  <a href="https://elsewhere.test/">Partner site</a></nav>
<h1>Contacts</h1>
<div role="tablist"><button role="tab" id="t1">Lists</button> <button role="tab" id="t2">Segments</button></div>
<button id="more">Show more</button>
<button id="new">Create contact</button>
<button id="del">Delete all contacts</button>
<button id="send">Send campaign</button>
<button id="out">Log out</button>
<a href="mailto:owner@example.com">Email us</a>
<div id="modal" role="dialog" aria-modal="true" hidden>
  <form id="f"><input name="email" placeholder="Email"> <button type="submit">Save</button></form>
  <button id="close">Close</button>
</div>
<script>
  const j = (url, opt) => fetch(url, opt).then(r => r.status === 204 ? null : r.json());
  j('/api/v1/me');
  if (location.pathname === '/app/reports') j('/api/v1/reports/summary');
  t1.onclick = () => j('/api/v1/lists');
  t2.onclick = () => j('/api/v1/segments?limit=20');
  more.onclick = () => j('/api/v1/contacts?page=2');
  newBtn = document.getElementById('new');
  newBtn.onclick = () => { modal.hidden = false; j('/api/v1/contact-attributes'); };
  close.onclick = () => { modal.hidden = true; };
  document.addEventListener('keydown', e => { if (e.key === 'Escape') modal.hidden = true; });
  f.onsubmit = e => { e.preventDefault(); j('/api/v1/contacts', {method: 'POST', body: '{"email":"x@example.com"}',
                                                                  headers: {'content-type': 'application/json'}}); };
  del.onclick = () => j('/api/v1/contacts', {method: 'DELETE'});
  send.onclick = () => j('/api/v1/campaigns/send', {method: 'POST'});
  out.onclick = () => { location.href = '/logout'; };
</script></body></html>"""

API = {
    "/api/v1/lists": [{"id": 1, "name": "Newsletter"}],
    "/api/v1/segments": [{"id": 3, "name": "VIP"}],
    "/api/v1/reports/summary": {"sent": 10},
    "/api/v1/contact-attributes": [{"name": "FIRSTNAME", "type": "text"}],
}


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
        if (self.headers.get("upgrade") or "").lower() == "websocket":  # a WebSocket that reached the server
            Handler.hits.append(f"WS {self.path}")
            return self._send(400, "")
        Handler.hits.append(f"GET {self.path}")
        if self.path.startswith("/login"):
            return self._send(200, "<html>login</html>", "text/html")
        if SESSION not in (self.headers.get("cookie") or ""):
            return self._send(302, "", headers={"location": "/login"})
        path = self.path.split("?")[0]
        if path in API:
            return self._send(200, json.dumps(API[path]))
        if path == "/app/deals":  # an old link that redirects
            return self._send(302, "", headers={"location": "/app/reports"})
        if path.startswith("/app"):
            return self._send(200, SPA, "text/html")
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

    def do_DELETE(self):
        Handler.hits.append(f"DELETE {self.path}")
        self._send(204, "")


def start() -> tuple[str, ThreadingHTTPServer]:
    Handler.hits = []
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return f"http://localhost:{server.server_address[1]}", server
