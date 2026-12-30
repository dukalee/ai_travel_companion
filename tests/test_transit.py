"""대중교통 여행의 구간마다 지하철, 버스, 택시를 견주는 것."""
import json

import pytest
from langgraph.types import Command

from travel_harness import open_data, public_api, roads, transit
from travel_harness.graph import build_graph, run_config
from travel_harness.schemas import LegChoice, TransitAdvice

from .fakes import FULL, FakeLLM, change, edit, good_research

HAEUNDAE = {"name": "해운대", "lat": 35.1587, "lon": 129.1604}
JAGALCHI = {"name": "자갈치", "lat": 35.0967, "lon": 129.0305}
SEOUL = {"name": "서울역", "lat": 37.5547, "lon": 126.9707}
SOKCHO = {"name": "속초", "lat": 38.2070, "lon": 128.5918}
C = {"destination": "부산", "party_size": 2, "budget_krw": 300000, "days": 1, "start_time": "09:00", "end_time": "21:00", "transport": "transit"}


def option(way, minutes, cost, late=0):
    return {"way": way, "minutes": minutes, "cost": cost, "late": late, "note": ""}


def leg(*options, n="1", base=3000):
    return {"leg": n, "day": 1, "from": "가", "to": "나", "base_cost": base, "options": list(options)}


@pytest.mark.parametrize("city, lat, bus", [("부산", 35.1, 1550), ("강릉", 37.7, 1291), ("여수", 34.7, 980), ("광주", 35.1, 1250), ("광주", 37.4, 1650), ("가온시", None, 1400)])
def test_base_fares_come_from_the_public_file(city, lat, bus):
    assert open_data.fares(city, lat)["bus"] == bus


def test_every_subway_line_is_connected():
    stations, near = transit._net()
    for line in {s["line"] for s in stations}:
        mine = {i for i, s in enumerate(stations) if s["line"] == line}
        seen, stack = set(), [min(mine)]
        while stack:
            i = stack.pop()
            if i not in seen:
                seen.add(i)
                stack += [j for j, _ in near[i] if j in mine]
        assert seen == mine, line


def test_subway_route_names_lines_and_transfer():
    found = transit.subway(HAEUNDAE, JAGALCHI)
    assert [(r["line"], r["from"], r["to"]) for r in found["rides"]] == [("부산 2호선", "해운대", "서면"), ("부산 1호선", "서면", found["rides"][1]["to"])]
    assert found["changes"] == 1 and found["fare"] == 1800 and 40 < found["minutes"] < 90  # 10km를 넘으면 2구간


def test_subway_says_why_it_cannot_be_used():
    assert "지하철역이 없음" in transit.subway(SOKCHO, SEOUL)["why"]
    assert transit.subway(HAEUNDAE, SEOUL)["why"] == "두 곳을 잇는 지하철이 없음"


def test_taxi_uses_road_distance_and_one_car_for_four(monkeypatch):
    monkeypatch.setattr(roads, "between", lambda a, b: (14.7, 30.0))
    assert transit.taxi(HAEUNDAE, JAGALCHI, 4800) == {"minutes": 35, "fare": 4800 + 100 * 100, "km": 14.7}
    five = transit._options(HAEUNDAE, JAGALCHI, 45, 7500, 0, {**C, "party_size": 5})
    assert five[2]["cars"] == 2 and five[2]["cost"] == 2 * 14800 and five[1]["cost"] == 5 * 1550


def test_settle_keeps_only_real_and_punctual_choices():
    legs = [leg(option("bus", 30, 3000), option("taxi", 12, 9000)), leg(option("bus", 30, 3000), option("subway", 80, 3100, late=20), n="2"),
            leg({"way": "subway", "why": "역 없음"}, option("bus", 30, 3000), n="3")]
    picks = {"1": {"way": "taxi", "reason": "짐이 있으면 편합니다."}, "2": {"way": "subway", "reason": "좋아요"}, "3": {"way": "subway", "reason": "좋아요"}}
    found = transit.settle(legs, picks, "요약", 100000, C)
    assert [x["best"] for x in found["legs"]] == ["taxi", "bus", "bus"]
    assert found["legs"][0]["reason"] == "짐이 있으면 편합니다." and found["cost"] == 15000 and found["base"] == 9000
    assert found["note"] != "요약"  # 고른 것이 바뀌었으니 에이전트의 요약은 맞지 않는다


def test_settle_drops_text_with_made_up_numbers():
    found = transit.settle([leg(option("bus", 30, 3000), option("taxi", 12, 9000))], {"1": {"way": "taxi", "reason": "5분마다 옵니다"}}, "모두 3번 타세요", 0, C)
    assert found["legs"][0]["reason"] == "가장 빠릅니다." and "3번 타세요" not in found["note"]


def test_settle_gives_up_taxis_to_stay_in_budget():
    legs = [leg(option("bus", 30, 3000), option("taxi", 10, 9000)), leg(option("bus", 30, 3000), option("taxi", 25, 9000), n="2")]
    picks = {n: {"way": "taxi", "reason": "빨라요"} for n in "12"}
    found = transit.settle(legs, picks, "요약", 100000, {**C, "budget_krw": 106000})
    assert [x["best"] for x in found["legs"]] == ["taxi", "bus"] and not found["over"]  # 덜 빨라지는 쪽부터 버스로
    assert "예산" in found["legs"][1]["reason"]


