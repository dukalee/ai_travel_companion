"""거리·시간·비용 계산과 제약 검사. 모두 결정론적 코드다."""
import csv
import hashlib
import json
import math
import re
from datetime import date, timedelta
from statistics import median
from urllib.parse import parse_qsl, urlsplit

from .config import DATA_DIR, RESEARCH_DIR, RESEARCH_TTL_DAYS

DOMAINS = ["attractions", "restaurants", "hotels", "activities"]
SIGHTS = ("attractions", "activities")
FICTIONAL = {"가온시"}  # 테스트용 가상 도시. 웹에서 찾지 않는다
MAX_KM_FROM_CENTER = 40
SAME_PLACE_KM = 1  # 이름이 비슷하고 이보다 가까우면 같은 관광지로 본다
SIGHTS_PER_DAY = 3
MEALS_PER_DAY = 2
LUNCH_FROM, DINNER_FROM = 11 * 60 + 30, 17 * 60 + 30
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
                "capacity": int(row["capacity"])} if hotels else {}),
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
    need = {"attractions": 1, "restaurants": days * (MEALS_PER_DAY if _wants_dinner(constraints) else 1),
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
              "activities": 2, **({"hotels": 2} if days > 1 else {})}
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
    for domain in ("activities", "restaurants"):
        if wishes := [w for w in wishes_for(domain, constraints) if w in missing]:
            job = next((j for j in jobs if j["domain"] == domain), None)
            if not job:
                job = {"domain": domain, "count": 0, "target": asked.get(domain, 0), "names": [],
                       "exclude": [p["name"] for p in stored if p["domain"] == domain]}
                jobs.append(job)
            job.update(wishes=wishes, count=max(job["count"], 2 * len(wishes)))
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
    return parts.netloc.lower().removeprefix("www."), path.rstrip("/"), query


def _times(text) -> list[str]:
    return [f"{int(h):02d}:{m}" for h, m in re.findall(r"(?<!\d)(\d{1,2}):([0-5]\d)", text or "") if int(h) <= 29]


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
                    "capacity": max(raw["capacity"] or 2, 1)} if hotel else {}),
                "tags": raw["tags"], "matches": raw["matches"], "source_url": raw["source_url"].strip() if raw["source_url"].strip().rstrip("/") in {u.rstrip("/") for u in result["sources"]}
                else opened[_url_key(raw["source_url"])],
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
    # 가격을 못 찾은 식당은 같은 도시 식당들의 중간 가격으로 추정하고 표시해 둔다. 견줄 가격이 없으면 버린다
    prices = [p["price_krw"] for p in [*kept, *search_places(city, "restaurants")]
              if p["domain"] == "restaurants" and not p.get("price_estimated")]
    for p in [p for p in kept if p["price_estimated"]]:
        if prices:
            p["price_krw"] = round(median(prices) / 100) * 100
        else:
            kept.remove(p)
            dropped.append({"name": p["name"], "domain": p["domain"], "reason": "요금 없음"})
    return {"kept": kept, "dropped": dropped}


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
    key = "want_to_eat" if domain == "restaurants" else "want_to_do" if domain in SIGHTS else None
    return constraints.get(key) or []


def fulfils(place: dict, wish: str) -> bool:
    """조사 때 확인했거나(matches) 이름에 들어 있으면 원하는 것에 맞는 곳이다. 한 글자는 이름으로 판단하지 않는다."""
    word = wish.replace(" ", "")
    said = [m.replace(" ", "") for m in place.get("matches", [])]
    return word in said or (len(word) > 1 and any(word in text for text in (*said, place["name"].replace(" ", ""))))


def unmet_wishes(places: list[dict], constraints: dict) -> list[str]:
    return [w for kind in (SIGHTS[0], "restaurants") for w in wishes_for(kind, constraints)
            if not any(w in wishes_for(p["domain"], constraints) and fulfils(p, w) for p in places)]


def wish_picks(places: list[dict], constraints: dict) -> set[str]:
    """원하는 것마다, 순위가 가장 높은 맞는 장소 하나의 ID. 같은 음식만 이어지지 않게 하나씩만 고른다."""
    first = {}
    for p in places:
        for w in wishes_for(p["domain"], constraints):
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


