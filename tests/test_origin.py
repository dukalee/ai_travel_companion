"""내 위치에서 여행지까지 오가는 시간과 요금."""
import json
import threading
import urllib.error

import pytest

from travel_harness import edit as editing
from travel_harness import tools, web
from travel_harness.graph import build_graph, run_config

from .fakes import FULL, FakeLLM, change
from .test_web import post

SEOUL, BUSAN = {"lat": 37.57, "lon": 126.98}, {"lat": 35.18, "lon": 129.08}
ICHEON = {**FULL, "destination": "이천", "budget_krw": 1000000}


def run(device, **trip):
    llm = FakeLLM({**ICHEON, **trip})
    state = build_graph(llm).invoke({"request": "x", "origin": device}, run_config("origin"))
    return llm, state


def test_estimate_grows_with_distance_and_joins_local_travel():
    near, far = tools.transfer("이천", SEOUL, tools.city_center("이천")), tools.transfer("이천", BUSAN, tools.city_center("이천"))
    assert 60 < near["minutes"] < 120 and near["fare"] < far["fare"] and far["minutes"] > near["minutes"]
    here = {"lat": 37.0, "lon": 127.0}
    edge = [tools.transfer("x", here, {"lat": 37.0 + km / 111.19, "lon": 127.0}) for km in (19.9, 20.1)]
    assert abs(edge[0]["minutes"] - edge[1]["minutes"]) <= 4  # 시내 계산과 장거리 계산이 크게 어긋나지 않는다


def test_no_estimate_without_origin_or_center_or_when_too_far():
    assert tools.transfer("이천", None, SEOUL) is None
    assert tools.transfer("이천", SEOUL, None) is None
    assert tools.transfer("도쿄", SEOUL, {"lat": 35.68, "lon": 139.77}) is None
    assert tools.transfer("가온시", SEOUL, BUSAN) is None  # 가상 도시


@pytest.mark.parametrize("origin", [SEOUL, BUSAN])
@pytest.mark.parametrize("day", range(11, 18))
@pytest.mark.parametrize("days", [2, 3])
def test_plan_leaves_room_for_both_ways(origin, day, days):
    _, state = run(origin, start_date=f"2027-01-{day}", days=days)
    assert state["violations"] == [], state["response"]
    c, items = state["constraints"], state["itinerary"]
    away = c["transfer"]["minutes"]
    first = tools._minutes(items[0]["start"]) - items[0]["travel_min"]
    last = max(tools._minutes(i["end"]) for i in items if i["day"] == days)
    assert first >= tools._minutes(c["start_time"]) + away
    assert last + away <= tools._minutes(c["end_time"])
    assert state["cost_sum"] == tools.sum_cost(items) + 2 * c["transfer"]["fare"]


def test_round_trip_fare_counts_toward_the_budget():
    c = {**ICHEON, **tools.defaults(), "transfer": {"minutes": 90, "fare": 30000, "km": 50}, "party_size": 2}
    pool = [p for d in tools.DOMAINS for p in tools.search_places("이천", d)]
    items = tools.schedule(pool, c, [])
    local = tools.sum_cost(items)
    assert tools.trip_cost(items, c) == local + 120000
    over = [v for v in tools.validate_plan(items, {**c, "budget_krw": local + 119999}) if v["type"] == "budget"]
    assert "왕복 교통비 120,000원" in over[0]["detail"]
    assert not [v for v in tools.validate_plan(items, {**c, "budget_krw": local + 120000}) if v["type"] == "budget"]


def test_day_trip_too_far_says_why():
    _, state = run({"lat": 33.5, "lon": 126.5}, days=1)
    assert "당일로 다녀올 수 없습니다" in state["response"]


def test_editing_keeps_the_round_trip():
    _, state = run(SEOUL)
    c = state["constraints"]
    new = editing.revise(state["itinerary"], editing.all_places(state["pool"], c), c, {
        "changes": [change("relax").model_dump()], "conditions": {}, "constraints": c})
    assert new["constraints"]["transfer"] == c["transfer"] and new["violations"] == []


def test_location_never_reaches_the_llm(monkeypatch):
    sent, real = [], FakeLLM.with_structured_output

    def spy(self, schema, **options):
        model = real(self, schema, **options)
        invoke = model.invoke
        model.invoke = lambda messages: (sent.append(json.dumps(messages, ensure_ascii=False)), invoke(messages))[1]
        return model
    monkeypatch.setattr(FakeLLM, "with_structured_output", spy)
    run({"lat": 37.5712, "lon": 126.9834})
    assert sent and not any("37.5712" in m or "126.9834" in m for m in sent)


def test_typed_origin_is_located_and_named():
    _, state = run(None, origin="부산", origin_lat=35.18, origin_lon=129.08)
    assert state["constraints"]["transfer"]["name"] == "부산" and state["origin"]["name"] == "부산"
    assert "부산에서 오가는 이동" in state["response"] and state["violations"] == []


def test_typed_origin_that_cannot_be_located_is_left_out():
    _, state = run(None, origin="우리 집")
    assert state["constraints"]["transfer"] is None and state["violations"] == []


def test_device_location_is_used_unless_another_place_is_said():
    _, state = run(SEOUL, origin="내 위치", origin_lat=36.0, origin_lon=128.0)
    assert state["constraints"]["transfer"]["name"] == "내 위치" and state["origin"] == SEOUL
    _, state = run(SEOUL, origin="부산", origin_lat=35.18, origin_lon=129.08)
    assert state["constraints"]["transfer"]["name"] == "부산"


def test_origin_can_change_while_still_talking():
    from langgraph.types import Command
    first = {**ICHEON, "budget_krw": None, "origin": "부산", "origin_lat": 35.18, "origin_lon": 129.08}
    graph = build_graph(FakeLLM(first, {**ICHEON, "origin": "서울", "origin_lat": 37.57, "origin_lon": 126.98}))
    graph.invoke({"request": "x"}, run_config("talk"))
    state = graph.invoke(Command(resume="아니 서울에서"), run_config("talk"))
    assert state["constraints"]["transfer"]["name"] == "서울"


@pytest.fixture
def base():
    server = web.make_server(FakeLLM(ICHEON), port=0)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_address[1]}"
    server.shutdown()
    server.server_close()


def test_web_takes_origin_and_returns_the_transfer(base):
    _, done = post(base + "/api/trip", {"text": "이천", "origin": SEOUL})
    assert done["trip"]["transfer"]["minutes"] > 60
    _, done = post(base + "/api/trip", {"text": "이천"})
    assert done["trip"]["transfer"] is None


@pytest.mark.parametrize("origin", ["서울", {"lat": 37}, {"lat": 999, "lon": 0}, {"lat": "nan", "lon": 0}, [1, 2]])
def test_web_rejects_a_bad_origin(base, origin):
    with pytest.raises(urllib.error.HTTPError) as error:
        post(base + "/api/trip", {"text": "이천", "origin": origin})
    assert error.value.code == 400
