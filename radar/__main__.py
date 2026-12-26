import json
import hmac
import re
import os
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from . import store

WEB = Path(__file__).parent / "web"
PORT = int(os.getenv("PORT", "8787"))


class Handler(BaseHTTPRequestHandler):
    def setup(self):
        super().setup()
        self.connection.settimeout(15)

    def log_message(self, *args):
        # Request paths and headers may contain credentials.
        pass

    def reply(self, value, status=200, mime="application/json"):
        body = value if isinstance(value, bytes) else json.dumps(value).encode()
        self.send_response(status)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.end_headers()
        self.wfile.write(body)

    def local(self):
        hosts = self.headers.get_all("Host", [])
        return len(hosts) == 1 and bool(re.fullmatch(r"(?:127\.0\.0\.1|localhost)(?::[0-9]{1,5})?", hosts[0]))

    def automation(self):
        token = os.getenv("RADAR_AUTOMATION_TOKEN", "")
        return (len(token) >= 32 and not self.headers.get("Origin") and
                self.path in ("/api/sync", "/api/state") and
                hmac.compare_digest(self.headers.get("Authorization", "").encode(),
                                    ("Bearer " + token).encode()))

    def do_GET(self):
        if not self.local() and not self.automation():
            return self.reply({}, 403)
        if self.path == "/healthz":
            return self.reply({"status":"ok", "version":"0.1.0"})
        if self.path == "/readyz":
            try:
                with store.connect() as db:
                    db.execute("SELECT id FROM opportunities LIMIT 1")
            except store.sqlite3.Error:
                return self.reply({"status":"unavailable"}, 503)
            return self.reply({"status":"ready"})
        if self.path == "/api/state":
            return self.reply(store.state())
        files = {"/": ("index.html", "text/html"), "/app.js": ("app.js", "text/javascript"),
                 "/style.css": ("style.css", "text/css")}
        if self.path in files:
            name, mime = files[self.path]
            return self.reply((WEB / name).read_bytes(), mime=mime)
        self.reply({}, 404)

    def do_POST(self):
        if not self.automation() and (not self.local() or self.headers.get("X-Radar") != "1"
                or self.headers.get("Origin", "http://" + self.headers["Host"]) != "http://" + self.headers["Host"]):
            return self.reply({}, 403)
        if self.path in ("/api/exa/pause", "/api/exa/resume"):
            with store.connect() as db:
                db.execute("INSERT OR REPLACE INTO preferences VALUES('pause',?)", (int(self.path.endswith("/pause")),))
            return self.reply({"ok": True})
        if self.path == "/api/sync":
            return self.reply({"started": store.sync(True)})
        if self.path == "/api/edit":
            try:
                n = int(self.headers["Content-Length"])
                if not 0 < n <= 1024:
                    raise ValueError()
                store.edit(json.loads(self.rfile.read(n)))
            except (KeyError, ValueError, TypeError, OverflowError):
                return self.reply({}, 400)
            return self.reply({"ok": True})
        self.reply({}, 404)


def schedule():
    while True:
        try:
            store.sync()
        except Exception:
            print("Scheduled scan failed. Retrying on next interval.", file=sys.stderr)
        threading.Event().wait(store.INTERVAL * 60)


if __name__ == "__main__":
    store.init()
    if "--sync" in sys.argv:
        store.sync()
        print(json.dumps(store.state()["sources"], indent=2))
    else:
        server = ThreadingHTTPServer((os.getenv("RADAR_BIND", "127.0.0.1"), PORT), Handler)
        if store.INTERVAL > 0:
            threading.Thread(target=schedule, daemon=True).start()
        print(f"CM Opportunity Radar at http://127.0.0.1:{PORT}", flush=True)
        server.serve_forever()
