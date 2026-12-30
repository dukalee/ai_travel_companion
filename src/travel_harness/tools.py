"""거리·시간·비용 계산과 제약 검사. 모두 결정론적 코드다."""
import csv
import hashlib
import json
import math
import re
from datetime import date, timedelta
from statistics import median
from urllib.parse import parse_qsl, unquote, urlsplit

from . import config, open_data, roads
from .config import DATA_DIR, RESEARCH_DIR, RESEARCH_TTL_DAYS

DOMAINS = ["attractions", "restaurants", "hotels", "activities"]
SIGHTS = ("attractions", "activities")
FICTIONAL = {"가온시"}  # 테스트용 가상 도시. 웹에서 찾지 않는다
MAX_KM_FROM_CENTER = 40
SAME_PLACE_KM = 1  # 이름이 비슷하고 이보다 가까우면 같은 관광지로 본다
PACE = {"relaxed": 2, "normal": 3, "packed": 4}  # 하루에 가는 관광지와 체험 수
TOP = {"attractions": (3, 2), "activities": (2, 1), "restaurants": (2, 3), "hotels": (0, 3)}  # 플래너에게 넘길 추천 수: 일수 × 앞 + 뒤
HOTELS_WANTED = 3  # 견주어 고를 수 있게 모으는 숙소 수
STAY_KINDS = {"hotel": "호텔", "resort": "리조트", "pension": "펜션", "guesthouse": "게스트하우스", "hanok": "한옥", "camping": "캠핑·카라반"}
STAY_AREA_KM = 5  # 원하는 동네에서 이 안에 있으면 그 지역 숙소로 본다
TAG_WORDS = {"박물관": "museum", "미술관": "museum", "한식": "korean", "양식": "western", "중식": "chinese", "일식": "japanese", "분식": "snack", "카페": "cafe",
             "유적지": "history", "유적": "history", "역사유적": "history", "문화유산": "history", "역사": "history", "온천": "spa", "시장": "market", "전통시장": "market", "공방": "craft"}
CAR_SEATS = 5
LATE_LUNCH = 15 * 60
LONG_IDLE = 180  # 갈 곳 없이 이만큼 비면 아쉬운 일정으로 본다
MEALS_PER_DAY = 2
LUNCH_FROM, DINNER_FROM = 11 * 60 + 30, 17 * 60 + 30
WALK_KM = 1  # 이보다 가까우면 걷는다
LOCAL_KM = 20  # 출발지에서 이보다 가까우면 시내 이동으로 계산한다
MAX_TRANSFER_KM = 600  # 이보다 멀면 직선거리로 어림할 수 없어 왕복 이동을 계산하지 않는다
MIN_VISIT_MIN = 120  # 오가는 시간을 빼고 이만큼도 남지 않으면 당일로 다녀올 수 없다
PICK_WORTH_MIN = 10  # LLM이 추천한 식당이면 이만큼(분)까지는 더 돌아간다


def _rows(name):
    with open(DATA_DIR / name, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def _json(name):
    return json.loads((DATA_DIR / name).read_text(encoding="utf-8"))


def defaults() -> dict:
    return _json("user_preferences.json")


def search_places(city: str, domain: str, preferences=()) -> list[dict]:
    """폐업하지 않은 장소를 선호 태그 일치 순, ID 순으로 반환한다."""
    hotels = domain == "hotels"
    found = []
    for row in _rows("hotels.csv" if hotels else "places.csv"):
        if row["city"] != city or row["status"] != "open":
            continue
        if not hotels and row["domain"] != domain:
            continue
        found.append({
            "id": row["id"], "domain": domain, "name": row["name"],
            "lat": float(row["lat"]), "lon": float(row["lon"]),
            "price_krw": int(row["price_per_night_krw" if hotels else "price_krw"]),
            "duration_min": 0 if hotels else int(row["duration_min"]),
            **({"weekend_price_krw": int(row["weekend_price_krw"] or row["price_per_night_krw"]),
                "capacity": int(row["capacity"]),
                "stay_kind": row["stay_kind"] or None, "stars": int(row["stars"]) if row["stars"] else None} if hotels else {}),
            "tags": row["tags"].split(";"), "source_url": row.get("source_url") or "",
        })
    for place in load_research(city).get("places", []):
        if place["domain"] == domain:
            found.append({k: v for k, v in place.items()
                          if k not in ("open", "close", "breaks", "closed_weekdays")})
    wanted = {w.lower() for w in preferences}
    return sorted(found, key=lambda p: (-len(wanted & set(p["tags"])), p["id"]))


def cities() -> list[str]:
    known = {r["city"] for name in ("places.csv", "hotels.csv") for r in _rows(name)}
    return sorted(known | {saved["city"] for saved in _saved_research() if saved["places"]})


def _saved_research() -> list[dict]:
    """유효 기간이 지나지 않은 조사 결과."""
    oldest = (date.today() - timedelta(days=RESEARCH_TTL_DAYS)).isoformat()
    saved = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(RESEARCH_DIR.glob("*.json"))]
    return [s for s in saved if s["researched_at"] >= oldest]


