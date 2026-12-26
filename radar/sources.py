import json
import re
import ssl
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, build_opener, HTTPRedirectHandler, HTTPSHandler
from xml.etree import ElementTree as ET
from urllib.parse import urlsplit, urlencode

from .extract import canonical, extract


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def fetch(url, data=None, headers=None):
    req = Request(url, data=data, headers={"User-Agent": "CM-Opportunity-Radar/0.1.0", **(headers or {})})
    with build_opener(NoRedirect(), HTTPSHandler(context=ssl.create_default_context())).open(req, timeout=10) as r:
        raw = r.read(4_000_001)
    if len(raw) > 4_000_000:
        raise ValueError("Oversized response")
    return raw


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def catalog():
    for title, provider, category, url, body, audience, *dates in json.loads(
            Path(__file__).with_name("catalog.json").read_text(encoding="utf8")):
        yield dict(key=canonical(url), url=url, title=title, provider=provider, category=category,
                   body=body, audience=audience, due=dates[0] if dates else None,
                   checked="2026-12-26", proof="Program or event listed on the linked official page at editorial review.")


def repos(url):
    for repo in json.loads(fetch(url))["items"]:
        name = repo["full_name"]
        link = repo["html_url"]
        if (repo.get("private") or repo.get("disabled") or link != "https://github.com/" + name or not re.fullmatch(r"[\w.-]+/[\w.-]+", name)
                or repo.get("archived") or (repo.get("license") or {}).get("spdx_id") != "MIT"):
            continue
        yield extract(name, link, repo.get("description"), "Open source",
                      provider="GitHub", checked=now()[:10],
                      proof="GitHub API confirms a public repository with an MIT license. Code has not been audited.")


def feed(url):
    raw = fetch(url).decode("utf-8-sig")
    if "<!DOCTYPE" in raw.upper() or "<!ENTITY" in raw.upper() or "\x00" in raw:
        raise ValueError("Unsafe XML")
    for item in ET.fromstring(raw).findall("./channel/item")[:60]:
        link = item.findtext("link") or ""
        host = urlsplit(url).hostname
        allowed = {"github.blog", "blog.github.com"} if host == "blog.github.com" else {host}
        if canonical(link) and urlsplit(link).netloc in allowed and link.startswith("https://"):
            yield extract(item.findtext("title"), link, item.findtext("description"),
                          provider=host, checked=now()[:10],
                          proof="Publisher RSS confirms this article. Opportunity classification is inferred.")


def stories(url):
    for item in json.loads(fetch(url))["hits"]:
        link = item.get("url") or "https://news.ycombinator.com/item?id=" + item["objectID"]
        title = item.get("title") or ""
        if re.search(r"credit (downgraded|boom)|gets credit|reflections|suck now|preps you|joins the|^Ask HN|will be abused|purchasing parity|hackathon projects", title, re.I):
            continue
        if not extract(title, link):
            continue
        yield extract(title, link, item.get("story_text"),
                      provider="Hacker News", checked=now()[:10],
                      origin="https://news.ycombinator.com/item?id=" + str(int(item["objectID"])))


SOURCES = {
    "Provider directory": (catalog, ""),
    "GitHub repositories": (repos, "https://api.github.com/search/repositories?q=topic:llm+stars:%3E5000+license:mit&sort=stars&per_page=10"),
    "Hugging Face RSS": (feed, "https://huggingface.co/blog/feed.xml"),
    "GitHub Blog RSS": (feed, "https://blog.github.com/feed/"),
    **{"HN • " + term: (stories, "https://hn.algolia.com/api/v1/search_by_date?" +
                       urlencode(dict(query=term, tags="story")))
       for term in ("hackathon", "free GPU", "AI credits", "free developer", "startup accelerator",
                    "hackatón", "crédits cloud")}
}
