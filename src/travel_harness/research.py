"""무엇을 더 찾을지 정하고, 찾은 장소의 근거를 확인한다. 모두 결정론적 코드다."""
import hashlib
import re
from datetime import date, timedelta
from statistics import median
from urllib.parse import parse_qsl, unquote, urlsplit

from . import config, open_data
from .store import DOMAINS, FICTIONAL, SIGHTS, cities, load_research, opening_hours, search_places
from .moves import distance_km
from .wishes import area_sights, is_named, unmet_wishes, wishes_for
from .timetable import MEALS_PER_DAY, meal_slots

MAX_KM_FROM_CENTER = 40
SAME_PLACE_KM = 1  # 이름이 비슷하고 이보다 가까우면 같은 관광지로 본다
HOTELS_WANTED = 3  # 견주어 고를 수 있게 모으는 숙소 수


def shortage(constraints: dict) -> dict:
    """일정에 꼭 필요한 장소가 모자란 영역. {영역: {need, have}}. 식당은 여행 중 하루라도 여는 곳만 센다."""
    city, days = constraints["destination"], constraints["days"]
    first, opening = date.fromisoformat(constraints["start_date"]), opening_hours()
    weekdays = {(first + timedelta(days=d)).weekday() for d in range(days)}
    food = [p for p in search_places(city, "restaurants") if weekdays - set(opening[p["id"]]["closed_weekdays"])]
    have = {"attractions": len(search_places(city, "attractions")), "restaurants": len(food),
            "hotels": len(search_places(city, "hotels"))}
    need = {"attractions": 1, "restaurants": sum(len(meal_slots(constraints, d)) for d in range(1, days + 1)),
            "hotels": 1 if days > 1 else 0}
    return {d: {"need": need[d], "have": have[d]} for d in need if have[d] < need[d]}


def research_plan(constraints: dict, again: bool = False) -> list[dict]:
    """저장된 데이터로 부족한 영역과, 데이터에 없는 지정 장소를 조사 작업으로 만든다.
    again: 이번 요청에서 이미 조사했다. 꼭 필요한데 모자란 영역만 다시 찾는다."""
    city, days = constraints["destination"], constraints["days"]
    if city in FICTIONAL:
        return []
    asked, short = load_research(city).get("asked", {}), shortage(constraints)
    wanted = {"attractions": min(2 * days + 2, 12), "restaurants": min(2 * days + 2, 12),
              "activities": 2, **({"hotels": HOTELS_WANTED} if days > 1 else {})}
    jobs, names = [], set()
    for domain in DOMAINS:
        names |= {p["name"] for p in search_places(city, domain)}
    for domain, count in wanted.items():
        saved = [p["name"] for p in search_places(city, domain)]
        # 예전에 조사했더라도 확인된 곳이 모자라면 다시 찾는다
        if domain in short or (not again and len(saved) < count and asked.get(domain, 0) < count):
            jobs.append({"domain": domain, "count": max(count - len(saved), 2), "target": count, "names": [],
                         "exclude": saved})
    # 원하는 것에 맞는 곳이 저장돼 있지 않으면 그것부터 찾는다
    stored = [p for d in DOMAINS for p in search_places(city, d)]
    missing = [] if again else unmet_wishes(stored, constraints)
    for domain in ("activities", "restaurants", *(["hotels"] if days > 1 else [])):
        if wishes := [w for w in wishes_for(domain, constraints) if w in missing]:
            job = next((j for j in jobs if j["domain"] == domain), None)
            if not job:
                job = {"domain": domain, "count": 0, "target": asked.get(domain, 0), "names": [],
                       "exclude": [p["name"] for p in stored if p["domain"] == domain]}
                jobs.append(job)
            job.update(wishes=wishes, count=max(job["count"], 2 * len(wishes)))
    # 웹 검색을 쓰고 음식을 맡겼으면 평점으로 고르므로, 평점이 확인된 식당이 모자라면 한 번 찾는다
    need = days * MEALS_PER_DAY
    rated = sum(bool(p.get("rating")) for p in stored if p["domain"] == "restaurants")
    if config.WEB_SEARCH_ON and not again and constraints["destination"] not in FICTIONAL and constraints.get("want_to_eat") == [] and rated < need and asked.get("ratings", 0) < need:
        job = next((j for j in jobs if j["domain"] == "restaurants"), None)
        if not job:
            job = {"domain": "restaurants", "count": 0, "target": asked.get("restaurants", 0), "names": [],
                   "exclude": [p["name"] for p in stored if p["domain"] == "restaurants"]}
            jobs.append(job)
        job.update(rated=need, count=max(job["count"], need - rated))
    unknown = [w for w in constraints.get("must_visit", [])
               if not any(is_named(n, w) for n in names)]
    # 가고 싶다고 한 동네에 아는 곳이 거의 없으면 그 동네에서 찾는다
    bare = [] if again else [a for a in constraints.get("areas", []) if len(area_sights(stored, a)) < 2]
    if bare:
        job = next((j for j in jobs if j["domain"] == "attractions"), None)
        if not job:
            job = {"domain": "attractions", "count": 0, "target": asked.get("attractions", 0), "names": [],
                   "exclude": [p["name"] for p in stored if p["domain"] == "attractions"]}
            jobs.append(job)
        job["areas"] = bare
    if unknown and not again:
        jobs.append({"domain": "must_visit", "count": len(unknown), "target": len(unknown), "names": unknown, "exclude": []})
    return jobs


