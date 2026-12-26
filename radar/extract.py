import re
import unicodedata
import ipaddress
from datetime import date
from html.parser import HTMLParser
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode

RULES = {
    "Hackathons": r"coding competition|coding challenge|concurso de programación|concours de programmation|hackathon|hackatón|datathon|هاكاثون|黑客松",
    "AI credits": r"\b(?:cloud|ai\b|azure|aws|api|gpu|startup).{0,45}credits?|credits?.{0,30}(?:cloud|ai\b|api)|crédits? cloud|créditos? (?:de |para )?(?:ia|nube|cloud)|رصيد|云额度",
    "GPU offers": r"model training (?:program|opportunit|compute)|(?:free|shared|access|grant|gratuit|gratis|مجاني|免费).{0,35}gpu|gpu.{0,35}(?:free|access|offer|grant|gratuit|gratis|مجاني|免费)|zerogpu",
    "Business": r"\b(?:grants?|accelerator|incubator|fellowship|accélérateur|subvention|aceleradora|incubateur|bolsas|förderprogramm|becas?)\b|منحة|孵化器",
    "Dev resources": r"free (?:tier|tool|course|api|developer|resource|hosting|access)|open course|(?:cours|curso|api|outil|hosting|herramienta) (?:gratuit|gratis)|kostenlose (?:tools|kurse)|دورة مجانية|免费课程",
    "Open source": r"open[- ]source|logiciel libre|código abierto|مفتوح المصدر|开源",
}
GROUPS = {
    "Students": "student|étudiant|estudiante|طلاب|学生",
    "Startups": "startups?|jeunes pousses|empresas emergentes|الشركات الناشئة|初创",
    "Researchers": "researcher|chercheur|investigador|باحث|研究员",
    "Nonprofits": "nonprofit|non-profit|sans but lucratif|sin fines de lucro|非营利",
}


