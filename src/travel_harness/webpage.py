"""공개 웹페이지 하나를 열어 글과 링크를 읽는다. 검색은 하지 않는다."""
import html
import ipaddress
import re
import socket
import urllib.request
from urllib.parse import urljoin, urlsplit

MAX_PAGE = 600_000
MAX_TEXT = 5000  # 모델에 넘길 한 페이지의 글자 수
USEFUL = re.compile(r"요금|이용\s*(?:안내|시간|요금)|가격|객실|메뉴|관람|운영\s*시간|입장|예약\s*안내|price|room|menu", re.I)


def public(url: str) -> bool:
    """웹의 공개 주소인지. 자료에 섞인 주소로 내 컴퓨터나 공유기에 접속하지 않게 한다."""
    try:
        parts = urlsplit(url)
        if parts.scheme not in ("http", "https") or not parts.hostname:
            return False
        return all(ipaddress.ip_address(a[4][0]).is_global for a in socket.getaddrinfo(parts.hostname, None))
    except (OSError, ValueError):
        return False


class _PublicOnly(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return super().redirect_request(req, fp, code, msg, headers, newurl) if public(newurl) else None


def read(url: str) -> str:
    """페이지의 HTML. 열지 못하면 빈 글."""
    if not public(url):
        return ""
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; travel-planner/1.0)"})
    try:
        with urllib.request.build_opener(_PublicOnly).open(request, timeout=6) as response:
            body, said = response.read(MAX_PAGE), response.headers.get_content_charset()
    except (OSError, ValueError):
        return ""
    said = said or (m[1].decode() if (m := re.search(rb"charset=[\"']?([\w-]+)", body[:3000], re.I)) else "utf-8")
    try:
        return body.decode("cp949" if said.lower() in ("euc-kr", "ks_c_5601-1987") else said, "replace")
    except LookupError:
        return body.decode("utf-8", "replace")


def plain(page: str) -> str:
    page = re.sub(r"(?is)<(script|style|noscript|svg)\b.*?</\1>|<!--.*?-->", " ", page)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", page))).strip()


def useful_links(page: str, url: str, limit: int = 2) -> list[str]:
    """요금이나 시간이 있을 만한 같은 사이트의 링크."""
    found = []
    for href, label in re.findall(r"""(?is)<a\b[^>]*href\s*=\s*["']([^"'#]+)["'][^>]*>(.*?)</a>""", page):
        link = urljoin(url, html.unescape(href).strip())
        if USEFUL.search(plain(label)) and urlsplit(link).scheme in ("http", "https") and urlsplit(link).netloc == urlsplit(url).netloc:
            found.append(link)
    return [u for u in dict.fromkeys(found) if u != url][:limit]


def texts(url: str) -> dict[str, str]:
    """{주소: 글}. 첫 페이지와, 거기서 이어지는 요금·이용 안내 페이지."""
    first = read(url)
    pages = {url: first, **{u: read(u) for u in useful_links(first, url)}}
    return {u: text[:MAX_TEXT] for u, page in pages.items() if (text := plain(page))}
