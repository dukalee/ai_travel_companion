"""완성된 일정을 대화로 고칠 때 쓰는 계산. LLM은 무엇을 바꿀지만 읽고, 어디에 넣을지와 시간·비용은 여기서 정한다."""
import copy
import re
from itertools import permutations

from . import tools

KINDS = {"sight": tools.SIGHTS, "meal": ("restaurants",), "hotel": ("hotels",)}
SLOTS = (tools.LUNCH_FROM, tools.DINNER_FROM)
PARTS = {"morning": (0, 12 * 60), "afternoon": (12 * 60, tools.DINNER_FROM), "evening": (tools.DINNER_FROM, 24 * 60)}
MAX_SWAPS = 2  # '더 싸게', '덜 돌아다니게' 한 번에 바꾸는 곳. 일정이 통째로 달라지지 않게 한다
WORTH = {"near": 5, "cheap": 1000}  # 이만큼(분, 원)은 좋아져야 바꾼다
WON_PER_MIN = 500  # 싸지만 너무 멀거나, 가깝지만 비싼 곳을 고르지 않도록 이동 1분을 이만큼의 비용으로 견준다
# 무엇인지는 말하지 않은 낱말. '더 저렴한 숙소'에는 찾아볼 특정한 것이 없다
VAGUE = re.compile(r"더|덜|좀|다른|새로운|저렴한|싼|가까운|좋은|괜찮은|숙소|숙박|호텔|식당|음식점|맛집|밥집|관광지|명소|체험|장소|곳|데")


def kind_of(domain: str) -> str:
    return next(kind for kind, domains in KINDS.items() if domain in domains)


def all_places(pool: list[dict], constraints: dict) -> list[dict]:
    """추천받은 후보를 앞에, 그 뒤에 새로 조사한 곳을 둔다."""
    known = {p["id"] for p in pool}
    return pool + [p for d in tools.DOMAINS for p in tools.search_places(constraints["destination"], d)
                   if p["id"] not in known and p["id"] not in constraints.get("rejected", [])]


def read_stops(items: list[dict], days: int) -> dict:
    """시간표에서 시간을 걷어 내고 '언제 어디에 가는지'만 남긴다."""
    stops = {"hotel": next((i["place_id"] for i in items if i["domain"] == "hotels"), None), "days": []}
    for day in range(1, days + 1):
        today = [i for i in items if i["day"] == day]
        meals = [i for i in today if i["domain"] == "restaurants"]
        stops["days"].append({
            "sights": [i["place_id"] for i in today if i["domain"] in tools.SIGHTS],
            "meals": {slot: next((i["place_id"] for i in meals if (tools._minutes(i["start"]) >= tools.DINNER_FROM) == late), None)
                      for slot, late in zip(SLOTS, (False, True))}})
    return stops


def lay_out(stops: dict, places: list[dict], constraints: dict) -> list[dict]:
    """정해 둔 순서대로 시간표를 다시 짠다. 그날 문을 닫거나 시간이 안 되는 곳은 빠진다."""
    by_id = {p["id"]: p for p in places}
    sights = {i for day in stops["days"] for i in day["sights"]}
    usable = [p for p in places if p["id"] in sights or p["domain"] == "restaurants"
              or (p["domain"] == "hotels" and stops["hotel"] in (None, p["id"]))]
    fixed = {(n, slot): i for n, day in enumerate(stops["days"], 1) for slot, i in day["meals"].items() if i}
    return tools._plan(usable, constraints, {p["id"] for p in places if p.get("reason")}, False, fixed,
                       [[by_id[i] for i in day["sights"]] for day in stops["days"]])


def amount(goal, items: list[dict]) -> int:
    return tools.sum_cost(items) if goal == "cheap" else sum(i["travel_min"] for i in items)


def worth(goal, items: list[dict], budget: int) -> float:
    """안끼리 견주는 값. 작을수록 좋다. fit: 예산 안에서 예산에 가장 가까운 것이 가장 덜 바뀐 것이다."""
    cost, moves = tools.sum_cost(items), sum(i["travel_min"] for i in items)
    if goal == "fit":
        return budget - cost if cost <= budget else cost
    if goal == "cheap":
        return cost + moves * WON_PER_MIN
    return moves + cost / WON_PER_MIN if goal == "near" else moves


