"""일정에서 누른 장소의 자세한 정보. 여행 그래프와 따로 돌아서, 보는 동안에도 대화와 수정안은 그대로다.

에이전트가 웹에서 찾고(agents/details.py), 실제로 조회한 페이지가 근거인 항목만 남긴다. 결과는 RESEARCH_TTL_DAYS일 동안 다시 쓴다.
사진은 파일로 저장하지 않고, 출처 페이지가 공유용으로 내건 대표 이미지의 주소만 남긴다.
"""
import hashlib
import html
import ipaddress
import json
import re
import socket
import threading
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from typing import TypedDict
from urllib.parse import urljoin, urlsplit

from langgraph.graph import END, START, StateGraph

from . import tools
from .agents import details
from .config import RESEARCH_TTL_DAYS

PROOF = {"address": ("address",), "summary": ("summary",), "items": ("items", "price"), "price_note": ("price", "items"),
         "review_summary": ("reviews",)}
NOT_A_PHOTO = re.compile(r"logo|default|favicon|icon|/seo/|og[_-]?image\.|sns|share|noimg|no_image", re.I)
MAX_PAGE = 600_000
MAX_PHOTOS = 8


class InfoState(TypedDict, total=False):
    city: str
    place: dict
    info: dict


def _file(city: str, place: dict):
    return tools.RESEARCH_DIR / "places" / f'{hashlib.sha256(f"{city}/{place["place_id"]}".encode()).hexdigest()[:16]}.json'


def _saved(path) -> dict | None:
    if not path.exists():
        return None
    record = json.loads(path.read_text(encoding="utf-8"))
    return record if record["looked_at"] >= (date.today() - timedelta(days=RESEARCH_TTL_DAYS)).isoformat() else None


def _public(url: str) -> bool:
    """웹의 공개 주소인지. 조사 결과에 섞인 주소로 내 컴퓨터나 공유기에 접속하지 않게 한다."""
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https") or not parts.hostname:
        return False
    try:
        return all(ipaddress.ip_address(a[4][0]).is_global for a in socket.getaddrinfo(parts.hostname, None))
    except (OSError, ValueError):
        return False


class _PublicOnly(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return super().redirect_request(req, fp, code, msg, headers, newurl) if _public(newurl) else None


def _read(url: str) -> str:
    if not _public(url):
        return ""
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; travel-planner/1.0)"})
    try:
        with urllib.request.build_opener(_PublicOnly).open(request, timeout=6) as response:
            return response.read(MAX_PAGE).decode("utf-8", "replace")
    except (OSError, ValueError):
        return ""


def _cover(page: str, url: str) -> str | None:
    """페이지가 공유용으로 내건 대표 이미지."""
    for tag in re.findall(r"<meta\b[^>]*>", page, re.I):
        if re.search(r"""=\s*["'](og:image|twitter:image)["']""", tag, re.I) and (m := re.search(r"""content\s*=\s*(["'])(.+?)\1""", tag, re.I)):
            image = urljoin(url, html.unescape(m[2]).strip())
            if urlsplit(image).scheme in ("http", "https") and not NOT_A_PHOTO.search(image):
                return image
    return None


def _named(page: str, url: str, name: str) -> list[str]:
    """설명(alt)에 장소 이름이 들어 있는 본문 사진. 이름이 없으면 광고나 다른 곳 사진일 수 있어 쓰지 않는다."""
    found = []
    for tag in re.findall(r"<img\b[^>]*>", page, re.I):
        said = {k.lower(): html.unescape(v).strip() for k, _, v in re.findall(r"""([\w-]+)\s*=\s*(["'])(.*?)\2""", tag)}
        image = urljoin(url, said.get("data-src") or said.get("src") or "")
        if name.replace(" ", "") in said.get("alt", "").replace(" ", "") and image.startswith(("http://", "https://")) and not NOT_A_PHOTO.search(image):
            found.append(image)
    return found[:3]


def photos(pages: list[dict], name: str) -> list[dict]:
    """[{image, url, title}]. 여러 페이지에 똑같이 걸린 것은 장소 사진이 아니라 사이트 대문이라 뺀다."""
    def look(p):
        text = _read(p["url"])
        cover = _cover(text, p["url"])
        return list(dict.fromkeys([*([cover] if cover else []), *_named(text, p["url"], name)]))
    with ThreadPoolExecutor(6) as pool:
        images = list(pool.map(look, pages))
    # 같은 사진을 크기만 바꿔 건 것(750_750_, 300_300_)은 하나로 본다
    file = lambda i: re.sub(r"\d{2,4}[_x]\d{2,4}[_-]?", "", i.split("?")[0]) + "?" + i.partition("?")[2]
    images = [list({file(i): i for i in reversed(found)}.values())[::-1] for found in images]
    every = [file(i) for found in images for i in found]
    # 페이지마다 대표 사진을 먼저, 그다음 본문 사진
    return [{"image": found[n], "url": p["url"], "title": p["title"]} for n in range(4) for found, p in zip(images, pages)
            if n < len(found) and every.count(file(found[n])) == 1][:MAX_PHOTOS]


def verified(found: dict, urls: list[str]) -> dict:
    """실제로 조회한 페이지에서 확인했다고 밝힌 항목만 남긴다."""
    opened = {tools._url_key(u): u for u in urls}
    pages = {tools._url_key(p["url"]): {**p, "url": opened[tools._url_key(p["url"])]} for p in found["pages"] if tools._url_key(p["url"]) in opened}
    proven = {topic for p in pages.values() for topic in p["about"]}
    kept = {k: found[k] if proven & set(topics) else ([] if k == "items" else None) for k, topics in PROOF.items()}
    kept["items"] = [i for i in kept["items"] if i["price_krw"] is None or i["price_krw"] >= 0][:6]
    return {**kept, "pages": list(pages.values())}


def build(llm):
    """장소 하나를 받아 정보를 돌려주는 작은 그래프."""
    busy, guard = {}, threading.Lock()

    def place_info(state: InfoState):
        city, place = state["city"], state["place"]
        path = _file(city, place)
        with guard:
            lock = busy.setdefault(path, threading.Lock())
        with lock:  # 같은 곳을 연달아 눌러도 한 번만 조사한다
            if record := _saved(path):
                return {"info": record}
            found, urls = details.look_up(llm, city, place)
            info = verified(found.model_dump(), urls)
            record = {**info, "photos": photos(info["pages"], place["name"]), "looked_at": date.today().isoformat()}
            if info["pages"]:  # 근거를 하나도 못 찾았으면 다음에 다시 찾는다
                path.parent.mkdir(parents=True, exist_ok=True)
                part = path.with_suffix(".tmp")
                part.write_text(json.dumps(record, ensure_ascii=False, indent=1), encoding="utf-8")
                part.replace(path)
            return {"info": record}

    g = StateGraph(InfoState)
    g.add_node("place_info", place_info)
    g.add_edge(START, "place_info")
    g.add_edge("place_info", END)
    return g.compile()
