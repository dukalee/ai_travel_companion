"""대중교통 여행의 구간마다 지하철, 버스, 택시로 가는 방법과 시간, 비용을 계산한다. 계산은 모두 코드가 하고, 무엇이 나은지는 교통 에이전트가 정한다.

지하철: data/open/subway.json(국가철도공단 역 위치)으로 만든 노선망에서 가장 빠른 길. 시간은 역 사이 거리로 어림한다.
버스: 시간은 도로 거리로 어림한다. 국토교통부(TAGO) 버스 API를 활용 신청한 키면 한 번에 가는 노선 번호까지 찾는다.
택시: 도로 거리와 지역 기본요금으로 계산한다. 막히는 길과 심야 할증은 넣지 않는다.
요금: data/open/fares.csv(행정안전부 지방공공요금). 출처는 data/open/SOURCES.md.
"""
import heapq
import json
import math
import re
import threading
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from functools import cache

from . import open_data, public_api, roads, tools
from .config import DATA_DIR

WAYS = {"subway": "지하철", "bus": "버스", "taxi": "택시", "rail": "기차·고속버스"}
STATION_KM = 1.2  # 역까지 걸을 수 있는 직선거리
WAIT, CHANGE = 5, 5  # 지하철을 기다리는 시간과 갈아타는 시간(분)
FAR_SUBWAY = 180  # 이보다 오래 걸리는 지하철은 권할 만한 방법이 아니다(분)
TAXI_SEATS = 4
EXTRA_FARE = ("신분당선", "공항철도")  # 구간에 따라 별도 요금이 붙는 노선
MINUTE_WON = 150  # 에이전트가 답하지 못한 구간에서 한 사람의 1분을 얼마로 볼지
BUS_STOP = "https://apis.data.go.kr/1613000/BusSttnInfo"
BUS_ROUTE = "https://apis.data.go.kr/1613000/BusRouteInfo"
ASK_AGAIN = 600  # 버스 API가 막혀 있으면 이만큼(초) 쉬었다 다시 묻는다


# ---------- 지하철 ----------

@cache
def _net() -> tuple[list, dict]:
    """(역 목록, {역: [(이웃 역, 분)]}). 이름이 같고 500m 안에 있는 다른 노선의 역은 갈아타는 곳이다."""
    data = json.loads((DATA_DIR / "open" / "subway.json").read_text(encoding="utf-8"))
    stations = [{"line": line, "name": name, "lat": lat, "lon": lon, "area": area} for line, name, lat, lon, area in data["stations"]]
    near, same = defaultdict(list), defaultdict(list)
    for a, b in data["links"]:
        km = tools.distance_km(stations[a], stations[b])
        minutes = 1 + 1.1 * min(km, 2) + 0.75 * max(0, km - 2)  # 서는 시간 1분, 시속 55km. 역 사이가 멀면 시속 80km
        near[a].append((b, minutes))
        near[b].append((a, minutes))
    for i, s in enumerate(stations):
        same[s["name"]].append(i)
    for group in same.values():
        for a in group:
            near[a] += [(b, CHANGE) for b in group if b != a and tools.distance_km(stations[a], stations[b]) <= 0.5]
    return stations, near


def _subway_fare(area: str, km: float) -> int:
    base = open_data.fares({"수도권": "서울"}.get(area, area), 35.1)["subway"]
    if area == "수도권":  # 10km까지 기본, 50km까지 5km마다, 그 뒤로 8km마다 100원
        return base + 100 * (math.ceil(max(0, min(km, 50) - 10) / 5) + math.ceil(max(0, km - 50) / 8))
    return base + (200 if area == "부산" and km > 10 else 0)