def load_research(city: str) -> dict:
    return next((s for s in _saved_research() if s["city"] == city), {})


def save_research(city: str, places: list[dict], asked: dict) -> None:
    before = load_research(city)
    merged = {p["id"]: p for p in [*before.get("places", []), *places]}
    record = {"city": city, "researched_at": before.get("researched_at") or date.today().isoformat(),
              "asked": {**before.get("asked", {}), **asked}, "places": list(merged.values())}
    RESEARCH_DIR.mkdir(parents=True, exist_ok=True)
    # 도시 이름은 사용자 입력에서 오므로 파일 이름에는 해시만 쓴다
    path = RESEARCH_DIR / f"{hashlib.sha256(city.encode()).hexdigest()[:16]}.json"
    part = path.with_suffix(".tmp")
    part.write_text(json.dumps(record, ensure_ascii=False, indent=1), encoding="utf-8")
    part.replace(path)


def opening_hours() -> dict:
    hours = _json("hours.json")
    for saved in _saved_research():
        for p in saved["places"]:
            hours[p["id"]] = {k: p[k] for k in ("open", "close", "breaks", "closed_weekdays")}
    return hours


def city_center(city: str) -> dict | None:
    """저장된 장소들의 가운데. 앱이 대화 중에 지도에서 보여 줄 위치다."""
    places = [p for d in DOMAINS for p in search_places(city, d)]
    return {k: median(p[k] for p in places) for k in ("lat", "lon")} if places else None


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
            # 계절·요일별로 시간이 여럿이면 가장 좁은 범위를 쓴다. 자정을 넘기면 그날 안으로 자른다
            open_at = "00:00" if hotel else max(opens)
            close_at = "23:59" if hotel or min(closes) <= open_at or min(closes) >= "24:00" else min(closes)
            breaks = [t for t in map(_times, raw["breaks"]) if len(t) == 2 and t[0] < t[1]]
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
                "location_estimated": raw["location_estimated"], "open": open_at,
                "close": close_at, "breaks": breaks,
                "closed_weekdays": [d for d in raw["closed_weekdays"] if 0 <= d <= 6],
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


def canonical_city(name: str) -> str:
    """'이천시'나 '이천 테르메덴'처럼 써도 데이터의 도시 이름으로 맞춘다."""
    compact = name.replace(" ", "")
    for city in cities():
        if city in compact or (len(compact) >= 2 and compact in city):
            return city
    return name


def is_named(place_name: str, wanted: str) -> bool:
    a, b = place_name.replace(" ", ""), wanted.replace(" ", "")
    # '해운대 해변열차'는 '해운대블루라인파크 해변열차'이기도 하다: 낱말이 모두 들어 있으면 같은 이름으로 본다
    words = wanted.split()
    return bool(b) and (b in a or a in b or (len(words) > 1 and all(w in a for w in words)))


def wishes_for(domain: str, constraints: dict) -> list[str]:
    if domain == "hotels":
        return stay_unmet({}, constraints)
    return constraints.get("want_to_eat" if domain == "restaurants" else "want_to_do") or []


def kind_of(place: dict) -> str | None:
    """숙소 종류. 예전에 조사해 적혀 있지 않은 곳은 이름으로 안다."""
    names = {"리조트": "resort", "펜션": "pension", "게스트하우스": "guesthouse", "한옥": "hanok", "카라반": "camping", "글램핑": "camping", "호텔": "hotel", "Hotel": "hotel"}
    if place.get("stay_kind") or place.get("domain") != "hotels":
        return place.get("stay_kind")
    return next((k for word, k in names.items() if word in place["name"]), None)


