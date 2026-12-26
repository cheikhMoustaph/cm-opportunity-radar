"""Optional browser test. Uses a temporary SQLite file."""
import os
import subprocess
import tempfile
from pathlib import Path
from threading import Thread
from http.server import ThreadingHTTPServer

from radar import store
from radar.__main__ import Handler

with tempfile.TemporaryDirectory() as folder:
    store.DB = Path(folder) / "test.sqlite"
    os.environ["EXA_ENABLED"] = "0"
    os.environ.pop("TELEGRAM_BOT_TOKEN", None)
    store.INTERVAL = 0
    store.init()
    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        try:
            subprocess.run(["node", "tests/browser.cjs"], check=True,
                           env=dict(os.environ, TEST_URL="http://127.0.0.1:%d" % server.server_port))
        finally:
            server.shutdown()
