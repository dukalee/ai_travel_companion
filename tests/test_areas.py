"""'해운대 가고 싶어'처럼 동네 이름만 말해도 그 동네로 가는지."""
from travel_harness import public_api as api
from travel_harness import nodes, tools

from .fakes import FULL, FakeLLM, place
from .test_graph import run
from .test_public_api import TRIP, portal  # noqa: F401
from .test_planner import ICHEON

SEOLBONG = {"name": "설봉", "lat": 37.277, "lon": 127.4298}
BEACH = {"name": "해운대", "lat": 37.79, "lon": 128.91}


def test_plan_goes_to_the_area_the_user_named():
    _, result = run(FakeLLM({**ICHEON, "must_visit": ["설봉"], "areas": [SEOLBONG]}))
    c = result["constraints"]
    assert result["violations"] == [] and c["must_visit"] == [] and [a["name"] for a in c["areas"]] == ["설봉"]  # 같은 이름이면 동네로 읽는다
    assert tools.area_sights(result["itinerary"], SEOLBONG)
    assert dict(nodes.facts(c))["도착지"] == "이천 (설봉 쪽)"


def test_city_name_is_not_an_area():
    _, result = run(FakeLLM({**ICHEON, "areas": [{"name": "이천시", "lat": 37.27, "lon": 127.43}]}))
    assert result["constraints"]["areas"] == []


def test_area_with_nothing_known_is_left_out_and_told():
    _, result = run(FakeLLM({**FULL, "areas": [{"name": "먼섬", "lat": 33.0, "lon": 126.0}]}))
    assert result["violations"] == [] and result["constraints"]["not_found"] == ["먼섬 쪽"] and "먼섬 쪽" in result["response"]


def test_missing_area_is_a_violation():
    c = {**FULL, "areas": [BEACH], "start_time": "09:00", "end_time": "21:00"}
    _, result = run(FakeLLM(FULL))
    assert "area" in [v["type"] for v in tools.validate_plan(result["itinerary"], c)]


def test_places_are_looked_up_inside_the_area(portal):  # noqa: F811
    fake = portal()
    run(FakeLLM({**TRIP, "areas": [BEACH]}))
    asked = [p for op, p in fake.calls if op == "locationBasedList2" and p["radius"] == tools.AREA_KM * 1000]
    assert {p["contentTypeId"] for p in asked} == {12, 14, 28} and all((p["mapX"], p["mapY"]) == (BEACH["lon"], BEACH["lat"]) for p in asked)


def test_unknown_position_falls_back_to_name_and_address():
    area = {"name": "해운대", "lat": None, "lon": None}
    assert tools.in_area({"name": "동백섬", "address": "부산광역시 해운대구 우동"}, area) and not tools.in_area({"name": "태종대"}, area)


def test_closed_place_is_swapped_for_another_one_in_the_same_area():
    pool = [{**place(n, "attractions", k), "id": n} for k, n in enumerate(("가", "나"))]
    c = {**FULL, "areas": [{"name": "동네", "lat": 37.75, "lon": 128.87}]}
    item = {**pool[0], "place_id": "가", "day": 1}
    closed = [{"type": "closed", "place_id": "가", "detail": "휴무"}]
    assert tools.must_ids(pool, c) == {"가"} and tools.exclusions(closed, [item], pool, c, []) == ["가"]
    assert tools.exclusions(closed, [item], pool[:1], c, []) == []  # 하나뿐이면 지킨다