def subway(a: dict, b: dict) -> dict:
    """a에서 b까지 지하철로 가는 가장 빠른 길. 없으면 {why}."""
    stations, near = _net()
    ends = [{i: math.ceil(km * 15) for i, s in enumerate(stations) if (km := tools.distance_km(p, s)) <= STATION_KM} for p in (a, b)]
    for walks, where in zip(ends, ("출발하는 곳", "도착하는 곳")):
        if not walks:
            return {"why": f"{where}에서 걸어갈 지하철역이 없음"}
    best, back, heap = dict(ends[0]), {}, [(m, i) for i, m in ends[0].items()]
    heapq.heapify(heap)
    while heap:
        at, i = heapq.heappop(heap)
        if at > best[i]:
            continue
        for j, minutes in near[i]:
            if at + minutes < best.get(j, math.inf):
                best[j], back[j] = at + minutes, i
                heapq.heappush(heap, (best[j], j))
    reach = [i for i in ends[1] if i in best]
    if not reach:
        return {"why": "두 곳을 잇는 지하철이 없음"}
    end = min(reach, key=lambda i: best[i] + ends[1][i])
    path = [end]
    while path[-1] in back:
        path.append(back[path[-1]])
    path.reverse()
    rides, km = [], 0.0
    for i, j in zip(path, path[1:]):
        p, q = stations[i], stations[j]
        if p["line"] != q["line"]:
            continue
        km += tools.distance_km(p, q)
        if rides and rides[-1]["line"] == p["line"]:
            rides[-1].update(to=q["name"], stops=rides[-1]["stops"] + 1)
        else:
            rides.append({"line": p["line"], "from": p["name"], "to": q["name"], "stops": 1})
    if not rides:
        return {"why": "같은 역 둘레라 탈 필요가 없음"}
    minutes = math.ceil(best[end] + ends[1][end] + WAIT)
    if minutes > FAR_SUBWAY:
        return {"why": "지하철만으로는 너무 오래 걸림"}
    note = "노선에 따라 요금이 더 붙을 수 있음" if any(r["line"] in EXTRA_FARE for r in rides) else ""
    return {"minutes": minutes, "fare": _subway_fare(stations[path[0]]["area"], km), "rides": rides, "note": note,
            "walk": ends[0][path[0]] + ends[1][end], "changes": len(rides) - 1}


# ---------- 버스 ----------

_blocked = [0.0, ""]  # (다시 물어도 되는 때, 막힌 까닭)
_bus_lock = threading.Lock()


def _ask(url: str, **params) -> list[dict]:
    rows = public_api._rows(url, {"_type": "json", "numOfRows": 300, "pageNo": 1, **params})
    return [{k.lower(): v for k, v in r.items()} for r in rows]


@cache
def _through(city_code: str, stop: str) -> tuple:
    return tuple((str(r["routeid"]), str(r["routeno"])) for r in _ask(f"{BUS_STOP}/GetSttnThrghRouteList", cityCode=city_code, nodeId=stop))


@cache
def _line_stops(city_code: str, route: str) -> tuple:
    rows = _ask(f"{BUS_ROUTE}/GetRouteAcctoThrghSttnList", cityCode=city_code, routeId=route)
    return tuple(str(r["nodeid"]) for r in sorted(rows, key=lambda r: int(r["nodeord"])))


@cache
def _stops_near(lat: float, lon: float) -> tuple:
    rows = _ask(f"{BUS_STOP}/GetCrdntPrxmtSttnList", gpsLati=lat, gpsLong=lon)
    return tuple((str(r["citycode"]), str(r["nodeid"]), str(r["nodenm"])) for r in rows[:6])


def _direct(a: dict, b: dict) -> list[dict]:
    """두 곳 둘레 500m의 정류장을 한 번에 잇는 버스. 타는 정류장이 내리는 정류장보다 앞에 있는 것만."""
    on, off = (_stops_near(round(p["lat"], 4), round(p["lon"], 4)) for p in (a, b))
    ends, found = {}, {}
    for city, stop, name in off:
        for route, _ in _through(city, stop):
            ends.setdefault(route, []).append((stop, name))
    for city, stop, name in on:
        for route, no in _through(city, stop):
            if route not in ends or no in found or len(found) >= 3:
                continue
            line = _line_stops(city, route)
            rides = [(line.index(o, line.index(stop)) - line.index(stop), n) for o, n in ends[route] if stop in line and o in line[line.index(stop) + 1:]]
            if rides:
                stops, to = min(rides)
                found[no] = {"no": no, "from": name, "to": to, "stops": stops}
    return sorted(found.values(), key=lambda r: r["stops"])


def buses(a: dict, b: dict) -> tuple[list[dict], str]:
    """(한 번에 가는 버스, 못 찾은 까닭). API를 쓸 수 없으면 번호 없이 어림값만 쓴다."""
    if not public_api.has_tour():
        return [], "공공데이터 키가 없어 노선 번호를 찾지 못함"
    with _bus_lock:
        if time.monotonic() < _blocked[0]:
            return [], _blocked[1]
        try:
            found = _direct(a, b)
        except (public_api.ApiError, KeyError, TypeError, ValueError) as exc:
            denied = str(exc) in ("HTTP 401", "HTTP 403")
            why = "버스 노선 API 활용 신청 전이라 번호를 찾지 못함" if denied else "버스 노선을 불러오지 못함"
            _blocked[:] = [time.monotonic() + ASK_AGAIN, why]
            return [], why
    return found, "" if found else "한 번에 가는 버스를 찾지 못함"


