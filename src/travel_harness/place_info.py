"""일정에서 누른 장소의 자세한 정보. 여행 그래프와 따로 돌아서, 보는 동안에도 대화와 수정안은 그대로다.

한국관광공사 자료가 있으면 그것을 쓴다(모델을 부르지 않는다). 없으면 에이전트(agents/details.py)가 저장된 출처 페이지를 읽거나,
웹 검색을 켰을 때는 웹에서 찾는다. 실제로 연 페이지가 근거인 항목만 남긴다. 결과는 영역별 기한(config.FRESH_DAYS)까지 다시 쓰고,
기한이 지나면 새로 찾되 찾지 못하면 저장된 것을 계속 쓴다.
사진은 파일로 저장하지 않고 주소만 남긴다.
"""
import hashlib
import html
import json
import re
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from typing import TypedDict
from urllib.parse import urljoin, urlsplit

from langgraph.graph import END, START, StateGraph

from . import config, public_api, tools, webpage
from .agents import details
from .config import FRESH_DAYS
from .webpage import read as _read

PROOF = {"address": ("address",), "summary": ("summary",), "items": ("items", "price"), "price_note": ("price", "items"),
         "review_summary": ("reviews",)}
NOT_A_PHOTO = re.compile(r"logo|default|favicon|icon|/seo/|og[_-]?image\.|sns|share|noimg|no_image", re.I)
MAX_PHOTOS = 8


class InfoState(TypedDict, total=False):
    city: str
    place: dict
    again: bool
    info: dict


def _file(city: str, place: dict):
    return tools.RESEARCH_DIR / "places" / f'{hashlib.sha256(f"{city}/{place["place_id"]}".encode()).hexdigest()[:16]}.json'


def _saved(path) -> dict | None:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def _fresh(record: dict, domain: str) -> bool:
    return record["looked_at"] >= (date.today() - timedelta(days=FRESH_DAYS[domain])).isoformat()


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
    kept = {k: found.get(k) if proven & set(topics) else ([] if k == "items" else None) for k, topics in PROOF.items()}
    kept["items"] = [i for i in kept["items"] if i["price_krw"] is None or i["price_krw"] >= 0][:6]
    return {**kept, "pages": list(pages.values())}


def _public_data(city: str, place: dict) -> dict | None:
    """한국관광공사 자료. 키가 없거나 조회하지 못하면 None."""
    if not public_api.has_tour():
        return None
    saved = next((p for p in tools.search_places(city, place["domain"]) if p["id"] == place["place_id"]), {})
    try:
        return public_api.about(city, {**place, **{k: saved[k] for k in ("content_id",) if saved.get(k)}})
    except (public_api.ApiError, KeyError, TypeError, ValueError):
        return None


def _look_up(llm, city: str, place: dict) -> dict:
    if not config.WEB_SEARCH_ON:
        if found := _public_data(city, place):
            return found
        url = place.get("source_url") or ""
        texts = webpage.texts(url) if url and url != public_api.TOUR_PAGE else {}
        if not texts:
            return {**verified({"pages": []}, []), "photos": []}
        found, urls = details.look_up(llm, city, place, texts)
    else:
        found, urls = details.look_up(llm, city, place)
    info = verified(found.model_dump(), urls)
    return {**info, "photos": photos(info["pages"], place["name"])}


_busy, _guard = {}, threading.Lock()


def _record(city: str, place: dict, find, again: bool = False) -> dict:
    """저장해 둔 정보. 없거나 오래됐거나 다시 확인하라고 하면(again) find()로 찾아 저장한다."""
    path = _file(city, place)
    with _guard:
        lock = _busy.setdefault(path, threading.Lock())
    with lock:  # 같은 곳을 연달아 눌러도 한 번만 조사한다
        old = _saved(path)
        if old and not again and _fresh(old, place["domain"]):
            return old
        info = find() or {"pages": [], "photos": []}
        if old and not info["pages"]:  # 새로 찾지 못했으면 앞서 확인한 것을 그 날짜와 함께 보여 준다
            return old
        record = {**info, "looked_at": date.today().isoformat()}
        if info["pages"]:  # 근거를 하나도 못 찾았으면 다음에 다시 찾는다
            path.parent.mkdir(parents=True, exist_ok=True)
            part = path.with_suffix(".tmp")
            part.write_text(json.dumps(record, ensure_ascii=False, indent=1), encoding="utf-8")
            part.replace(path)
        return record


def covers(city: str, places: list[dict]) -> dict[str, str]:
    """시간표에 넣을 사진 {place_id: 주소}. 저장된 정보와 관광공사 자료만 쓰고 모델은 부르지 않는다."""
    places = list({p["place_id"]: p for p in places}.values())
    with ThreadPoolExecutor(4) as pool:
        found = pool.map(lambda p: _record(city, p, lambda: _public_data(city, p)), places)
        return {p["place_id"]: info["photos"][0]["image"] for p, info in zip(places, found) if info.get("photos")}


def build(llm):
    """장소 하나를 받아 정보를 돌려주는 작은 그래프."""
    def place_info(state: InfoState):
        city, place = state["city"], state["place"]
        return {"info": _record(city, place, lambda: _look_up(llm, city, place), state.get("again", False))}

    g = StateGraph(InfoState)
    g.add_node("place_info", place_info)
    g.add_edge(START, "place_info")
    g.add_edge("place_info", END)
    return g.compile()
