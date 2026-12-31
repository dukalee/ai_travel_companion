"""대화 중에 '액티비티 추천해 줘'라고 하면 보여 줄 추천 카드. 장소의 값은 모두 공공 API나 저장된 데이터에서 온다."""
from . import public_api, tools

COUNT = 5  # 한 번에 보여 주는 곳
LOOK = {"activities": 5, "attractions": 8, "restaurants": 8, "hotels": 8}  # 관광공사에서 상세를 볼 양을 정하는 수
WISH = {"restaurants": "want_to_eat", "hotels": "want_to_stay"}  # 나머지는 want_to_do
# 취향을 알 수 있는 조건. 하나도 없으면 취향에 맞는 정도를 매기지 않는다
TASTES = ("purpose", "companions", "preferences", "avoid", "want_to_do", "want_to_eat", "want_to_stay", "stay_kind", "stay_min_stars")


def _saved(city: str, domain: str) -> list[dict]:
    hours = tools.opening_hours()
    return [{**p, **hours.get(p["id"], {})} for p in tools.search_places(city, domain)]


def look_up(c: dict, asked: dict, shown: list[str]) -> dict:
    """{places, note}. 내 장소 데이터가 넉넉하면 그것만 쓰고, 모자라거나 원하는 것에 맞는 곳이 없으면 관광공사에서 모르는 곳을 더 찾아 저장한다.
    이미 보여 준 곳은 뺀다."""
    city, domain, places, note = c["destination"], asked["kind"], [], ""
    saved = [p for p in _saved(city, domain) if p["name"] not in shown]
    enough = len(saved) >= LOOK[domain] and all(any(tools.fulfils(p, w) for p in saved) for w in asked["wants"])
    if not enough and city not in tools.FICTIONAL and public_api.has_tour():
        job = {"domain": domain, "count": LOOK[domain], "names": [], "exclude": [p["name"] for p in saved], "skip": shown,
               "wishes": list(dict.fromkeys([*asked["wants"], *(c.get(WISH.get(domain, "want_to_do")) or [])]))[:4]}
        found = public_api.tour_places(city, c.get("center"), [job])[domain]
        places, note = found["places"], found["error"]
        if domain == "restaurants" and places:
            places = public_api.drop_closed(city, {"kept": places, "dropped": []})["kept"]
        if new := tools.verify_research(city, {domain: {"places": places, "sources": found["sources"]}})["kept"]:
            tools.save_research(city, new, {})
    return {"places": [{**p, "id": f"s{n}"} for n, p in enumerate([*places, *saved])], "note": note}


def has_taste(c: dict, asked: dict) -> bool:
    return bool(asked["wants"] or any(c.get(k) for k in TASTES))


def card(place: dict, pick: dict, c: dict, items: list[dict], taste: bool) -> dict:
    """화면에 보여 줄 한 곳. 모델이 쓴 것은 what, fit, reason뿐이다. 모르는 값은 None으로 두고 화면이 '확인 필요'로 적는다."""
    center, near = c.get("center"), min(items, key=lambda i: tools.distance_km(place, i), default=None)
    return {**{k: place.get(k) for k in ("name", "domain", "lat", "lon", "open", "close", "price_krw", "weekend_price_krw", "homepage", "image", "stars", "menu")},
            "address": place.get("address") or None, "closed_weekdays": place.get("closed_weekdays") or [],
            "price_estimated": bool(place.get("price_estimated")), "price_unknown": bool(place.get("price_unknown")),
            "from_center_km": round(tools.distance_km(place, center), 1) if center else None,
            "near": near and {"name": near["name"], "day": near["day"], "km": round(tools.distance_km(place, near), 1)},
            "what": pick["what"], "fit": pick["fit"] if taste else None, "reason": pick["reason"],
            "source": "한국관광공사" if place.get("content_id") else "저장된 장소"}
