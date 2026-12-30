"""장소가 사용자가 원한 것에 맞는지 판단한다. 하고 싶은 것, 음식, 숙소, 꼭 갈 곳, 동네. 모두 결정론적 코드다."""
import re

from .store import SIGHTS
from .moves import distance_km

STAY_KINDS = {"hotel": "호텔", "resort": "리조트", "pension": "펜션", "guesthouse": "게스트하우스", "hanok": "한옥", "camping": "캠핑·카라반"}
AREA_CORE_KM = 1.5  # 이 안에 갈 곳이 있으면 더 먼 곳으로 대신하지 않는다
AREA_KM = 3  # 가고 싶다고 한 동네의 중심에서 이 안에 있으면 그 동네로 본다
STAY_AREA_KM = 5  # 원하는 동네에서 이 안에 있으면 그 지역 숙소로 본다
TAG_WORDS = {"박물관": "museum", "미술관": "museum", "한식": "korean", "양식": "western", "중식": "chinese", "일식": "japanese", "분식": "snack", "카페": "cafe",
             "유적지": "history", "유적": "history", "역사유적": "history", "문화유산": "history", "역사": "history", "온천": "spa", "시장": "market", "전통시장": "market", "공방": "craft"}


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


def says(place: dict, words: str) -> bool:
    """에이전트가 근거로 든 말이 그 장소의 자료에 정말 있는지."""
    flat = lambda text: re.sub(r"\s", "", text)
    told = [place["name"], place.get("menu") or "", place.get("summary") or "", *place.get("tags", []), *place.get("matches", [])]
    return bool(flat(words)) and any(flat(words) in flat(t) for t in told)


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


def in_area(place: dict, area: dict) -> bool:
    """그 동네에 있는 곳인가. 동네의 위치를 모르면 이름과 주소로 안다."""
    if area.get("lat") is not None:
        return distance_km(place, area) <= area.get("km", AREA_KM)
    name = area["name"].replace(" ", "")
    return name in f'{place["name"]}{place.get("address") or ""}'.replace(" ", "")


def area_sights(places: list[dict], area: dict) -> list[dict]:
    return [p for p in places if p["domain"] in SIGHTS and in_area(p, area)]


def must_ids(places: list[dict], constraints: dict) -> set[str]:
    """꼭 갈 곳으로 지킬 장소의 ID. '해운대'처럼 여러 곳에 맞는 이름이면 종류마다 순위가 가장 높은 한 곳만 지킨다.
    가고 싶다고 한 동네는 그 안의 관광지나 체험 한 곳을 지킨다."""
    first = {}
    for p in places:
        for w in constraints.get("must_visit", []):
            if is_named(p["name"], w):
                first.setdefault((w, "sights" if p["domain"] in SIGHTS else p["domain"]), p["id"])
    found = set(first.values())
    for area in constraints.get("areas", []):
        inside = [p["id"] for p in area_sights(places, area)]
        if inside and not found & set(inside):
            found.add(inside[0])
    return found