# ---------- 버스 API (승인된 키일 때). 답의 모양은 공식 명세의 항목 이름을 따른 것이고, 실제 응답으로는 확인하지 못했다 ----------

@pytest.fixture
def bus_api(monkeypatch):
    calls = []

    def answer(url, params):
        calls.append(url.rsplit("/", 1)[1])
        if url.endswith("GetCrdntPrxmtSttnList"):
            rows = [{"citycode": 21, "nodeid": "A", "nodenm": "해운대역"}] if params["gpsLong"] > 129.1 else [{"citycode": 21, "nodeid": "B", "nodenm": "자갈치역"}]
        elif url.endswith("GetSttnThrghRouteList"):
            rows = [{"routeid": "R1", "routeno": 1003}, {"routeid": "R2", "routeno": 40}]
        else:  # R2는 반대 방향으로만 지난다
            rows = [{"nodeid": n, "nodeord": k} for k, n in enumerate(["A", "x", "B"] if params["routeId"] == "R1" else ["B", "x", "A"], 1)]
        return {"response": {"header": {"resultCode": "00"}, "body": {"items": {"item": rows}}}}
    monkeypatch.setenv("TOUR_API_KEY", "k")
    monkeypatch.setattr(public_api, "_get", answer)
    monkeypatch.setattr(transit, "_blocked", [0.0, ""])
    for f in (transit._through, transit._line_stops, transit._stops_near):
        f.cache_clear()
    yield calls
    for f in (transit._through, transit._line_stops, transit._stops_near):
        f.cache_clear()


def test_direct_bus_must_run_in_the_right_direction(bus_api):
    assert transit.buses(HAEUNDAE, JAGALCHI) == ([{"no": "1003", "from": "해운대역", "to": "자갈치역", "stops": 2}], "")


def test_bus_api_without_permission_is_asked_once(bus_api, monkeypatch):
    calls = []

    def denied(url, params):
        calls.append(url)
        raise public_api.ApiError("HTTP 403")
    monkeypatch.setattr(public_api, "_get", denied)
    for _ in range(3):
        lines, why = transit.buses(HAEUNDAE, JAGALCHI)
        assert lines == [] and "활용 신청 전" in why
    assert len(calls) == 1


# ---------- 그래프 ----------

TRIP = {**FULL, "destination": "강릉", "destination_lat": 37.75, "destination_lon": 128.88, "budget_krw": 1000000, "party_size": 2}


def plan(llm, name, **request):
    graph = build_graph(llm)
    return graph, graph.invoke({"request": "x", **request}, run_config(name))


def test_agent_compares_every_ride_and_sees_no_private_names():
    llm = FakeLLM({**TRIP, "origin": "비밀동 우리집", "origin_lat": 37.5547, "origin_lon": 126.9707}, research=good_research)
    _, state = plan(llm, "a")
    found = state["transit"]
    rides = [str(n) for n, i in enumerate(state["itinerary"]) if n and i["travel_cost"]]
    assert [x["leg"] for x in found["legs"]] == ["go", *rides, "back"]
    assert {o["way"] for o in found["legs"][0]["options"]} == {"subway", "rail", "taxi"}
    sent = json.dumps(llm.rides, ensure_ascii=False)
    assert "비밀동" not in sent and "호선" not in sent and "126.97" not in sent
    assert found["cost"] <= found["base"] + TRIP["budget_krw"] - state["cost_sum"]


def test_car_trip_skips_the_agent():
    llm = FakeLLM({**TRIP, "transport": "car"}, research=good_research)
    _, state = plan(llm, "b")
    assert not state.get("transit") and "TransitAdvice" not in llm.calls


def test_plan_survives_when_the_agent_fails():
    def broken(data):
        raise RuntimeError("no answer")
    llm = FakeLLM({**TRIP, "origin": "서울", "origin_lat": 37.55, "origin_lon": 126.97}, research=good_research)
    llm.ride = broken
    _, state = plan(llm, "c")
    assert state["response"] and all(x["best"] and x["reason"] for x in state["transit"]["legs"])


def test_accepted_edit_is_compared_again_but_a_rejected_one_is_not():
    # 출발지를 알아 늘 견줄 구간이 있다
    llm = FakeLLM({**TRIP, "origin": "서울", "origin_lat": 37.55, "origin_lon": 126.97}, research=good_research, edits=[edit(change("relax", day=1)), edit(conditions={"party_size": 1})])
    graph, state = plan(llm, "d")
    first = state["transit"]
    graph.invoke({"message": "느긋하게", "decision": None}, run_config("d"))
    state = graph.invoke(Command(resume="reject"), run_config("d"))
    assert state["transit"] == first and len(llm.rides) == 1
    graph.invoke({"message": "혼자", "decision": None}, run_config("d"))
    state = graph.invoke(Command(resume="apply"), run_config("d"))
    assert len(llm.rides) == 2 and state["transit"]["base"] < first["base"]


def test_unknown_choice_from_the_model_is_replaced():
    llm = FakeLLM({**TRIP, "origin": "서울", "origin_lat": 37.55, "origin_lon": 126.97}, research=good_research)
    llm.ride = lambda data: TransitAdvice(summary="요약", legs=[LegChoice(leg="99", way="taxi", reason="x")])
    _, state = plan(llm, "e")
    assert "99" not in {x["leg"] for x in state["transit"]["legs"]} and state["transit"]["note"] != "요약"
    assert transit.render(state["transit"]).count("추천") >= len(state["transit"]["legs"])
