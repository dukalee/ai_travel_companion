"""저장된 장소를 읽고 쓴다. CSV, 조사 결과, 영업시간. 모두 결정론적 코드다."""
import csv
import hashlib
import json
import threading
from datetime import date, timedelta
from statistics import median

from .config import DATA_DIR, FRESH_DAYS, RESEARCH_DIR, RESEARCH_TTL_DAYS

DOMAINS = ["attractions", "restaurants", "hotels", "activities"]
SIGHTS = ("attractions", "activities")
FICTIONAL = {"가온시"}  # 테스트용 가상 도시. 웹에서 찾지 않는다
_writing = threading.RLock()  # 웹 서버의 여러 요청이 같은 도시를 함께 고치지 않게 한다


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
        if place["domain"] == domain and not place.get("closed"):
            found.append({**{k: v for k, v in place.items()
                             if k not in ("open", "close", "breaks", "closed_weekdays", "checked_at")},
                          **({"checked_on": place["checked_at"]} if is_stale(place) else {})})  # 오래된 정보라고 알릴 날짜
    wanted = {w.lower() for w in preferences}
    return sorted(found, key=lambda p: (-len(wanted & set(p["tags"])), p["id"]))


def cities() -> list[str]:
    known = {r["city"] for name in ("places.csv", "hotels.csv") for r in _rows(name)}
    return sorted(known | {saved["city"] for saved in _saved_research() if any(not p.get("closed") for p in saved["places"])})


def _saved_research() -> list[dict]:
    """내 장소 데이터. 장소는 오래돼도 남기고, 확인한 날이 없던 예전 장소는 도시를 조사한 날로 본다.
    '이만큼 찾아봤다'는 기록(asked)만 기한이 지나면 지워 모자란 곳을 다시 찾게 한다."""
    oldest = (date.today() - timedelta(days=RESEARCH_TTL_DAYS)).isoformat()
    saved = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(RESEARCH_DIR.glob("*.json"))]
    return [{**s, "asked": s["asked"] if s["researched_at"] >= oldest else {},
             "places": [{"checked_at": s["researched_at"], **p} for p in s["places"]]} for s in saved]


def is_stale(place: dict) -> bool:
    """마지막으로 확인한 지 영역별 기한(FRESH_DAYS)이 지났는지."""
    return place["checked_at"] < (date.today() - timedelta(days=FRESH_DAYS[place["domain"]])).isoformat()


def load_research(city: str) -> dict:
    return next((s for s in _saved_research() if s["city"] == city), {})


def save_research(city: str, places: list[dict], asked: dict) -> None:
    """places는 방금 확인한 곳이다. 오늘 날짜를 적어 더하거나 고친다."""
    today = date.today().isoformat()
    with _writing:
        before = load_research(city)
        merged = {p["id"]: p for p in [*before.get("places", []), *({**p, "checked_at": today} for p in places)]}
        old = before.get("asked", {})
        record = {"city": city, "researched_at": before["researched_at"] if old else today,
                  "asked": {**old, **asked}, "places": list(merged.values())}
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


def canonical_city(name: str) -> str:
    """'이천시'나 '이천 테르메덴'처럼 써도 데이터의 도시 이름으로 맞춘다."""
    compact = name.replace(" ", "")
    for city in cities():
        if city in compact or (len(compact) >= 2 and compact in city):
            return city
    return name