class Plain(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []

    def handle_data(self, data):
        self.parts.append(data)


def clean(s):
    parser = Plain()
    parser.feed(unicodedata.normalize("NFKC", (s or "")[:16000]))
    return " ".join(re.sub(r"[\x00-\x08\u202a-\u202e\u2066-\u2069]", "", " ".join(parser.parts)).split())


def canonical(url):
    try:
        if not isinstance(url, str) or len(url) > 2048 or re.search(r"[\s\x00-\x1f\x7f]", url):
            return
        u = urlsplit(url)
        if u.scheme not in ("http", "https") or not u.hostname or u.username is not None or "\\" in url:
            return
        host = u.hostname.encode("idna").decode()
        if not re.fullmatch(r"[\w.-]+", host):
            return
        if "." not in host or host.rstrip(".").endswith((".local", ".internal", ".localhost", ".lan")):
            return
        try:
            if not ipaddress.ip_address(host).is_global:
                return
        except ValueError:
            if not re.search(r"[a-z]", host.split(".")[-1]) or host.split(".")[-1].startswith("0x"):
                return
        if u.port and u.port != (443 if u.scheme == "https" else 80):
            host += f":{u.port}"
        params = [(k, v) for k, v in parse_qsl(u.query, keep_blank_values=True)
                  if not k.lower().startswith(("utm_", "fbclid", "gclid", "msclkid", "mc_cid", "mc_eid"))]
        if any(k.lower() in {"access_token", "api_key", "token", "password", "signature", "x-amz-signature"} for k, _ in params):
            return
        path = u.path.rstrip("/")
        if host in ("github.com", "www.github.com") and re.fullmatch(r"/[\w.-]+/[\w.-]+", path):
            host, path = "github.com", path.lower().removesuffix(".git")
        return urlunsplit((u.scheme, host, path, urlencode(sorted(params)), ""))
    except (ValueError, UnicodeError):
        return


def deadline(s):
    s = s.lower()
    s = re.sub(r"(\d{4})年(\d{1,2})月(\d{1,2})日", lambda m: "%04d-%02d-%02d" % tuple(map(int, m.groups())), s)
    months = ("january janvier enero janeiro", "february février febrero fevereiro",
              "march mars marzo março", "april avril abril", "may mai mayo maio",
              "june juin junio junho", "july juillet julio julho", "august août agosto",
              "september septembre septiembre setembro", "october octobre octubre outubro",
              "november novembre noviembre novembro", "december décembre diciembre dezembro")
    def reorder(m):
        for i, names in enumerate(months, 1):
            if m[2] in names.split():
                return f"{m[3]}-{i:02}-{int(m[1]):02}"
        return m[0]
    s = re.sub(r"(\d{1,2}) (?:de )?([a-zà-ÿ]+) (?:de )?(\d{4})", reorder, s)
    match = re.search(r"(?:applications close|closes on|prazo|inscrições até|bewerbungsfrist|deadline|apply by|submit by|date limite|fecha límite|hasta el|آخر موعد|截止)[^\d]{0,24}?(\d{4}-\d\d-\d\d|\d{1,2}/\d{1,2}/\d{4}|[a-z]+ \d{1,2},? \d{4})", s.lower())
    if match:
        value = match[1]
        try:
            if "/" in value:
                day, month, year = map(int, value.split("/"))
                if day <= 12:
                    return None
                return date(year, month, day).isoformat()
            if " " in value:
                month, day, year = value.replace(",", "").split()
                names = "january february march april may june july august september october november december".split()
                return date(int(year), names.index(month) + 1, int(day)).isoformat()
            return date.fromisoformat(value).isoformat()
        except ValueError:
            pass


def extract(title, url, body="", category=None, **meta):
    key = canonical(url)
    title, body = clean(title)[:180], clean(body)[:600]
    if not key or not title:
        return
    s = (title + " " + body).lower()
    if re.search(r"ignore (?:all |any )?(?:previous|prior) instructions|system prompt|reveal (?:your |the )?(?:api key|secrets)", s):
        return
    if not category and re.search(r"credit card|credit score|credit rating|hackathon (?:recap|winners)|(?:loan|mortgage) credits?", s):
        return
    category = category or next((k for k, rule in RULES.items() if re.search(rule, s)), None)
    if category:
        groups = [k for k, rule in GROUPS.items() if re.search(rule, s)]
        meta.setdefault("proof", "")
        return dict(key=key, title=title, url=key, body=body, category=category,
                    audience=", ".join(groups) + " (inferred)" if groups else "Check source",
                    due=deadline(s), **meta)


def enrich(row):
    text = (row["title"] + " " + row["body"] + " " + row["audience"]).lower()
    places = {
        "Maine, US": r"\bmaine\b", "US": r"\b(?:usa|united states|us residents|us only|estados unidos)\b",
        "EU": r"\b(?:eu only|european union|union européenne|unión europea|eu residents)\b",
        "India": r"\bindia\b", "Canada": r"\bcanada\b", "France": r"\bfrance\b",
        "Worldwide": r"\b(?:worldwide|world-wide|all countries|tous les pays|todo el mundo)\b|全球",
    }
    row["region"] = ", ".join(k for k,v in places.items() if re.search(v, text)) or "Unknown"
    row["closed"] = bool(re.search(r"applications (?:are |have )?closed|no longer accepting|offer expired|inscriptions closes|convocatoria cerrada|已截止|انتهى التقديم", text))
    match = re.search(r"(?:\busd\s*|\$)(\d{1,3}(?:,\d{3})+|\d{1,8})(?:\.(\d{1,2}))?\s*(k)?(?![\w.,]\d)\s*(?:in |of )?(?:cloud |api |ai |gpu )?(?:credits?|grant|prize)", text)
    row["usd"] = round(float(match[1].replace(",", "")+"."+(match[2] or "0")) * (1000 if match[3] else 1), 2) if match else None