# ---------- 택시 ----------

def taxi(a: dict, b: dict, base: int, out_of_town: bool = False, road=None) -> dict:
    """한 대 값. 기본거리와 거리요금은 서울 기준(1.6km, 131m마다 100원)을 쓴다. 다른 지역은 기본거리가 더 길어 조금 높게 나올 수 있다.
    다른 지역까지 가면 시계 외 할증 20%를 더한다."""
    straight = tools.distance_km(a, b)
    km, drive = road or roads.between(a, b) or (straight * 1.3, min(straight * 2.2, 20 + straight))
    fare = base + 100 * math.ceil(max(0, km - 1.6) / 0.131)
    return {"minutes": math.ceil(5 + drive), "fare": round(fare * (1.2 if out_of_town else 1) / 100) * 100, "km": round(km, 1)}


# ---------- 구간마다 견주기 ----------

def _option(way, minutes, cost, spare, base, **more):
    """cost는 일행 전체. late는 이 방법으로 가면 시간표보다 늦어지는 분."""
    return {"way": way, "minutes": minutes, "cost": cost, "late": max(0, minutes - base - spare), "note": "", **more}


def _options(a, b, base_min, base_cost, spare, c, far=False, road=None) -> list[dict]:
    """base는 시간표에 넣은 어림값이다. 갈 수 없는 방법은 why에 까닭을 적는다."""
    party, real = c["party_size"], c["destination"] not in tools.FICTIONAL
    price = open_data.fares(c["destination"], (c.get("center") or {}).get("lat"))
    train = subway(a, b) if real else {"why": "가상 도시라 노선이 없음"}
    out = [{"way": "subway", "why": train["why"]} if "why" in train else
           _option("subway", train["minutes"], train["fare"] * party, spare, base_min, rides=train["rides"], walk=train["walk"], changes=train["changes"], note=train["note"])]
    if far:
        out.append(_option("rail", base_min, base_cost, spare, base_min, note="거리로 어림함. 노선과 시간은 예매 전에 확인"))
    else:
        lines, note = buses(a, b) if real else ([], "")
        out.append(_option("bus", base_min, price["bus"] * party, spare, base_min, lines=lines, note=note))
    cab, count = taxi(a, b, price["taxi"], far, road), math.ceil(party / TAXI_SEATS)
    out.append(_option("taxi", cab["minutes"], cab["fare"] * count, spare, base_min, cars=count, km=cab["km"]))
    return out


def compare(items: list[dict], c: dict, origin: dict | None = None) -> list[dict]:
    """걷지 않는 구간마다 {leg, day, from, to, options, base_cost}. leg는 'go', 'back'이나 도착하는 곳이 일정에서 몇 번째인지다."""
    party, jobs, way = c["party_size"], [], c.get("transfer")
    if way and origin:
        far = way["km"] > tools.LOCAL_KM
        ends = [("go", 1, {**origin, "name": way["name"]}, items[0]), ("back", c["days"], items[-1], {**origin, "name": way["name"]})]
        away = [(leg, day, a, b, way["minutes"], way["fare"] * party, 0, far, way["road"]) for leg, day, a, b in ends]
    else:
        away = []
    for n, (a, b) in enumerate(zip(items, items[1:]), 1):
        if not b["travel_cost"]:
            continue
        begin, start = tools.day_window(c, b["day"])[0] if a["day"] != b["day"] else tools._minutes(a["end"]), tools._minutes(b["start"])
        jobs.append((str(n), b["day"], a, b, b["travel_min"], b["travel_cost"], max(0, start - b["travel_min"] - begin), False, None))
    jobs = [*away[:1], *jobs, *away[1:]]
    with ThreadPoolExecutor(4) as pool:
        found = list(pool.map(lambda j: _options(j[2], j[3], j[4], j[5], j[6], c, j[7], j[8]), jobs))
    return [{"leg": leg, "day": day, "from": a["name"], "to": b["name"], "base_cost": cost, "options": options}
            for (leg, day, a, b, _, cost, *_), options in zip(jobs, found)]