def clean(change: dict) -> dict:
    """종류나 정도만 말한 want는 지운다. 그대로 두면 필요 없는 웹 조사를 하게 된다."""
    vague = change["want"] and not change["want_is_name"] and not VAGUE.sub("", change["want"]).strip()
    return {**change, "want": None if vague or not (change["want"] or "").strip() else change["want"].strip()}


def fits_want(place: dict, change: dict) -> bool:
    return (tools.is_named if change["want_is_name"] else lambda name, w: tools.fulfils(place, w))(place["name"], change["want"])


def _lacking(change: dict, places: list[dict], used: dict) -> str | None:
    """이 변경에 쓸 곳이 저장돼 있지 않으면, 웹에서 찾을 것을 돌려준다."""
    want, spare = change["want"], [p for p in places if p["id"] not in used]
    if want:
        # 이름을 말한 곳은 이미 일정에 있어도 있는 곳이다. 같은 음식을 더 원하면 다른 곳이 필요하다
        found = any(fits_want(p, change) for p in (places if change["want_is_name"] else spare))
        return None if found or {p["id"] for p in places} & set(change["options"]) else want
    if change["kind"] != "replace" or change["domain"] != "hotel":
        return None
    now = next((p["price_krw"] for p in places if p["id"] in used and p["domain"] == "hotels"), 0)
    cheap = change["goal"] == "cheap"
    if any(p["domain"] == "hotels" and (not cheap or p["price_krw"] < now) for p in spare):
        return None
    return f"1박 {now:,}원보다 저렴한 숙소" if cheap else "다른 숙소"


def research_jobs(edit: dict, places: list[dict], items: list[dict]) -> list[dict]:
    """새로 원하는 곳이 저장돼 있지 않을 때 조사할 일. items는 지금 일정이다."""
    c, changed, city = edit["constraints"], edit["conditions"], edit["constraints"]["destination"]
    if city in tools.FICTIONAL:
        return []
    asked, jobs, used = tools.load_research(city).get("asked", {}), {}, {i["place_id"]: i for i in items}
    if {"days", "start_date"} & set(changed):  # 꼭 필요한 곳이 모자라게 됐는지 다시 센다
        short = tools.shortage(c)
        jobs = {j["domain"]: j for j in tools.research_plan(c, True) if j["domain"] in short}
    hotel = {"kind": "replace", "domain": "hotel", "goal": "cheap", "want": None, "want_is_name": False, "options": []}
    over = "budget_krw" in changed and tools.trip_cost(items, c) > c["budget_krw"] and any(i["domain"] == "hotels" for i in items)
    for change in [*edit["changes"], *([hotel] if over else [])]:
        if change.get("place_id") in used:
            change = {**change, "domain": change["domain"] or kind_of(used[change["place_id"]]["domain"])}
        if not (want := _lacking(change, places, used)):
            continue
        domain = "must_visit" if change["want_is_name"] else {
            "meal": "restaurants", "hotel": "hotels"}.get(change["domain"], "activities")
        job = jobs.setdefault(domain, {"domain": domain, "count": 0, "target": asked.get(domain, 0), "names": [],
                                       "exclude": [p["name"] for p in places if p["domain"] == domain]})
        if change["want_is_name"]:
            job["names"] = [*job["names"], want]
            job["count"] = job["target"] = len(job["names"])
        else:
            job["wishes"] = list(dict.fromkeys([*job.get("wishes", []), want]))
            job["count"] = max(job["count"], 2 * len(job["wishes"]))
    return list(jobs.values())