def fulfils(place: dict, wish: str) -> bool:
    """조사 때 확인했거나(matches) 이름에 들어 있으면 원하는 것에 맞는 곳이다. 한 글자는 이름으로 판단하지 않는다."""
    word = wish.replace(" ", "")
    said = [m.replace(" ", "") for m in place.get("matches", [])]
    if TAG_WORDS.get(word) in place.get("tags", []) or word == STAY_KINDS.get(kind_of(place)):
        return True
    return word in said or (len(word) > 1 and any(word in text for text in (*said, place["name"].replace(" ", ""))))


def stay_unmet(place: dict, constraints: dict) -> list[str]:
    """숙소에 바라는 것 중 이 숙소에서 확인되지 않은 것. 빈 dict를 주면 바라는 것 전부다."""
    c, out = constraints, []
    kind, stars, near = c.get("stay_kind"), c.get("stay_min_stars"), c.get("stay_near")
    if kind and kind_of(place) not in ({"hotel", "resort"} if kind == "hotel" else {kind}):
        out.append(STAY_KINDS[kind])
    if stars and (place.get("stars") or 0) < stars:
        out.append(f"{stars}성급 이상")
    if near and not (place and (near["name"].replace(" ", "") in place["name"].replace(" ", "")
                                or near.get("lat") is not None and distance_km(place, near) <= STAY_AREA_KM)):
        out.append(f'{near["name"]} 근처 숙소')
    return out + [w for w in c.get("want_to_stay") or [] if not place or not fulfils(place, w)]


def unmet_wishes(places: list[dict], constraints: dict) -> list[str]:
    missed = [w for kind in (SIGHTS[0], "restaurants") for w in wishes_for(kind, constraints)
              if not any(p["domain"] != "hotels" and w in wishes_for(p["domain"], constraints) and fulfils(p, w) for p in places)]
    if constraints.get("days", 1) > 1:  # 숙소는 한 곳이 모두 갖춰야 한다
        missed += min((stay_unmet(p, constraints) for p in places if p["domain"] == "hotels"), key=len, default=stay_unmet({}, constraints))
    return missed


def wish_picks(places: list[dict], constraints: dict) -> set[str]:
    """원하는 것마다, 순위가 가장 높은 맞는 장소 하나의 ID. 같은 음식만 이어지지 않게 하나씩만 고른다."""
    first = {}
    for p in places:
        for w in wishes_for(p["domain"], constraints) if p["domain"] != "hotels" else ():
            if fulfils(p, w):
                first.setdefault((p["domain"] == "restaurants", w), p["id"])
    return set(first.values())


def must_have(name: str, constraints: dict) -> bool:
    return any(is_named(name, w) for w in constraints.get("must_visit", []))


def must_ids(places: list[dict], constraints: dict) -> set[str]:
    """꼭 갈 곳으로 지킬 장소의 ID. '해운대'처럼 여러 곳에 맞는 이름이면 종류마다 순위가 가장 높은 한 곳만 지킨다."""
    first = {}
    for p in places:
        for w in constraints.get("must_visit", []):
            if is_named(p["name"], w):
                first.setdefault((w, "sights" if p["domain"] in SIGHTS else p["domain"]), p["id"])
    return set(first.values())


def distance_km(a: dict, b: dict) -> float:
    lat1, lon1, lat2, lon2 = map(math.radians, (a["lat"], a["lon"], b["lat"], b["lon"]))
    h = (math.sin((lat2 - lat1) / 2) ** 2
         + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2)
    return 6371 * 2 * math.asin(math.sqrt(h))


def by_car(constraints: dict) -> bool:
    return constraints.get("transport") == "car"


def cars(constraints: dict) -> int:
    return math.ceil(constraints["party_size"] / CAR_SEATS)


def _move(km: float, car: bool, road: tuple[float, float] | None = None) -> tuple[int, int]:
    """시내 이동 (분, 비용). 비용은 대중교통이면 1인, 차면 한 대 값이다. 1km 이하는 걷는다.
    km는 직선거리이고, 도로 (km, 분)을 알면 그것으로 계산한다."""
    if km <= WALK_KM:
        return math.ceil(km * 15), 0
    if road and car:  # 도로에서 걸리는 시간에 세우는 5분을 더한다. 기름값은 1km마다 130원
        return math.ceil(5 + road[1]), round(road[0] * 1.3) * 100
    if road:
        return math.ceil(10 + road[0] * 2.2), 1500
    if car:  # 세우는 데 5분, 1km마다 2.2분과 기름값 180원
        return math.ceil(5 + km * 2.2), round(km * 1.8) * 100
    return math.ceil(10 + km * 3), 1500


