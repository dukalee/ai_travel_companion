"""시간표가 제약을 지켰는지 검사하고, 다시 짤 때 뺄 곳을 고른다. 모두 결정론적 코드다."""
from datetime import date

from .store import SIGHTS, opening_hours
from .moves import sum_cost, transfer_cost, trip_cost
from .wishes import area_sights, in_area, is_named, must_ids, wish_picks
from .timetable import MIN_VISIT_MIN, _hhmm, _in_break, _minutes, day_window, meal_slots, schedule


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
    for area in constraints.get("areas", []):
        if not area_sights(items, area):
            found.append({"type": "area", "place_id": None, "detail": f"'{area['name']}' 쪽의 관광지나 체험을 일정에 넣지 못했습니다"})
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
    left = [p for p in pool if p["id"] not in set(excluded)]
    out, musts, named = set(excluded), must_ids(left, constraints), must_ids(left, {**constraints, "areas": []})
    for v in violations:
        if not v["place_id"]:
            continue
        item = next((i for i in items if i["place_id"] == v["place_id"]), None)
        swap = item and item["place_id"] not in named and all(
            len([p for p in area_sights(pool, a) if p["id"] not in out]) > 1 for a in constraints.get("areas", []) if in_area(item, a))
        if item and item["place_id"] in musts and not swap:  # 동네를 채우려고 고른 곳은 같은 동네의 다른 곳으로 바꿀 수 있다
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