def travel(a: dict, b: dict) -> tuple[int, int]:
    """(분, 1인 비용). 1km 이하는 걷고, 그 밖에는 대중교통."""
    km = distance_km(a, b)
    if km <= 1:
        return math.ceil(km * 15), 0
    return math.ceil(10 + km * 3), 1500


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
             for slot in ((LUNCH_FROM, DINNER_FROM) if _wants_dinner(constraints) else (LUNCH_FROM,))]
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
    days, party = constraints["days"], constraints["party_size"]
    # 관광과 체험을 번갈아 채우고, 꼭 갈 곳을 맨 앞에 둔다
    lanes = [[p for p in usable if p["domain"] == d] for d in SIGHTS]
    mixed = [lane[i] for i in range(max(map(len, lanes))) for lane in lanes if i < len(lane)]
    wished, musts = wish_picks(mixed, constraints), must_ids(usable, constraints)
    mixed.sort(key=lambda p: (p["id"] not in musts, p["id"] not in wished))
    sights = mixed[: days * SIGHTS_PER_DAY]
    meals = [p for p in usable if p["domain"] == "restaurants"]
    usable = sorted(usable, key=lambda p: p["id"] not in musts)
    dinner_wanted = _wants_dinner(constraints)
    hotel = next((p for p in usable if p["domain"] == "hotels"), None) if days > 1 else None
    opening = opening_hours()
    first_day = date.fromisoformat(constraints["start_date"])
    items = []

    for index, group in enumerate(group_poi(sights, days) if groups is None else groups):
        day, today = index + 1, (first_day + timedelta(days=index)).isoformat()
        clock, here = _minutes(constraints["start_time"]), hotel

        def visit(place, not_before=0):
            nonlocal clock, here
            minutes, fare = travel(here, place) if here else (0, 0)
            opens = _minutes(opening[place["id"]]["open"])
            start = max(clock + minutes, opens, not_before)
            end = start + place["duration_min"]
            items.append({
                "day": day, "date": today, "place_id": place["id"], "name": place["name"],
                "domain": place["domain"], "start": _hhmm(start), "end": _hhmm(end),
                "lat": place["lat"], "lon": place["lon"],
                "cost": place["price_krw"] * party, "travel_min": minutes,
                "travel_cost": fare * party, "source_url": place.get("source_url", ""),
                "location_estimated": place.get("location_estimated", False),
                "price_estimated": place.get("price_estimated", False),
            })
            clock, here = end, place

        def take_meal(not_before, then=None):
            """그 시각에 영업 중인 식당 중 다음 장소(then)까지 가장 덜 돌아가는 곳."""
            anchor = here or (group[0] if group else None)

            def is_open(p):
                rule = opening[p["id"]]
                arrive = clock + (travel(here, p)[0] if here else 0)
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
                return ((travel(anchor, p)[0] if anchor else 0) + (travel(p, then)[0] if then else 0)
                        + (0 if p["id"] in preferred else PICK_WORTH_MIN))

            best = min(available, key=lambda p: (
                p["id"] != now, keep_dinner and not_before < DINNER_FROM and serves_dinner(p), extra_minutes(p),
                distance_km(anchor, p) if anchor else 0, p["id"]))
            meals.remove(best)
            return best

        def fits(place):
            """그날 열려 있고, 저녁 먹을 시간을 남기고 끝낼 수 있는가."""
            rule = opening[place["id"]]
            arrive = clock + (travel(here, place)[0] if here else 0)
            end = max(arrive, _minutes(rule["open"])) + place["duration_min"]
            latest = _minutes(constraints["end_time"]) - (90 if dinner_wanted else 0)
            return (date.fromisoformat(today).weekday() not in rule["closed_weekdays"]
                    and end <= min(_minutes(rule["close"]), latest))

        lunch_done = False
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
            minutes, fare = travel(here, hotel) if here else (0, 0)
            rooms = math.ceil(party / hotel["capacity"])
            friday_or_saturday = date.fromisoformat(today).weekday() in (4, 5)
            rate = hotel["weekend_price_krw" if friday_or_saturday else "price_krw"]
            arrive = _hhmm(clock + minutes)
            items.append({
                "day": day, "date": today, "place_id": hotel["id"], "name": hotel["name"],
                "domain": "hotels", "start": arrive, "end": arrive,
                "lat": hotel["lat"], "lon": hotel["lon"],
                "cost": rate * rooms, "travel_min": minutes,
                "travel_cost": fare * party, "source_url": hotel.get("source_url", ""),
                "location_estimated": hotel.get("location_estimated", False), "price_estimated": False,
            })
    return items


def _in_break(rule: dict, start: int, end: int) -> bool:
    return any(start < _minutes(b) and end > _minutes(a) for a, b in rule.get("breaks", []))


def _wants_dinner(constraints) -> bool:
    return _minutes(constraints["end_time"]) >= DINNER_FROM + 60


def sum_cost(items: list[dict]) -> int:
    return sum(i["cost"] + i["travel_cost"] for i in items)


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
    needed = MEALS_PER_DAY if _wants_dinner(constraints) else 1
    for day in range(1, constraints["days"] + 1):
        meals = sum(i["day"] == day and i["domain"] == "restaurants" for i in items)
        if meals < needed:
            found.append({"type": "meal", "place_id": None,
                          "detail": f"{day}일차에 식사할 곳이 부족합니다"})
    for item in items:
        if item["domain"] != "hotels" and item["end"] > constraints["end_time"]:
            found.append({"type": "time", "place_id": item["place_id"],
                          "detail": f'{item["day"]}일차가 {constraints["end_time"]}를 넘김'})
    total = sum_cost(items)
    if total > constraints["budget_krw"]:
        found.append({"type": "budget", "place_id": None,
                      "detail": f'예상 {total:,}원 > 예산 {constraints["budget_krw"]:,}원'})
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
    while sum_cost(planned) > constraints["budget_krw"]:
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