def usable(leg: dict) -> list[dict]:
    """갈 수 있고 시간표에 늦지 않는 방법. 시간표에 넣은 방법은 늘 들어 있다."""
    return [o for o in leg["options"] if "why" not in o and not o["late"]]


def _burden(o: dict, party: int) -> float:
    return o["cost"] + o["minutes"] * MINUTE_WON * party


def _plain(leg: dict, best: dict) -> str:
    """에이전트의 까닭을 쓸 수 없을 때 코드가 쓰는 까닭."""
    others = [o for o in usable(leg) if o is not best]
    if not others:
        return "시간표를 지킬 수 있는 유일한 방법입니다."
    fast, cheap = all(best["minutes"] <= o["minutes"] for o in others), all(best["cost"] <= o["cost"] for o in others)
    return "가장 빠르고 저렴합니다." if fast and cheap else "가장 빠릅니다." if fast else "가장 저렴합니다." if cheap else "시간과 비용이 고루 알맞습니다."


def settle(legs: list[dict], picks: dict, note: str, cost_sum: int, c: dict) -> dict:
    """에이전트가 고른 것을 확인한다. 없는 방법이나 늦는 방법은 코드가 다시 고르고, 예산을 넘으면 택시부터 덜어 낸다.
    숫자는 화면이 계산값으로 보여 주므로, 숫자가 든 까닭은 쓰지 않는다."""
    party, out, changed = c["party_size"], [], False
    for leg in legs:
        ways, pick = {o["way"]: o for o in usable(leg)}, picks.get(leg["leg"]) or {}
        best = ways.get(pick.get("way"))
        agreed = bool(best)
        best = best or min(ways.values(), key=lambda o: _burden(o, party))
        reason = pick.get("reason", "").strip()
        out.append({**leg, "best": best["way"], "reason": reason if len(ways) > 1 and agreed and reason and not re.search(r"\d", reason) else _plain(leg, best)})
        changed |= not agreed

    def chosen(leg):
        return next(o for o in leg["options"] if o["way"] == leg["best"])
    base = sum(leg["base_cost"] for leg in legs)
    room = c["budget_krw"] - cost_sum + base  # 교통비로 쓸 수 있는 돈
    while (total := sum(chosen(leg)["cost"] for leg in out)) > room:
        swaps = [(leg, o) for leg in out for o in usable(leg) if o["cost"] < chosen(leg)["cost"]]
        if not swaps:
            break
        # 1분 늦어질 때 가장 많이 아끼는 구간부터 바꾼다
        leg, o = max(swaps, key=lambda s: (chosen(s[0])["cost"] - s[1]["cost"]) / max(1, s[1]["minutes"] - chosen(s[0])["minutes"]))
        leg.update(best=o["way"], reason="예산을 넘지 않게 골랐습니다.")
        changed = True
    if changed or not note or re.search(r"\d", note):
        count = {w: sum(leg["best"] == w for leg in out) for w in WAYS}
        note = "구간마다 " + ", ".join(f"{WAYS[w]} {n}번" for w, n in count.items() if n) + "을 권합니다."
    return {"legs": out, "note": note, "cost": total, "base": base, "over": max(0, total - room)}


def describe(o: dict) -> str:
    """방법 하나를 한 줄로. 터미널에서 쓴다."""
    if "why" in o:
        return f'{WAYS[o["way"]]} 없음({o["why"]})'
    rides = " → ".join(f'{r["line"]} {r["from"]}~{r["to"]}' for r in o.get("rides", []))
    lines = ", ".join(f'{r["no"]}번 {r["from"]}~{r["to"]}' for r in o.get("lines", []))
    return f'{WAYS[o["way"]]} {o["minutes"]}분 {o["cost"]:,}원' + (f" ({rides or lines})" if rides or lines else "")


def render(found: dict) -> str:
    rows = [f'\n## 구간별 교통편 (추정)\n{found["note"]} 권한 대로 타면 교통비 {found["cost"]:,}원, 총비용에 넣은 값은 {found["base"]:,}원입니다.']
    for leg in found["legs"]:
        rows.append(f'- {leg["from"]} → {leg["to"]}: {" / ".join(map(describe, leg["options"]))}. 추천 {WAYS[leg["best"]]}: {leg["reason"]}')
    return "\n".join(rows)
