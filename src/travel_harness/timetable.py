"""시간표를 짠다. 군집, 순서, 끼니, 시각. 모두 결정론적 코드다."""
from datetime import date, timedelta
from statistics import median

from .store import SIGHTS, opening_hours
from .moves import by_car, cars, distance_km, night_cost, travel
from .wishes import fulfils, must_ids, unmet_wishes, wish_picks, wishes_for

PACE = {"relaxed": 2, "normal": 3, "packed": 4}  # 하루에 가는 관광지와 체험 수
TOP = {"attractions": (3, 2), "activities": (2, 1), "restaurants": (2, 3), "hotels": (0, 3)}  # 플래너에게 넘길 추천 수: 일수 × 앞 + 뒤
MEALS_PER_DAY = 2
LUNCH_FROM, DINNER_FROM = 11 * 60 + 30, 17 * 60 + 30
MIN_VISIT_MIN = 120  # 오가는 시간을 빼고 이만큼도 남지 않으면 당일로 다녀올 수 없다
PICK_WORTH_MIN = 10  # LLM이 추천한 식당이면 이만큼(분)까지는 더 돌아간다


def sights_per_day(constraints: dict) -> int:
    return PACE[constraints.get("pace") or "normal"]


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
                **({"checked_on": place["checked_on"]} if place.get("checked_on") else {}),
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
                **({"checked_on": hotel["checked_on"]} if hotel.get("checked_on") else {}),
                **{k: hotel[k] for k in ("stars", "rating", "rating_count", "rating_url") if hotel.get(k)},
            })
    return items


def _in_break(rule: dict, start: int, end: int) -> bool:
    return any(start < _minutes(b) and end > _minutes(a) for a, b in rule.get("breaks", []))