def travel(a: dict, b: dict, car: bool = False) -> tuple[int, int]:
    return _move(distance_km(a, b), car, roads.between(a, b))


def sights_per_day(constraints: dict) -> int:
    return PACE[constraints.get("pace") or "normal"]


def transfer_by(name: str, km: float, transport: str | None, road: tuple[float, float] | None = None) -> dict:
    """직선으로 km 떨어진 곳까지 편도 {name, minutes, fare, km, road}. 도로 (km, 분)을 알면 그것으로 어림한다. fare는 대중교통이면 1인, 차면 한 대 값이다."""
    car = transport == "car"
    if km <= LOCAL_KM:
        minutes, fare = _move(km, car, road)
    elif road and car:  # 도로에서 걸리는 시간에 타고 내리는 20분, 1km마다 기름값·통행료 200원
        minutes, fare = math.ceil(20 + road[1]), round(road[0] * 2) * 100
    elif road:
        minutes, fare = math.ceil(60 + road[0] * 0.46), round(road[0] * 1.3) * 100
    elif car:  # 타고 내리는 20분에, 1km마다 1분과 기름값·통행료 260원
        minutes, fare = math.ceil(20 + km), round(km * 2.6) * 100
    else:  # 역까지 가고 기다리는 1시간에, 1km마다 0.6분과 170원
        minutes, fare = math.ceil(60 + km * 0.6), round(km * 1.7) * 100
    return {"name": name, "minutes": minutes, "fare": fare, "km": round(km, 1), "road": road and [round(n, 1) for n in road]}


def reachable(city: str, origin: dict | None, center: dict | None) -> bool:
    """오가는 이동을 계산할 수 있는지. 위치를 모르거나 너무 멀면 계산하지 않는다."""
    return bool(origin and center) and city not in FICTIONAL and distance_km(origin, center) <= MAX_TRANSFER_KM


def transfer(city: str, origin: dict | None, center: dict | None, transport: str | None = None) -> dict | None:
    """출발지에서 여행지까지 오가는 이동. 계산할 수 없으면 None."""
    if not reachable(city, origin, center):
        return None
    return transfer_by(origin.get("name", "내 위치"), distance_km(origin, center), transport, roads.between(origin, center))


def transfer_cost(constraints: dict) -> int:
    """일행 전체의 왕복 교통비."""
    way = constraints.get("transfer")
    return way["fare"] * 2 * (cars(constraints) if by_car(constraints) else constraints["party_size"]) if way else 0


def day_window(constraints: dict, day: int) -> tuple[int, int]:
    """여행지에서 쓸 수 있는 시간(분). 첫날은 start_time에 나서고 마지막 날은 end_time까지 돌아온다."""
    away = (constraints.get("transfer") or {"minutes": 0})["minutes"]
    return (_minutes(constraints["start_time"]) + (away if day == 1 else 0),
            _minutes(constraints["end_time"]) - (away if day == constraints["days"] else 0))


def meal_slots(constraints: dict, day: int) -> tuple[int, ...]:
    """그날 여행지에서 먹을 끼니. 오가는 동안 지나가는 끼니는 넣지 않는다."""
    start, end = day_window(constraints, day)
    moving = constraints.get("transfer") and day in (1, constraints["days"])
    lunch = not moving or (start <= LUNCH_FROM + 120 and end >= LUNCH_FROM + 60)
    dinner = end >= DINNER_FROM + 60 and (not moving or start <= DINNER_FROM + 90)
    return (*([LUNCH_FROM] if lunch else []), *([DINNER_FROM] if dinner else []))


def group_poi(places: list[dict], days: int) -> list[list[dict]]:
    """K-Means. 초기 중심은 가장 먼 점 순서로 골라 결과가 항상 같다."""
    points = sorted(places, key=lambda p: p["id"])
    if not points:
        return [[] for _ in range(days)]
    centers = [points[0]]
    while len(centers) < min(days, len(points)):
        centers.append(max(points, key=lambda p: min(distance_km(p, c) for c in centers)))
    groups = []
    for _ in range(20):
        groups = [[] for _ in centers]
        for p in points:
            groups[min(range(len(centers)), key=lambda i: distance_km(p, centers[i]))].append(p)
        moved = [
            {"lat": sum(p["lat"] for p in g) / len(g), "lon": sum(p["lon"] for p in g) / len(g)}
            if g else centers[i]
            for i, g in enumerate(groups)
        ]
        if moved == centers:
            break
        centers = moved
    return groups + [[] for _ in range(days - len(groups))]


