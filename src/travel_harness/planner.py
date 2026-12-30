"""플래너 에이전트와 코드 사이의 일. 플래너는 어디를 언제 어떤 순서로 갈지만 정하고, 시각과 비용은 코드가 계산한다."""
from datetime import date, timedelta

from . import edit as editing
from . import tools

MEALS = {tools.LUNCH_FROM: "점심", tools.DINNER_FROM: "저녁"}
FACTS = ("id", "domain", "name", "price_krw", "price_estimated", "price_unknown", "duration_min", "tags", "matches", "reason", "rating",
         "rating_count", "stay_kind", "stars", "capacity", "in_area")
TOPICS = ("purpose", "pace", "party_size", "companions", "transport", "want_to_do", "want_to_eat", "meal_requests", "avoid",
          "want_to_stay", "stay_kind", "stay_min_stars", "must_visit", "areas", "budget_krw")
NEAR = 5


def shortlist(pool: list[dict], constraints: dict) -> list[dict]:
    """추천 에이전트들이 고른 top X와, 사용자가 꼭 원한 곳."""
    keep = tools.wish_picks(pool, constraints) | tools.must_ids(pool, constraints)
    return [p for p in pool if p.get("top") or p["id"] in keep]


def brief(pool: list[dict], constraints: dict) -> dict:
    """플래너가 읽을 자료. 계산이 필요한 것(쓸 수 있는 시간, 이동 시간)은 코드가 미리 채운다."""
    places, opening, c = shortlist(pool, constraints), tools.opening_hours(), constraints
    first, days = date.fromisoformat(c["start_date"]), range(1, c["days"] + 1)
    weekday = {d: (first + timedelta(days=d - 1)).weekday() for d in days}
    window = {d: tools.day_window(c, d) for d in days}

    def facts(p):
        near = sorted(((tools.travel(p, q, tools.by_car(c))[0], q["id"]) for q in places if q is not p))[:NEAR]
        rule = opening[p["id"]] if p["domain"] != "hotels" else None
        return {**{k: p[k] for k in FACTS if p.get(k) not in (None, "", [], False)},
                "move_min": {i: m for m, i in near},
                **({"open": rule["open"], "close": rule["close"], "breaks": rule.get("breaks", []),
                    "closed_days": [d for d in days if weekday[d] in rule.get("closed_weekdays", [])]} if rule else
                   {"not_confirmed": tools.stay_unmet(p, c), "price_krw": None, "stay_total_krw": sum(
                       tools.night_cost(p, (first + timedelta(days=d - 1)).isoformat(), c["party_size"]) for d in days if d < c["days"])})}
    return {"budget_after_transfer": c["budget_krw"] - tools.transfer_cost(c),
            "trip": {k: c[k] for k in TOPICS if c.get(k) not in (None, "", [])},
            "days": [{"day": d, "weekday": "월화수목금토일"[weekday[d]], "from": tools._hhmm(window[d][0]), "until": tools._hhmm(max(0, window[d][1])),
                      "meals": [MEALS[s] for s in tools.meal_slots(c, d)]} for d in days],
            "max_sights_per_day": tools.sights_per_day(c), "places": [facts(p) for p in places]}