class Draft:
    """고치는 중인 일정. 바꾸는 방법마다 가능한 안을 모두 짜 보고, 다른 곳을 가장 덜 건드리는 안을 고른다."""

    def __init__(self, items, places, constraints, passed=()):
        self.c, self.passed = copy.deepcopy(constraints), set(passed)
        self.places = places
        self.by_id = {p["id"]: p for p in places}
        self.stops = read_stops(items, self.c["days"])
        self.items = lay_out(self.stops, places, self.c)
        self.problems = []

    def ids(self, items=None):
        return {i["place_id"] for i in (self.items if items is None else items)}

    def unmet(self, items):
        return tools.unmet_wishes([self.by_id[i] for i in self.ids(items)], self.c)

    def spare(self, kind, change=None):
        """그 종류에서 아직 쓰지 않은 곳. 원하는 것이 있으면 그것에 맞는 곳만."""
        free = [p for p in self.places if p["domain"] in KINDS[kind] and p["id"] not in self.ids()]
        if change and change["options"] and (picked := [p for p in free if p["id"] in change["options"]]):
            return picked
        return [p for p in free if fits_want(p, change)] if change and change["want"] else free

    def take(self, trials, goal=None, ok=lambda items: True):
        """trials: [(가는 곳들, 꼭 들어가야 하는 곳)]. 가장 나은 안을 받아들이고, 되는 안이 없으면 False."""
        best = None
        for stops, need in trials:
            items = lay_out(stops, self.places, self.c)
            got = self.ids(items)
            if (need and need not in got) or not ok(items):
                continue
            wanted = {i for d in stops["days"] for i in (*d["sights"], *d["meals"].values()) if i}
            fresh = got - self.ids()
            score = (len(tools.validate_plan(items, self.c)), len(wanted - got), len(self.unmet(items)),
                     len(fresh & self.passed), worth(goal, items, self.c["budget_krw"] - tools.transfer_cost(self.c))
                     + (0 if goal else tools.PICK_WORTH_MIN * sum(not self.by_id[i].get("reason") for i in fresh)))
            if best is None or score < best[0]:
                best = score, items
        if best is None:
            return False
        self.items, self.stops = best[1], read_stops(best[1], self.c["days"])
        return True

    def spots(self, day=None):
        """일정의 자리: (종류, 지금 있는 곳, 다른 곳을 넣은 안을 만드는 함수)"""
        def put(change):
            def swapped(new):
                stops = copy.deepcopy(self.stops)
                change(stops, new)
                return stops
            return swapped

        found = []
        for n, today in enumerate(self.stops["days"]):
            if day and n != day - 1:
                continue
            for at, old in enumerate(today["sights"]):
                found.append(("sight", old, put(lambda s, new, n=n, at=at: s["days"][n]["sights"].__setitem__(at, new))))
            for slot, old in today["meals"].items():
                if old:
                    found.append(("meal", old, put(lambda s, new, n=n, slot=slot: s["days"][n]["meals"].__setitem__(slot, new))))
        if self.stops["hotel"] and not day:
            found.append(("hotel", self.stops["hotel"], put(lambda s, new: s.__setitem__("hotel", new))))
        return found

    def without(self, place_id):
        stops = copy.deepcopy(self.stops)
        for day in stops["days"]:
            day["sights"] = [i for i in day["sights"] if i != place_id]
        return stops

    def inserted(self, base, place_id, days):
        trials = []
        for n in days:
            for at in range(len(base["days"][n - 1]["sights"]) + 1):
                stops = copy.deepcopy(base)
                stops["days"][n - 1]["sights"].insert(at, place_id)
                trials.append((stops, place_id))
        return trials

    def drop(self, place_id):
        """사용자가 빼 달라고 한 곳은 다시 넣지 않고, 그곳 때문에 걸어 둔 조건도 푼다."""
        place = self.by_id[place_id]
        self.places = [p for p in self.places if p["id"] != place_id]
        self.c["must_visit"] = [w for w in self.c.get("must_visit", []) if not tools.is_named(place["name"], w)]
        left = [self.by_id[i] for i in self.ids() if i != place["id"]]
        self.c["areas"] = [a for a in self.c.get("areas", []) if not tools.in_area(place, a) or tools.area_sights(left, a)]
        for key in ("want_to_do", "want_to_eat"):
            self.c[key] = [w for w in self.c.get(key) or [] if not (tools.fulfils(place, w) and w in self.unmet(self.items))]

    def at_part(self, place_id, day, part):
        def ok(items):
            item = next((i for i in items if i["place_id"] == place_id), None)
            low, high = PARTS.get(part, (0, 24 * 60))
            return bool(item) and day in (None, item["day"]) and low <= tools._minutes(item["start"]) < high
        return ok

    # 아래 함수들은 못 한 까닭을 돌려준다. 했으면 None

    def remove(self, change):
        old = change["place_id"]
        if kind_of(self.by_id[old]["domain"]) != "sight":
            return self.replace(change)  # 끼니와 숙소는 비워 둘 수 없으므로 다른 곳으로 바꾼다
        self.take([(self.without(old), None)])
        self.drop(old)

    def replace(self, change):
        old = change["place_id"]
        kind, name = kind_of(self.by_id[old]["domain"]), self.by_id[old]["name"]
        if kind == "sight" and change["domain"] == "meal":
            return self.remove(change) or self.add({**change, "day": None})
        goal, before = change["goal"], self.items
        swap = next(put for _, i, put in self.spots() if i == old)
        better = (lambda items: amount(goal, items) < amount(goal, before)) if goal else (lambda items: True)
        options = self.spare(kind, change)
        if self.take([(swap(p["id"]), p["id"]) for p in options], goal, better):
            return self.drop(old)
        if not options:
            return f"'{change['want']}'에 맞는 곳을 찾지 못했습니다" if change["want"] else f"'{name}' 대신 갈 곳이 없습니다"
        if goal:
            return f"'{name}'보다 {'저렴한' if goal == 'cheap' else '이동이 짧은'} 곳을 찾지 못했습니다"
        return f"'{name}' 대신 넣을 수 있는 곳이 시간이나 영업일에 맞지 않습니다"

    def add(self, change):
        day, part = change["day"], change["part"]
        picked = [self.by_id[i] for i in change["options"] if i in self.by_id]
        kind = change["domain"] or (kind_of(picked[0]["domain"]) if picked else "sight")
        label = change["want"] or (picked[0]["name"] if picked else "새로운 곳")
        named = [p for p in self.places if change["want"] and change["want_is_name"] and fits_want(p, change)]
        if named:  # 이름을 말한 곳은 종류를 데이터에서 읽는다
            kind = kind_of(named[0]["domain"])
        if any(p["id"] in self.ids() for p in named):
            return f"'{label}'은(는) 이미 일정에 있습니다"
        options = self.spare(kind, change)
        if not options:
            return f"'{label}'에 맞는 곳을 찾지 못했습니다"
        if kind == "hotel":
            return self.replace({**change, "place_id": self.stops["hotel"]}) if self.stops["hotel"] else "숙박이 없는 일정입니다"
        days = [day] if day else range(1, self.c["days"] + 1)
        for p in options if change["want"] and len(options) == 1 else [None]:
            trials = []
            for place in [p] if p else options:
                i = place["id"]
                if kind == "sight":
                    trials += [t for t in self.inserted(self.stops, i, days) if part is None or self._starts(t, day, part)]
                    continue
                for n in days:
                    for slot in SLOTS if part is None else SLOTS[part == "evening":][:1]:
                        stops = copy.deepcopy(self.stops)
                        stops["days"][n - 1]["meals"][slot] = i
                        trials.append((stops, i))
            if self.take(trials):
                return None
        return f"'{label}'을(를) 넣을 시간이 없거나 그날 문을 닫습니다"

    def _starts(self, trial, day, part):
        return self.at_part(trial[1], day, part)(lay_out(trial[0], self.places, self.c))

    def move(self, change):
        old, day, part = change["place_id"], change["day"], change["part"]
        name, now = self.by_id[old]["name"], next(i for i in self.items if i["place_id"] == old)
        failed = f"'{name}'을(를) 그때로 옮길 수 없습니다"
        if not day and not part or now["domain"] == "hotels":
            return failed
        if now["domain"] != "restaurants":
            days = [day or now["day"]] if part else [day]
            return None if self.take(self.inserted(self.without(old), old, days), ok=self.at_part(old, day, part)) else failed
        stops = copy.deepcopy(self.stops)
        here = next((d["meals"], s) for d in stops["days"] for s, i in d["meals"].items() if i == old)
        there = stops["days"][(day or now["day"]) - 1]["meals"], SLOTS[part == "evening"] if part else here[1]
        here[0][here[1]], there[0][there[1]] = there[0][there[1]], old
        return None if self.take([(stops, old)], ok=self.at_part(old, day, None)) else failed

    def relax(self, change):
        busy = max(range(self.c["days"]), key=lambda n: len(self.stops["days"][n]["sights"]))
        sights = self.stops["days"][change["day"] - 1 if change["day"] else busy]["sights"]
        kept = tools.must_ids([self.by_id[i] for i in sights], self.c)
        free = [i for i in sights if i not in kept]
        if len(sights) < 2 or not free:
            return "그날은 이미 가는 곳이 적어 더 줄일 수 없습니다"
        before = self.ids()
        self.take([(self.without(i), None) for i in free])
        self.places = [p for p in self.places if p["id"] not in before - self.ids()]

    def improve(self, change, limit=MAX_SWAPS, aim=None):
        """aim: 여러 안 중 무엇을 고를지. 정하지 않으면 goal과 같다."""
        goal, day = change["goal"] or "near", change["day"]
        done = False
        for _ in range(limit):
            before, unmet = amount(goal, self.items), len(self.unmet(self.items))
            musts = tools.must_ids([self.by_id[i] for i in self.ids()], self.c)
            trials = [(put(p["id"]), p["id"]) for kind, old, put in self.spots(day) if old not in musts
                      and not (goal == "near" and kind == "hotel")  # 이동을 줄이려고 숙박비를 바꾸지는 않는다
                      for p in self.spare(kind) if goal == "near" or p["price_krw"] < self.by_id[old]["price_krw"]]
            for n, today in enumerate(self.stops["days"], 1):
                if goal == "near" and day in (None, n) and len(today["sights"]) <= 4:
                    for order in permutations(today["sights"]):
                        stops = copy.deepcopy(self.stops)
                        stops["days"][n - 1]["sights"] = list(order)
                        trials.append((stops, None))
            count = len(self.items)
            if not self.take(trials, aim or goal, lambda items: len(items) == count and len(self.unmet(items)) <= unmet
                             and amount(goal, items) <= before - WORTH[goal]):
                break
            done = True
        return None if done else f"지금보다 {'저렴하게' if goal == 'cheap' else '이동을 짧게'} 바꿀 곳을 찾지 못했습니다"

    def apply(self, change):
        """LLM이 읽은 변경 하나를 적용하고, 못 했으면 까닭을 적어 둔다."""
        day, known = change["day"], change["place_id"] in self.ids()
        if change["kind"] == "replace" and not known and change["domain"] == "hotel":
            change, known = {**change, "place_id": self.stops["hotel"]}, bool(self.stops["hotel"])
        if day is not None and not 1 <= day <= self.c["days"]:
            problem = f"{day}일차가 없는 일정입니다"
        elif change["kind"] in ("remove", "replace", "move") and not known:
            problem = "바꿀 곳을 지금 일정에서 찾지 못했습니다"
        else:
            problem = getattr(self, change["kind"])(change)
        if problem:
            self.problems.append(problem)
        elif change["want"]:
            self.remember(change)

    def remember(self, change):
        """새로 넣은 것을 조건으로 남겨, 다음에 고칠 때 빠지지 않게 한다."""
        for i in self.ids():
            place = self.by_id[i]
            if not fits_want(place, change):
                continue
            key = "must_visit" if change["want_is_name"] else "want_to_eat" if place["domain"] == "restaurants" \
                else "want_to_do" if place["domain"] in tools.SIGHTS else None
            if key and change["want"] not in (self.c.get(key) or []):
                self.c[key] = [*(self.c.get(key) or []), change["want"]]