def _minutes(hhmm: str) -> int:
    h, m = hhmm.split(":")
    return int(h) * 60 + int(m)


def _hhmm(minutes: int) -> str:
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def _nearest_order(places, origin):
    left, order = list(places), []
    while left:
        here = order[-1] if order else origin
        nxt = min(left, key=lambda p: (distance_km(here, p) if here else 0, p["id"]))
        left.remove(nxt)
        order.append(nxt)
    return order


def schedule(pool: list[dict], constraints: dict, excluded: list[str]) -> list[dict]:
    """pool의 순서를 우선순위로 보고 일자별 동선과 시간표를 만든다."""
    usable = [p for p in pool if p["id"] not in set(excluded)]
    meals = [p["id"] for p in usable if p["domain"] == "restaurants"]
    preferred = set(meals[: constraints["days"] * MEALS_PER_DAY])
    by_id = {p["id"]: p for p in usable}

    def unmet(ids):
        return unmet_wishes([by_id[i] for i in ids], constraints)

    def worse(items):
        eaten = [i["place_id"] for i in items if i["domain"] == "restaurants"]
        return -len(eaten), len(unmet([i["place_id"] for i in items])), sum(i["travel_min"] for i in items) - PICK_WORTH_MIN * len(preferred & set(eaten))

    # 점심에 저녁 식당을 아끼는 방식과 아끼지 않는 방식 중, 끼니를 더 채우고 덜 돌아가는 쪽
    best = min((_plan(usable, constraints, preferred, keep, {}) for keep in (False, True)), key=worse)
    slots = [(day, slot) for day in range(1, constraints["days"] + 1)
             for slot in meal_slots(constraints, day)]
    fixed = {}
    while -worse(best)[0] < min(len(slots), len(meals)):
        # 끼니가 모자라면, 쓰지 않은 식당을 어느 날 점심이나 저녁에 먼저 넣어 보고 다시 짠다
        used = {i["place_id"] for i in best}
        trials = [{**fixed, slot: m} for slot in slots if slot not in fixed for m in meals if m not in used]
        plans = [(_plan(usable, constraints, preferred, keep, t), t) for t in trials for keep in (False, True)]
        found, tried = min(plans, key=lambda x: worse(x[0]), default=(best, fixed))
        if worse(found)[0] >= worse(best)[0]:
            break
        best, fixed = found, tried
    for wish in wishes_for("restaurants", constraints):
        # 먹고 싶은 것이 빠졌으면, 조금 돌아가더라도 그 식당을 어느 끼니에 넣는다
        if wish in unmet([i["place_id"] for i in best]):
            serving = [m for m in meals if fulfils(by_id[m], wish)][:3]
            trials = [{**fixed, slot: m} for slot in slots if slot not in fixed for m in serving]
            plans = [(_plan(usable, constraints, preferred, keep, t), t) for t in trials for keep in (False, True)]
            found, tried = min(plans, key=lambda x: worse(x[0]), default=(best, fixed))
            if worse(found) < worse(best):
                best, fixed = found, tried
    return best