def _url_key(url: str) -> tuple:
    parts = urlsplit(url.strip())
    # 아주 긴 값(목록 위치를 담은 암호문 등)은 모델이 뒤쪽을 잘못 옮기곤 해서 앞부분만 견준다
    query = tuple(sorted((k, v[:40]) for k, v in parse_qsl(parts.query) if not k.startswith("utm_")))
    path = re.sub(r"(;|%3B)jsessionid.*", "", parts.path, flags=re.I)  # 방문할 때마다 달라지는 세션 번호
    return parts.netloc.lower().removeprefix("www."), unquote(path).rstrip("/"), query  # 한글 주소는 그대로 적기도 하고 %로 바꿔 적기도 한다


def _times(text) -> list[str]:
    return [f"{int(h):02d}:{m}" for h, m in re.findall(r"(?<!\d)(\d{1,2}):([0-5]\d)", text or "") if int(h) <= 29]


def narrow_hours(raw: dict) -> dict:
    """계절·요일별로 시간이 여럿이면 가장 좁은 범위를 쓴다. 자정을 넘기면 그날 안으로 자른다."""
    open_at, closes = max(_times(raw["open"])), _times(raw["close"])
    return {"open": open_at, "close": "23:59" if min(closes) <= open_at or min(closes) >= "24:00" else min(closes),
            "breaks": [t for t in map(_times, raw["breaks"]) if len(t) == 2 and t[0] < t[1]],
            "closed_weekdays": [d for d in raw["closed_weekdays"] if 0 <= d <= 6]}


def _rating(raw: dict, opened: dict) -> dict:
    """실제로 조회한 페이지에서 본 평점만 남긴다."""
    if not 0 < (raw.get("rating") or 0) <= 5 or _url_key(raw.get("rating_url") or "") not in opened:
        return {}
    return {"rating": raw["rating"], "rating_count": raw.get("rating_count"), "rating_url": opened[_url_key(raw["rating_url"])]}