def revise(items: list[dict], places: list[dict], constraints: dict, edit: dict, passed=()) -> dict:
    """edit: {changes, conditions(바뀐 조건만), constraints(바뀐 뒤의 조건)}. 지금 일정은 건드리지 않고 새 안을 돌려준다."""
    before, changed = {i["place_id"]: i for i in items}, edit["conditions"]
    draft = Draft(items, places, edit["constraints"], passed)
    fill = {**dict.fromkeys(("place_id", "part", "goal", "want")), "kind": "add", "domain": "sight", "want_is_name": False, "options": []}
    for day in range(constraints["days"] + 1, draft.c["days"] + 1):  # 늘어난 날을 채운다
        for _ in range(tools.sights_per_day(draft.c)):
            draft.add({**fill, "day": day})
    if "start_date" in changed:  # 새 날짜에 문을 닫아 빠진 곳의 자리를 채운다
        for i in [i for i in items if i["domain"] in tools.SIGHTS and i["day"] <= draft.c["days"] and i["place_id"] not in draft.ids()]:
            draft.add({**fill, "day": i["day"]})
    for change in edit["changes"]:
        draft.apply(change)
    if "budget_krw" in changed or "party_size" in changed:
        while tools.trip_cost(draft.items, draft.c) > draft.c["budget_krw"]:
            size = max(range(draft.c["days"]), key=lambda n: len(draft.stops["days"][n]["sights"]))
            if draft.improve({"goal": "cheap", "day": None}, 1, "fit") and (
                    len(draft.stops["days"][size]["sights"]) < 2 or draft.relax({"day": size + 1})):
                break
    reasons = {p["id"]: p.get("reason", "") for p in places}
    new = [{**i, "reason": before.get(i["place_id"], {}).get("reason") or reasons.get(i["place_id"], "")} for i in draft.items]
    return {"itinerary": new, "constraints": draft.c, "problems": draft.problems, "unmet_wishes": draft.unmet(new),
            "violations": tools.validate_plan(new, draft.c)}
