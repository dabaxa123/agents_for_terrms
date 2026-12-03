import warnings
from urllib.parse import urlparse

import httpx

# urllib3 (via trafilatura) warns about SOCKS when a proxy env var is set; irrelevant here
warnings.filterwarnings("ignore", message="SOCKS support in urllib3")
import trafilatura  # noqa: E402

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36",
    "Accept-Language": "en-US,en;q=0.9",
}
MIN_CHARS = 200  # below this the page is probably JS-rendered or blocked


def domain_of(url: str) -> str:
    host = (urlparse(url).hostname or "").lower()
    return host[4:] if host.startswith("www.") else host


def fetch_html(url: str) -> str:
    resp = httpx.get(url, headers=HEADERS, follow_redirects=True, timeout=30)
    resp.raise_for_status()
    return resp.text


def extract_text(html: str, url: str | None = None) -> str:
    text = trafilatura.extract(html, url=url, include_comments=False, include_tables=True, favor_recall=True)
    if not text or len(text) < MIN_CHARS:
        raise ValueError(f"could not extract policy text from {url or 'page'} (JS-rendered or blocked?)")
    return text


def fetch(url: str) -> str:
    return extract_text(fetch_html(url), url)
