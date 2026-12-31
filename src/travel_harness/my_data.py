"""내 장소 데이터를 먼저 찾고, 오래된 곳만 다시 확인한다. 검색하지 않고 저장된 관광공사 번호와 출처 주소로 그곳만 본다.
모델을 부르지 않는 결정론적 코드다. 저장 형식은 store.py, 기한은 config.FRESH_DAYS."""
from concurrent.futures import ThreadPoolExecutor

from . import config, public_api, tools, webpage
from .agents.homepage import _written

HOURS = ("open", "close", "breaks", "closed_weekdays")


def find(city: str, name: str) -> dict | None:
    """이름이 똑같은, 이미 아는 곳. '이천 테르메덴'처럼 도시 이름이 붙은 것도 같은 곳으로 본다."""
    flat = lambda text: text.replace(" ", "").removeprefix(city)
    return next((p for d in tools.DOMAINS for p in tools.search_places(city, d) if flat(p["name"]) == flat(name)), None)


def known(constraints: dict) -> dict:
    """{have: 영역마다 아는 곳의 수, named: 꼭 갈 곳 가운데 이미 아는 것, stale: 다시 확인할 곳의 ID}"""
    city, c = constraints["destination"], constraints
    places = {d: tools.search_places(city, d, c.get("preferences") or []) for d in tools.DOMAINS}
    if c["days"] == 1:
        places["hotels"] = []
    stale = []
    for domain, found in places.items():
        wishes = tools.wishes_for(domain, c) if domain != "hotels" else []
        old = [p for p in found if p.get("checked_on")]
        # 이번 여행에 쓸 만한 곳부터: 꼭 갈 곳, 원하는 것에 맞는 곳, 가장 오래된 곳
        old.sort(key=lambda p: (not tools.must_have(p["name"], c), not any(tools.fulfils(p, w) for w in wishes), p["checked_on"]))
        stale += [p["id"] for p in old[:config.MAX_RECHECK]]
    return {"have": {d: len(found) for d, found in places.items()},
            "named": [w for w in c.get("must_visit", []) if find(city, w)], "stale": stale}


def _look(city: str, place: dict) -> tuple[dict, bool]:
    """(새 값, 요금과 시간을 모두 확인했는가)"""
    hotel, now = place["domain"] == "hotels", None
    if public_api.has_tour():
        try:
            now = public_api.again(city, place)
        except (public_api.ApiError, KeyError, TypeError, ValueError):
            pass
    new, timed = {}, hotel
    # 처음부터 어림한 값은 이미 추정이라고 알리므로, 그곳이 자료에 그대로 있으면 된다
    priced = bool(now) and bool(place.get("price_estimated") or place.get("price_unknown"))
    if now and not hotel and now["open"] and now["close"]:
        new.update(tools.narrow_hours(now))
        timed = True
    if now and (now["price_krw"] if hotel else now["price_krw"] is not None):
        new.update(price_krw=now["price_krw"], price_estimated=False, price_unknown=False)
        if hotel:
            new.update(weekend_price_krw=now["weekend_price_krw"] or now["price_krw"], capacity=max(now["capacity"] or 2, 1))
        priced = True
    url = place.get("source_url") or ""
    if not (priced and timed) and url and url != public_api.TOUR_PAGE:  # 홈페이지에서 읽었던 값은 거기에 아직 적혀 있는지 본다
        text = " ".join(webpage.texts(url).values())
        priced = priced or _written(place["price_krw"], text)
        timed = timed or {place["open"], place["close"]} <= set(tools._times(text))
    return new, priced and timed


def recheck(city: str, ids: list[str]) -> dict:
    """{confirmed, closed, unconfirmed: 이름들, changed: {이름: 바뀐 값}}. 확인한 곳은 값과 날짜를 고쳐 저장하고,
    폐업한 곳은 지우지 않고 표시한다. 확인하지 못한 곳은 그대로 두어 다음에 다시 본다."""
    places = [p for p in tools.load_research(city).get("places", []) if p["id"] in set(ids)]
    if not places:
        return {"confirmed": [], "closed": [], "unconfirmed": [], "changed": {}}
    food = [p for p in places if p["domain"] == "restaurants"]
    gone, error = public_api.closed_restaurants(city, food)
    closed = [p for p in food if p["name"] in gone]
    rest = [p for p in places if p not in closed]
    with ThreadPoolExecutor(public_api.WORKERS) as pool:
        looked = list(zip(rest, pool.map(lambda p: _look(city, p), rest)))
    # 폐업했는지 알아보지 못한 식당은 확인한 것으로 치지 않는다
    sure = [(p, new) for p, (new, ok) in looked if ok and not (error and p["domain"] == "restaurants")]
    save = [*({**p, **new} for p, new in sure), *({**p, "closed": True} for p in closed)]
    if save:
        tools.save_research(city, save, {})
    names = [p["name"] for p, _ in sure]
    return {"confirmed": names, "closed": [p["name"] for p in closed], "unconfirmed": [p["name"] for p in rest if p["name"] not in names],
            "changed": {p["name"]: diff for p, new in sure if (diff := {k: new[k] for k in ("price_krw", *HOURS) if k in new and new[k] != p.get(k)})}}