def accept(route: dict, pool: list[dict], constraints: dict) -> dict:
    """플래너의 답에서 쓸 수 있는 것만 남긴다. {stops, inside_meals, chosen}"""
    by_id, limit = {p["id"]: p for p in pool}, tools.sights_per_day(constraints)
    wanted = tools.wish_picks(pool, constraints) | tools.must_ids(pool, constraints)
    hotel = by_id.get(route["hotel"])
    stops = {"hotel": hotel["id"] if hotel and hotel["domain"] == "hotels" else None, "days": []}
    planned, used, inside = {d["day"]: d for d in route["days"]}, set(), []
    for n in range(1, constraints["days"] + 1):
        day = planned.get(n) or {"sights": [], "lunch": None, "dinner": None}
        sights = [i for i in dict.fromkeys(day["sights"]) if i in by_id and by_id[i]["domain"] in tools.SIGHTS and i not in used]
        while len(sights) > limit and (extra := [i for i in sights if i not in wanted]):
            sights.remove(extra[-1])
        meals = {}
        for slot, i in ((tools.LUNCH_FROM, day["lunch"]), (tools.DINNER_FROM, day["dinner"])):
            meals[slot] = None
            if i in sights and constraints.get("meal_requests"):  # 끼니를 빼먹지 않게, 사용자가 말했을 때만 받아들인다
                inside.append({"place_id": i, "slot": slot})
            elif i in by_id and by_id[i]["domain"] == "restaurants" and i not in used:
                meals[slot] = i
                used.add(i)
        used |= set(sights)
        stops["days"].append({"sights": sights, "meals": meals})
    return {"stops": stops, "inside_meals": inside}


def lay_out(route: dict, pool: list[dict], constraints: dict) -> list[dict]:
    """플래너가 정한 순서로 시간표를 계산한다. 시간이 안 되는 곳은 빠진다."""
    def make(stops):
        items = editing.lay_out(stops, pool, constraints)
        eaten = [by_id[i["place_id"]] for i in items if i["domain"] == "restaurants"]
        missed = [w for w in tools.wishes_for("restaurants", constraints) if not any(tools.fulfils(p, w) for p in eaten)]
        return items, missed, (len(missed), -len(eaten), sum(i["travel_min"] for i in items))
    by_id, stops = {p["id"]: p for p in pool}, route["stops"]
    items, missed, rank = make(stops)
    for wish in missed:  # 먹고 싶은 것이 빠졌으면, 가장 덜 돌아가는 끼니에 그 식당을 넣는다
        serving = [p["id"] for p in pool if p["domain"] == "restaurants" and tools.fulfils(p, wish)][:3]
        trials = [{**stops, "days": [{**d, "meals": {**d["meals"], slot: i}} if n == k else d for k, d in enumerate(stops["days"])]}
                  for n in range(len(stops["days"])) for slot in tools.meal_slots(constraints, n + 1) for i in serving]
        for trial in trials:
            if (made := make(trial))[2] < rank:
                (items, _, rank), stops = made, trial
    return items


def gaps(route: dict, items: list[dict], pool: list[dict], constraints: dict) -> list[dict]:
    """제약은 지켰지만 플래너가 뜻한 대로 되지 않은 것. 한 번 더 짜 볼 까닭이 된다."""
    by_id, got = {p["id"]: p for p in pool}, {i["place_id"] for i in items}
    found = []
    for n, day in enumerate(route["stops"]["days"], 1):
        for i in day["sights"]:
            if i not in got:
                found.append((i, f"{n}일차에 '{by_id[i]['name']}'에 갈 시간이 없거나 문을 닫아 빠졌습니다"))
        for slot, i in day["meals"].items():
            if i and i not in got:
                found.append((i, f"{n}일차 {MEALS[slot]}에 '{by_id[i]['name']}'은(는) 그 시각에 영업하지 않습니다"))
    possible = tools.unmet_wishes(shortlist(pool, constraints), constraints)
    for wish in tools.unmet_wishes([by_id[i] for i in got], constraints):
        if wish not in possible:
            found.append((None, f"'{wish}'에 맞는 곳이 후보에 있는데 넣지 않았습니다"))
    found += [(m["place_id"], m["why"] + ". 오래 머무는 곳의 순서를 바꾸거나 다른 날로 옮겨 보세요") for m in tools.odd_meals(items)]
    found += [(None, m["why"] + ". max_sights_per_day 안에서 그날 갈 곳을 더 넣거나, 오래 머무는 곳을 점심 뒤에 두세요") for m in tools.idle_times(items)]
    return [{"type": "gap", "place_id": i, "detail": text} for i, text in found]