def _plan(usable: list[dict], constraints: dict, preferred: set, keep_dinner: bool, fixed: dict,
          groups: list[list[dict]] | None = None) -> list[dict]:
    """fixed: {(일차, 점심·저녁 시각): 그때 갈 식당 ID}
    groups: 날마다 갈 곳을 순서대로 정해 둔 것. 완성된 일정을 고칠 때 쓴다. 없으면 가까운 곳끼리 묶는다"""
    days, party, car = constraints["days"], constraints["party_size"], by_car(constraints)
    heads = cars(constraints) if car else party  # 이동 비용을 곱할 수
    inside = constraints.get("inside_meals", [])  # 관광지나 체험 장소 안에서 먹기로 한 끼니
    prices = [p["price_krw"] for p in usable if p["domain"] == "restaurants"]
    snack = round(median(prices) / 100) * 100 if prices else 0
    # 관광과 체험을 번갈아 채우고, 꼭 갈 곳을 맨 앞에 둔다
    lanes = [[p for p in usable if p["domain"] == d] for d in SIGHTS]
    mixed = [lane[i] for i in range(max(map(len, lanes))) for lane in lanes if i < len(lane)]
    wished, musts = wish_picks(mixed, constraints), must_ids(usable, constraints)
    mixed.sort(key=lambda p: (p["id"] not in musts, p["id"] not in wished))
    sights = mixed[: days * sights_per_day(constraints)]
    meals = [p for p in usable if p["domain"] == "restaurants"]
    usable = sorted(usable, key=lambda p: p["id"] not in musts)
    hotel = next((p for p in usable if p["domain"] == "hotels"), None) if days > 1 else None
    opening = opening_hours()
    first_day = date.fromisoformat(constraints["start_date"])
    items = []

    for index, group in enumerate(group_poi(sights, days) if groups is None else groups):
        day, today = index + 1, (first_day + timedelta(days=index)).isoformat()
        (clock, leave), here = day_window(constraints, day), hotel if day > 1 else None  # 첫날은 출발지에서 첫 장소로 바로 간다
        here_ids = {p["id"] for p in group}
        slots = [s for s in meal_slots(constraints, day) if not any(m["slot"] == s and m["place_id"] in here_ids for m in inside)]
        dinner_wanted, lunch_done = DINNER_FROM in slots, LUNCH_FROM not in slots
        hurried = constraints.get("transfer") and day in (1, days)

        def visit(place, not_before=0):
            nonlocal clock, here
            minutes, fare = travel(here, place, car) if here else (0, 0)
            eaten = sum(m["place_id"] == place["id"] for m in inside)
            opens = _minutes(opening[place["id"]]["open"])
            start = max(clock + minutes, opens, not_before)
            end = start + place["duration_min"]
            items.append({
                "day": day, "date": today, "place_id": place["id"], "name": place["name"],
                "domain": place["domain"], "start": _hhmm(start), "end": _hhmm(end),
                "lat": place["lat"], "lon": place["lon"],
                "cost": (place["price_krw"] + snack * eaten) * party, "travel_min": minutes,
                "travel_cost": fare * heads, "source_url": place.get("source_url", ""),
                "location_estimated": place.get("location_estimated", False),
                "price_estimated": place.get("price_estimated", False) or eaten > 0,
                **({"meals_inside": eaten} if eaten else {}),
                **({"price_unknown": True} if place.get("price_unknown") else {}),
                **{k: place[k] for k in ("rating", "rating_count", "rating_url") if place.get(k)},
            })
            clock, here = end, place

        def take_meal(not_before, then=None):
            """그 시각에 영업 중인 식당 중 다음 장소(then)까지 가장 덜 돌아가는 곳."""
            anchor = here or (group[0] if group else None)

            def is_open(p):
                rule = opening[p["id"]]
                arrive = clock + (travel(here, p, car)[0] if here else 0)
                start = max(arrive, _minutes(rule["open"]), not_before)
                if party < rule.get("min_party", 1) or _in_break(rule, start, start + p["duration_min"]):
                    return False
                return (date.fromisoformat(today).weekday() not in rule["closed_weekdays"]
                        and start + p["duration_min"] <= _minutes(rule["close"]))

            now = fixed.get((day, not_before))
            # 일정을 고칠 때는 다른 끼니에 정해 둔 식당을 먼저 써 버리지 않는다
            kept = set() if groups is None else set(fixed.values()) - {now}
            available = [p for p in meals if p["id"] not in kept and is_open(p)]
            if not available:
                return None

            def serves_dinner(p):
                return _minutes(opening[p["id"]]["close"]) >= DINNER_FROM + p["duration_min"]

            def extra_minutes(p):
                return ((travel(anchor, p, car)[0] if anchor else 0) + (travel(p, then, car)[0] if then else 0)
                        + (0 if p["id"] in preferred else PICK_WORTH_MIN))

            best = min(available, key=lambda p: (
                p["id"] != now, keep_dinner and not_before < DINNER_FROM and serves_dinner(p), extra_minutes(p),
                distance_km(anchor, p) if anchor else 0, p["id"]))
            meals.remove(best)
            return best

        def fits(place):
            """그날 열려 있고, 남은 끼니를 먹을 시간을 남기고 끝낼 수 있는가."""
            rule = opening[place["id"]]
            arrive = clock + (travel(here, place, car)[0] if here else 0)
            end = max(arrive, _minutes(rule["open"])) + place["duration_min"]
            latest = leave - (90 if dinner_wanted else 0) - (90 if hurried and not lunch_done else 0)
            return (date.fromisoformat(today).weekday() not in rule["closed_weekdays"]
                    and end <= min(_minutes(rule["close"]), latest))

        for place in _nearest_order(group, hotel) if groups is None else group:
            if place["id"] not in musts and not fits(place):
                continue
            if not lunch_done and clock >= LUNCH_FROM:
                if meal := take_meal(LUNCH_FROM, place):
                    visit(meal)
                lunch_done = True
            visit(place)
        if not lunch_done and (meal := take_meal(LUNCH_FROM)):
            visit(meal, LUNCH_FROM)
        if dinner_wanted and (meal := take_meal(DINNER_FROM, hotel if day < days else None)):
            visit(meal, DINNER_FROM)
        if hotel and day < days:
            minutes, fare = travel(here, hotel, car) if here else (0, 0)
            arrive = _hhmm(clock + minutes)
            items.append({
                "day": day, "date": today, "place_id": hotel["id"], "name": hotel["name"],
                "domain": "hotels", "start": arrive, "end": arrive,
                "lat": hotel["lat"], "lon": hotel["lon"],
                "cost": night_cost(hotel, today, party), "travel_min": minutes,
                "travel_cost": fare * heads, "source_url": hotel.get("source_url", ""),
                "location_estimated": hotel.get("location_estimated", False), "price_estimated": hotel.get("price_estimated", False),
                **{k: hotel[k] for k in ("stars", "rating", "rating_count", "rating_url") if hotel.get(k)},
            })
    return items