def verify_research(city: str, research: dict) -> dict:
    """조사 결과에서 근거가 확인되는 장소만 남긴다. 버린 장소는 이유를 함께 돌려준다."""
    kept, dropped = [], []
    known = {re.sub(r"\W", "", p["name"]) for d in DOMAINS for p in search_places(city, d)}
    sights = [p for d in SIGHTS for p in search_places(city, d)]

    def same_sight(raw):
        """이름이 조금 다른 같은 곳. 새로운 원하는 것을 채우는 곳이면 따로 둔다."""
        return any((is_named(p["name"], raw["name"]) or is_named(raw["name"], p["name"])) and distance_km(p, raw) < SAME_PLACE_KM
                   and set(raw["matches"]) <= set(p.get("matches", [])) for p in sights)

    for job, result in research.items():
        opened = {_url_key(u): u for u in result["sources"]}
        for raw in result["places"]:
            # '야경 보기'처럼 하고 싶은 것이 체험이 아니라 관광지일 수 있다
            domain = raw["domain"] if job == "must_visit" or {job, raw["domain"]} <= set(SIGHTS) else job
            opens, closes = _times(raw["open"]), _times(raw["close"])
            key, hotel = re.sub(r"\W", "", raw["name"]), domain == "hotels"
            unpriced = raw["price_krw"] is None or raw["price_krw"] < 0
            reason = None
            if raw["permanently_closed"]:
                reason = "폐업"
            elif urlsplit(raw["source_url"]).scheme not in ("http", "https") or _url_key(raw["source_url"]) not in opened:
                reason = "출처가 실제 검색 결과에 없음"
            elif raw["lat"] is None or raw["lon"] is None or not (-90 <= raw["lat"] <= 90 and -180 <= raw["lon"] <= 180):
                reason = "좌표 없음"
            elif (unpriced and domain != "restaurants") or (hotel and not raw["price_krw"]):
                reason = "요금 없음"
            elif not hotel and not (opens and closes):
                reason = "운영시간 없음"
            elif not hotel and not 0 < raw["duration_min"] <= 720:
                reason = "체류 시간이 이상함"
            elif not key or key in known or (domain in SIGHTS and same_sight(raw)):
                reason = "이미 있는 장소"
            if reason:
                dropped.append({"name": raw["name"], "domain": domain, "reason": reason})
                continue
            hours = narrow_hours({**raw, "open": "00:00", "close": "23:59"} if hotel else raw)
            known.add(key)
            if domain in SIGHTS:
                sights.append(raw)
            kept.append({
                "id": "w" + hashlib.sha256(f"{city}/{key}".encode()).hexdigest()[:8],
                "domain": domain, "name": raw["name"], "lat": raw["lat"], "lon": raw["lon"],
                "price_krw": raw["price_krw"], "price_estimated": unpriced, "duration_min": 0 if hotel else raw["duration_min"],
                **({"weekend_price_krw": raw["weekend_price_krw"] or raw["price_krw"],
                    "capacity": max(raw["capacity"] or 2, 1), "stay_kind": raw.get("stay_kind"),
                    "stars": raw["stars"] if raw.get("stars") in range(1, 6) else None} if hotel else {}),
                **_rating(raw, opened),
                "tags": raw["tags"], "matches": raw["matches"], "source_url": raw["source_url"].strip() if raw["source_url"].strip().rstrip("/") in {u.rstrip("/") for u in result["sources"]}
                else opened[_url_key(raw["source_url"])],
                **{k: raw[k] for k in ("summary", "menu", "content_id", "address") if raw.get(k)},
                "location_estimated": raw["location_estimated"], **hours,
            })
    around = kept + [p for d in DOMAINS for p in search_places(city, d)]
    if len(around) >= 3:
        center = {k: median(p[k] for p in around) for k in ("lat", "lon")}
        far = [p for p in kept if distance_km(p, center) > MAX_KM_FROM_CENTER]
        dropped += [{"name": p["name"], "domain": p["domain"], "reason": "다른 장소들과 너무 멂"} for p in far]
        kept = [p for p in kept if p not in far]
    # 가격을 못 찾은 식당은 어림값을 쓰고 표시해 둔다. 확인된 가격이 넉넉하면 그 중간, 아니면 착한가격업소 자료로 어림한다
    prices = [p["price_krw"] for p in [*kept, *search_places(city, "restaurants")]
              if p["domain"] == "restaurants" and not p.get("price_estimated")]
    for p in [p for p in kept if p["price_estimated"]]:
        p["price_krw"] = round(median(prices) / 100) * 100 if len(prices) >= 3 else open_data.meal_price(city, p["tags"])
    return {"kept": kept, "dropped": dropped}


def guess_prices(hotels: list[dict]) -> list[dict]:
    """요금이 없는 숙소의 어림값. 저장된 모든 도시에서 성급이 같은 숙소, 없으면 전체 숙소의 중간 요금이다."""
    known = [p for city in cities() if city not in FICTIONAL for p in search_places(city, "hotels") if not p.get("price_estimated")]
    if not known:
        return []

    def middle(key, stars):
        same = [p[key] for p in known if stars and p.get("stars") == stars]
        return round(median(same or [p[key] for p in known]) / 1000) * 1000
    return [{**h, "price_krw": middle("price_krw", h.get("stars")), "weekend_price_krw": middle("weekend_price_krw", h.get("stars"))} for h in hotels]
