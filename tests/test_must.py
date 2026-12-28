from .fakes import FULL, FakeLLM
from .test_graph import run


def visited(result):
    return {i["place_id"] for i in result["itinerary"]}


def test_destination_with_extra_words_maps_to_a_known_city():
    _, result = run(FakeLLM({**FULL, "destination": "가온"}))
    assert result["constraints"]["destination"] == "가온시" and result["violations"] == []


def test_named_place_is_always_in_the_plan():
    _, result = run(FakeLLM({**FULL, "must_visit": ["유람선"]}))
    assert result["violations"] == [] and "x02" in visited(result)


def test_activities_are_not_crowded_out_by_attractions():
    _, result = run(FakeLLM({**FULL, "budget_krw": 1000000}))
    assert any(i["domain"] == "activities" for i in result["itinerary"])


def test_budget_never_drops_the_named_place():
    _, result = run(FakeLLM({**FULL, "budget_krw": 130000, "must_visit": ["도자기 체험"]}))
    assert result["violations"] == [] and "x01" in visited(result)


def test_unknown_named_place_is_reported():
    _, result = run(FakeLLM({**FULL, "must_visit": ["없는 놀이공원"]}))
    assert "없는 놀이공원" in result["response"]


def test_unknown_city_lists_supported_cities():
    _, result = run(FakeLLM({**FULL, "destination": "부산"}))
    assert "부산" in result["response"] and "가온시" in result["response"]
