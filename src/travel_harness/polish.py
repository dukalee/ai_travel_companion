"""완성된 시간표의 아쉬운 점(늦은 시작, 비슷한 끼니)을 모델을 부르지 않고 고친다."""
import copy
from itertools import permutations

from . import edit, tools

TRIES = 8  # 한 번에 견주어 보는 다른 장소 수
ROUNDS = 4
EXTRA_MIN = 40  # 이동이 이보다 더 늘면 고치지 않는다


def _trials(stops: dict, weak: list[dict], pool: list[dict], constraints: dict, used: set):
    """아쉬운 점마다 바꿔 볼 안."""
    spare = sorted((p for p in pool if p["id"] not in used), key=lambda p: not p.get("top"))
    for w in weak:
        day = stops["days"][w["day"] - 1]
        if w["kind"] == "food":
            slot = next((s for s, i in day["meals"].items() if i == w["place_id"]), None)
            for p in [p for p in spare if p["domain"] == "restaurants"][:TRIES] if slot else ():
                trial = copy.deepcopy(stops)
                trial["days"][w["day"] - 1]["meals"][slot] = p["id"]
                yield trial
            continue
        orders = [list(o) for o in permutations(day["sights"])] if 1 < len(day["sights"]) <= 4 else []
        if len(day["sights"]) < tools.sights_per_day(constraints):
            orders += [[p["id"], *day["sights"]] for p in [p for p in spare if p["domain"] in tools.SIGHTS][:TRIES]]
        for order in orders:
            trial = copy.deepcopy(stops)
            trial["days"][w["day"] - 1]["sights"] = order
            yield trial


def polish(items: list[dict], pool: list[dict], constraints: dict) -> tuple[list[dict], dict | None]:
    """(고친 시간표, 바뀐 방문 순서). 고칠 것이 없거나 더 나은 안이 없으면 받은 그대로와 None."""
    def rank(found):
        ids = {i["place_id"] for i in found}
        unmet = tools.unmet_wishes([by_id[i] for i in ids], constraints)
        return (len(tools.validate_plan(found, constraints)) + len(must - ids), len(unmet), len(tools.odd_meals(found)) + len(tools.idle_times(found)),
                len(tools.weak_points(found, pool, constraints)), sum(i["travel_min"] for i in found))

    by_id, start, changed = {p["id"]: p for p in pool}, sum(i["travel_min"] for i in items), None
    must = tools.must_ids(pool, constraints) & {i["place_id"] for i in items}
    for _ in range(ROUNDS):
        weak, now, used = tools.weak_points(items, pool, constraints), rank(items), {i["place_id"] for i in items}
        better = []
        for stops in _trials(edit.read_stops(items, constraints["days"]), weak, pool, constraints, used):
            found = edit.lay_out(stops, pool, constraints)
            new = rank(found)
            # 고친 점이 있어야 하고, 다른 것은 나빠지지 않고, 가던 관광지가 줄지 않아야 한다
            if new[3] < now[3] and all(a <= b for a, b in zip(new[:3], now[:3])) and new[4] <= start + EXTRA_MIN and len(found) >= len(items):
                better.append((new, len(better), found))
        if not better:
            break
        items = min(better)[2]
        changed = edit.read_stops(items, constraints["days"])
    return items, changed
