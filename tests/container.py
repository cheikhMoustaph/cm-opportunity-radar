"""Exercise disposable Compose projects. Run with python -m tests.container."""
import json
import os
import subprocess
import tempfile
import time
from urllib.request import Request, urlopen
from uuid import uuid4


EXPORT = """
import shutil, sqlite3, sys
with sqlite3.connect('data/opportunities.sqlite') as src, sqlite3.connect('data/snapshot.sqlite') as dst:
    src.backup(dst)
dst.close()
with open('data/snapshot.sqlite', 'rb') as snapshot:
    shutil.copyfileobj(snapshot, sys.stdout.buffer)
"""

RESTORE = """
import shutil, sqlite3, sys
with open('data/import.sqlite', 'xb') as snapshot:
    shutil.copyfileobj(sys.stdin.buffer, snapshot)
with sqlite3.connect('file:data/import.sqlite?mode=ro&immutable=1', uri=True) as src:
    if src.execute('PRAGMA integrity_check').fetchone() != ('ok',):
        raise RuntimeError('Invalid backup')
    src.backup(sqlite3.connect('data/opportunities.sqlite'))
"""


def recover_volume(compose):
    # Python owns the private temporary file. Docker only streams bytes over pipes.
    # Disable read-ahead so the child's inherited descriptor also rewinds to byte zero.
    with tempfile.TemporaryFile(buffering=0) as backup:
        compose("exec", "-T", "radar", "python", "-c", EXPORT, stdout=backup)
        backup.seek(0)
        if backup.read(16) != b"SQLite format 3\x00":
            raise RuntimeError("Invalid SQLite export before volume removal")
        backup.seek(0)
        print("SQLite snapshot exported", flush=True)
        compose("down", "--volumes")
        compose("create", "radar")
        compose("run", "--rm", "--no-deps", "-T", "radar", "python", "-c", RESTORE, stdin=backup)
        print("Fresh volume restored and SQLite integrity verified", flush=True)


def run():
    env = dict(os.environ, RADAR_INTERVAL_MINUTES="0", EXA_ENABLED="0", EXA_API_KEY="",
               EXA_DAILY_REQUESTS="0", EXA_MONTHLY_CENTS="0", TELEGRAM_BOT_TOKEN="",
               TELEGRAM_CHAT_ID="", RADAR_AUTOMATION_TOKEN="")
    project = "radarcheck" + uuid4().hex[:10]
    base = ["docker", "compose", "-p", project, "-f", "compose.yaml"]

    def compose(*args, **streams):
        subprocess.run([*base, *args], check=True, env=env, timeout=480, **streams)

    def request(path, body=None):
        data = json.dumps(body).encode() if body else None
        req = Request("http://127.0.0.1:8787/" + path, data=data, headers={"X-Radar":"1"})
        with urlopen(req, timeout=10) as response:
            return json.load(response)

    def ready():
        for _ in range(60):
            try:
                if request("readyz")["status"] == "ready":
                    return
            except OSError:
                pass
            time.sleep(1)
        raise TimeoutError("Service did not become ready")

    compose("config", "--quiet")
    try:
        compose("up", "--build", "-d", "--wait")
        ready()
        s = request("api/state")
        assert not s["exa"]["enabled"] and not s["interval"] and s["telegram"] == "Disabled"
        assert request("healthz")["status"] == "ok"
        row = s["items"][0]
        assert not row["saved"]
        request("api/edit", {"field":"saved", "id":row["id"], "value":True})
        compose("restart", "radar")
        ready()
        assert request("api/state")["items"][0]["saved"]
        print("Health, readiness and restart persistence passed", flush=True)
        recover_volume(compose)
        compose("up", "-d", "--wait")
        ready()
        assert request("api/state")["items"][0]["saved"]
        print("Container restart and fresh-volume restore passed")
    finally:
        compose("down", "--volumes")


if __name__ == "__main__":
    run()