def night_cost(hotel: dict, day: str, party: int) -> int:
    """일행 전체의 하룻밤 값. 금요일과 토요일은 주말 요금이다."""
    weekend = date.fromisoformat(day).weekday() in (4, 5)
    return hotel["weekend_price_krw" if weekend else "price_krw"] * math.ceil(party / hotel["capacity"])


def _in_break(rule: dict, start: int, end: int) -> bool:
    return any(start < _minutes(b) and end > _minutes(a) for a, b in rule.get("breaks", []))


def odd_meals(items: list[dict]) -> list[dict]:
    """영업시간에는 맞지만 먹기 이상한 끼니: 오후 3시가 넘은 점심, 앞 끼니와 두 시간 반도 떨어지지 않은 저녁."""
    found = []
    for day in sorted({i["day"] for i in items}):
        meals = [i for i in items if i["day"] == day and i["domain"] == "restaurants"]
        if len(meals) > 1 and _minutes(meals[0]["start"]) > LATE_LUNCH:
            found.append({**meals[0], "why": f'{day}일차 점심이 {meals[0]["start"]}로 너무 늦습니다'})
        elif len(meals) > 1 and _minutes(meals[1]["start"]) - _minutes(meals[0]["end"]) < 150:
            found.append({**meals[1], "why": f"{day}일차 점심과 저녁이 너무 붙어 있습니다"})
    return found


def idle_times(items: list[dict]) -> list[dict]:
    """아무 데도 가지 않고 오래 비는 시간."""
    found = []
    for a, b in zip(items, items[1:]):
        if a["day"] == b["day"] and _minutes(b["start"]) - b["travel_min"] - _minutes(a["end"]) > LONG_IDLE:
            found.append({**b, "why": f'{a["day"]}일차 {a["end"]}부터 {b["start"]}까지 할 일 없이 비어 있습니다'})
    return found


def sum_cost(items: list[dict]) -> int:
    """여행지에서 쓰는 돈."""
    return sum(i["cost"] + i["travel_cost"] for i in items)


def trip_cost(items: list[dict], constraints: dict) -> int:
    """여행 전체 비용. 여행지에서 쓰는 돈에 왕복 교통비를 더한다."""
    return sum_cost(items) + transfer_cost(constraints)


def validate_hours(items: list[dict]) -> list[dict]:
    opening, found = opening_hours(), []
    for item in items:
        if item["domain"] == "hotels":
            continue
        rule = opening[item["place_id"]]
        if date.fromisoformat(item["date"]).weekday() in rule["closed_weekdays"]:
            detail = f'{item["date"]} 휴무'
        elif item["start"] < rule["open"] or item["end"] > rule["close"]:
            detail = f'운영시간 {rule["open"]}-{rule["close"]} 밖'
        elif _in_break(rule, _minutes(item["start"]), _minutes(item["end"])):
            detail = "브레이크타임과 겹침"
        else:
            continue
        found.append({"type": "hours", "place_id": item["place_id"], "detail": detail})
    return found


