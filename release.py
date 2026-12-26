"""Build a source archive from an explicit manifest. No publishing."""
from hashlib import sha256
from pathlib import Path
import json
import re
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED
from radar import __version__

ROOT = Path(__file__).resolve().parent
FILES = """
.dockerignore .env.example .gitignore Dockerfile compose.yaml release.py
README.md LICENSE CONTRIBUTING.md SECURITY.md CHANGELOG.md CODE_OF_CONDUCT.md ROADMAP.md
SECURITY-AUDIT.md TEST-REPORT.md
DEPLOYMENT-GUIDE.md .gitattributes
.github/workflows/ci.yml .github/ISSUE_TEMPLATE/bug.md .github/ISSUE_TEMPLATE/feature.md
.github/pull_request_template.md
deploy/cm-radar.service integrations/n8n.json
docs/images/overview.png docs/images/dark.png docs/images/mobile.png
radar/__init__.py radar/__main__.py radar/extract.py radar/sources.py radar/store.py
radar/exa.py radar/catalog.json radar/web/index.html radar/web/app.js radar/web/style.css
tests/container.py tests/__init__.py tests/browser.cjs tests/smoke.py tests/test_radar.py tests/test_release.py
""".split()
SUSPECT = re.compile(
    r"(?i)(?:[a-z]:[/\\]users[/\\]|/hom[e]/[^/\s]+/|/user[s]/[^/\s]+/|"
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----|gh[pousr]_[a-z0-9]{30,}|"
    r"\b\d{8,12}:[a-z0-9_-]{32,}|(?:EXA_API_KEY|TELEGRAM_BOT_TOKEN|RADAR_AUTOMATION_TOKEN)"
    r"\s*=\s*['\"]?[a-z0-9_-]{24,})"
)


def build():
    payload = {}
    for name in FILES:
        path = ROOT / name
        if path.resolve() != path or not path.is_file():
            raise ValueError(f"Missing or redirected file: {name}")
        raw = path.read_bytes()
        if name.endswith(".png"):
            if not raw.startswith(b"\x89PNG\r\n\x1a\n") or b"tEXt" in raw or b"eXIf" in raw:
                raise ValueError(f"Review image metadata: {name}")
        else:
            content = raw.decode("utf8").replace("\r\n", "\n")
            raw = content.encode("utf8")
            if SUSPECT.search(content):
                raise ValueError(f"Review credentials or machine paths: {name}")
            if name.endswith(".json"):
                json.loads(content)
            if name.endswith(".py"):
                compile(content, name, "exec")
        payload[name] = raw
    target = ROOT / "dist" / f"cm-opportunity-radar-v{__version__}.zip"
    target.parent.mkdir(exist_ok=True)
    with ZipFile(target, "w", compression=ZIP_DEFLATED) as archive:
        for name, raw in payload.items():
            info = ZipInfo(name, date_time=(2026, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            archive.writestr(info, raw, compress_type=ZIP_DEFLATED)
    with ZipFile(target) as archive:
        if archive.testzip() or set(archive.namelist()) != set(FILES):
            raise ValueError("Invalid source archive")
    digest = sha256(target.read_bytes()).hexdigest()
    target.with_suffix(".zip.sha256").write_text(f"{digest}  {target.name}\n", encoding="ascii")
    print(f"Release archive: {len(payload)} files, SHA-256 {digest}")


if __name__ == "__main__":
    build()
