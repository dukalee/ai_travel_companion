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


def test_named_place_without_data_is_left_out_and_told():
    _, result = run(FakeLLM({**FULL, "must_visit": ["없는 놀이공원", "유람선"]}))
    assert result["violations"] == [] and "x02" in visited(result)  # 나머지로 일정을 짠다
    assert result["constraints"]["not_found"] == ["없는 놀이공원"] and "위치나 영업시간을 확인하지 못해 뺀 곳: 없는 놀이공원" in result["response"]


def test_named_place_that_exists_but_does_not_fit_still_fails_with_the_reason():
    _, result = run(FakeLLM({**FULL, "budget_krw": 1000, "must_visit": ["유람선"]}))
    assert "itinerary" in result and result["violations"] and not result["constraints"]["not_found"]


def test_unknown_city_lists_supported_cities():
    _, result = run(FakeLLM({**FULL, "destination": "부산"}))
    assert "부산" in result["response"] and "가온시" in result["response"]