def validate_plan(items: list[dict], constraints: dict) -> list[dict]:
    start, leave = day_window(constraints, 1)
    if constraints.get("transfer") and constraints["days"] == 1 and leave - start < MIN_VISIT_MIN:
        return [{"type": "transfer", "place_id": None,
                 "detail": f'오가는 데만 약 {2 * constraints["transfer"]["minutes"]}분이 걸려 당일로 다녀올 수 없습니다'}]
    if not any(i["domain"] in SIGHTS for i in items):
        return [{"type": "empty", "place_id": None, "detail": "방문할 수 있는 장소가 없습니다"}]
    found = validate_hours(items)
    for previous, item in zip(items, items[1:]):
        if previous["day"] == item["day"] and item["start"] < previous["end"]:
            found.append({"type": "overlap", "place_id": item["place_id"], "detail": "시간 겹침"})
    for wanted in constraints.get("must_visit", []):
        if not any(is_named(i["name"], wanted) for i in items):
            found.append({"type": "must", "place_id": None,
                          "detail": f"'{wanted}'을(를) 일정에 넣지 못했습니다"})
    nights = sum(i["domain"] == "hotels" for i in items)
    if nights < constraints["days"] - 1:
        found.append({"type": "lodging", "place_id": None, "detail": "묵을 숙소를 찾지 못했습니다"})
    for day in range(1, constraints["days"] + 1):
        meals = sum(i["domain"] == "restaurants" or i.get("meals_inside", 0) for i in items if i["day"] == day)
        if meals < len(meal_slots(constraints, day)):
            found.append({"type": "meal", "place_id": None,
                          "detail": f"{day}일차에 식사할 곳이 부족합니다"})
    for item in items:
        leave = _hhmm(max(0, day_window(constraints, item["day"])[1]))
        if item["domain"] != "hotels" and item["end"] > leave:
            found.append({"type": "time", "place_id": item["place_id"],
                          "detail": f'{item["day"]}일차가 {leave}를 넘김'})
    total, moving = trip_cost(items, constraints), transfer_cost(constraints)
    if total > constraints["budget_krw"]:
        found.append({"type": "budget", "place_id": None,
                      "detail": f'예상 {total:,}원 > 예산 {constraints["budget_krw"]:,}원'
                                + (f" (왕복 교통비 {moving:,}원 포함)" if moving else "")})
    return found


def exclusions(violations, items, pool, constraints, excluded) -> list[str]:
    """재계획 결과가 달라지도록 위반 원인 장소를 제외 목록에 더한다."""
    out, musts = set(excluded), must_ids(pool, constraints)
    for v in violations:
        if not v["place_id"]:
            continue
        item = next((i for i in items if i["place_id"] == v["place_id"]), None)
        if item and item["place_id"] in musts:
            # 꼭 갈 곳은 두고, 같은 날의 다른 방문지를 뺀다
            others = [i["place_id"] for i in items if i["day"] == item["day"]
                      and i["domain"] in SIGHTS and i["place_id"] not in musts]
            out.update(others[-1:])
        else:
            out.add(v["place_id"])
    if not any(v["type"] == "budget" for v in violations):
        return sorted(out)
    by_id = {p["id"]: p for p in pool}

    def stays_and_meals(items):
        return tuple(sum(i["domain"] == d for i in items) for d in ("restaurants", "hotels"))

    # 하나씩 빼고 다시 계산해, 예산 안에 들어올 때까지 반복한다
    planned = schedule(pool, constraints, sorted(out))
    wished = wish_picks(pool, constraints)  # 사용자가 원한 곳은 다른 곳을 다 빼 본 뒤에 뺀다
    while trip_cost(planned, constraints) > constraints["budget_krw"]:
        paid = sorted({i["place_id"] for i in planned if by_id[i["place_id"]]["price_krw"]},
                      key=lambda i: (i in wished, -by_id[i]["price_krw"], i))
        for place_id in paid:
            # 빈자리에 더 비싼 예비가 들어오지 않도록 같은 종류의 비싼 예비도 함께 뺀다
            place = by_id[place_id]
            kind = SIGHTS if place["domain"] in SIGHTS else (place["domain"],)
            used = {i["place_id"] for i in planned}
            dropped = {place_id} | {p["id"] for p in pool if p["domain"] in kind
                                    and p["id"] not in used and p["price_krw"] >= place["price_krw"]}
            trial = schedule(pool, constraints, sorted(out | dropped))
            # 끼니와 숙박을 줄여서 예산을 맞추지 않는다
            kept = all(a >= b for a, b in zip(stays_and_meals(trial), stays_and_meals(planned)))
            kept = kept and not musts & dropped
            if kept and sum_cost(trial) < sum_cost(planned):
                out |= dropped
                planned = trial
                break
        else:
            break
    return sorted(out)
