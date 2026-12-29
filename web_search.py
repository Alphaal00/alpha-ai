"""Optional public-web search for ALPHA; no external AI model is used."""
from html.parser import HTMLParser
from urllib.parse import parse_qs, quote_plus, urlsplit
from urllib.request import Request, urlopen

SEARCH_URL = "https://html.duckduckgo.com/html/?q="
USER_AGENT = "ALPHA-AI-WebSearch/1.0 (+https://github.com/MohammadAmin00/alpha-ai)"
MAX_QUERY_CHARS = 200
MAX_RESPONSE_BYTES = 1_000_000


class _ResultsParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.results = []
        self._active = None
        self._capture = None
        self._parts = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        classes = set(attrs.get("class", "").split())
        if tag == "a" and "result__a" in classes:
            self._finish_capture()
            self._commit_active()
            self._active = {"title": "", "url": attrs.get("href", "")}
            self._capture = "title"
            self._parts = []
        elif self._active is not None and tag in ("a", "div", "span") and "result__snippet" in classes:
            self._finish_capture()
            self._capture = "snippet"
            self._parts = []

    def handle_data(self, data):
        if self._capture:
            self._parts.append(data)

    def handle_endtag(self, tag):
        if self._capture == "title" and tag == "a":
            self._finish_capture()
        elif self._capture == "snippet" and tag in ("div", "span"):
            self._finish_capture()

    def _finish_capture(self):
        if self._active is not None and self._capture:
            value = " ".join(" ".join(self._parts).split())
            if value:
                self._active[self._capture] = value
        self._capture = None
        self._parts = []

    def _commit_active(self):
        if self._active and self._active.get("title") and self._active.get("url"):
            self.results.append(self._active)
        self._active = None


def _real_url(href):
    parsed = urlsplit(href)
    if parsed.scheme in ("http", "https") and parsed.netloc:
        return href
    params = parse_qs(parsed.query)
    target = params.get("uddg", [None])[0]
    if target:
        decoded = urlsplit(target)
        if decoded.scheme in ("http", "https") and decoded.netloc:
            return target
    return None


def search_web(query, limit=5, timeout=8):
    """Return up to five public search snippets for an explicit user query."""
    if not isinstance(query, str) or not query.strip():
        raise ValueError("متن جست‌وجو خالی است.")
    query = " ".join(query.split())[:MAX_QUERY_CHARS]
    request = Request(
        SEARCH_URL + quote_plus(query),
        headers={"User-Agent": USER_AGENT, "Accept": "text/html"},
        method="GET",
    )
    try:
        with urlopen(request, timeout=timeout) as response:
            status = getattr(response, "status", 200)
            if status != 200:
                raise RuntimeError(f"جست‌وجوی وب با خطای HTTP {status} روبه‌رو شد.")
            raw = response.read(MAX_RESPONSE_BYTES + 1)
    except Exception as error:
        raise RuntimeError("اتصال جست‌وجوی وب برقرار نشد؛ اتصال اینترنت را بررسی کن.") from error
    if len(raw) > MAX_RESPONSE_BYTES:
        raise RuntimeError("پاسخ جست‌وجوی وب بیش از اندازه بزرگ بود.")
    html = raw.decode("utf-8", "replace")
    parser = _ResultsParser()
    parser.feed(html)
    parser.close()
    parser._finish_capture()
    parser._commit_active()
    results = []
    seen = set()
    for item in parser.results:
        url = _real_url(item["url"])
        if not url or url in seen:
            continue
        seen.add(url)
        results.append({
            "title": item["title"][:240],
            "snippet": item.get("snippet", "")[:600],
            "url": url,
        })
        if len(results) >= max(1, min(int(limit), 5)):
            break
    if not results:
        return f"برای «{query}» نتیجه قابل‌نمایشی پیدا نشد."
    lines = [f"نتایج جست‌وجوی اینترنت برای: {query}"]
    for index, item in enumerate(results, 1):
        lines.append(f"{index}. {item['title']}")
        if item["snippet"]:
            lines.append(item["snippet"])
        lines.append(item["url"])
    lines.append("توجه: این‌ها خلاصه نتایج وب هستند؛ برای تصمیم مهم، منبع اصلی را بازبینی کن.")
    return "\n".join(lines)
