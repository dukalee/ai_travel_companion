"""'액티비티 추천해 줘'에 공공 API로 찾은 곳을 카드로 답한다."""
import pytest
from langgraph.types import Command

from travel_harness import config
from travel_harness.graph import build_graph, run_config

from .fakes import FULL, FakeLLM, edit, good_research
from .test_public_api import portal  # noqa: F401

ASK = {"kind": "activities", "wants": []}
CITY = {**FULL, "destination": "강릉", "budget_krw": 1000000}
ASKING = {**CITY, "origin": None, "confirmed": False, "suggest": ASK, "want_to_do": [], "pace": None,
          "destination_lat": 37.75, "destination_lon": 128.87}


@pytest.fixture(autouse=True)
def free_only(monkeypatch):
    monkeypatch.setattr(config, "WEB_SEARCH_ON", False)


def asked(result):
    return result["__interrupt__"][0].value


def talk(llm):
    graph = build_graph(llm)
    return graph, graph.invoke({"request": "강릉 액티비티 추천해줘"}, run_config("s"))


def test_cards_come_from_the_api_and_the_talk_goes_on(portal):  # noqa: F811
    portal()
    llm = FakeLLM(ASKING)
    _, result = talk(llm)
    value = asked(result)
    assert 1 <= len(value["suggestions"]) <= 3 and not value["ready"]
    for card in value["suggestions"]:
        assert "공공" in card["name"] and card["address"] == "부산광역시 해운대구 1"
        assert card["what"] and card["source"] == "한국관광공사" and card["from_center_km"] is not None
    assert "출발지" in value["question"] and value["missing"][0] == "origin"
    assert "FollowUp" not in llm.calls  # 추천과 다음 질문을 한 번에 한다


def test_the_model_cannot_add_a_place_or_change_values(portal):  # noqa: F811
    portal()
    _, result = talk(FakeLLM(ASKING))
    names = {c["name"] for c in asked(result)["suggestions"]}
    assert names and all("공공" in n for n in names)  # 모델이 지어낸 zz99는 버린다


def test_fit_is_ordered_and_left_out_without_any_known_taste(portal):  # noqa: F811
    portal()
    _, result = talk(FakeLLM(ASKING))
    assert {c["fit"] for c in asked(result)["suggestions"]} == {None}
    _, result = talk(FakeLLM({**ASKING, "companions": ["6살 아이"]}))
    assert [c["fit"] for c in asked(result)["suggestions"]] == ["high", "high", "low"]


def test_asking_for_suggestions_is_not_leaving_it_to_us(portal):  # noqa: F811
    portal()
    _, result = talk(FakeLLM(ASKING))
    assert "want_to_do" in asked(result)["missing"]


def test_asking_again_shows_other_places(portal):  # noqa: F811
    portal()
    graph, first = talk(FakeLLM(ASKING))
    again = graph.invoke(Command(resume="다른 것도 보여줘"), run_config("s"))
    before, after = ({c["name"] for c in asked(r)["suggestions"]} for r in (first, again))
    assert before and after and not before & after
    assert "보여 준 추천 목록" in again["request"]


def test_picked_place_becomes_a_must_visit(portal):  # noqa: F811
    portal()
    graph, first = talk(FakeLLM(ASKING, {**CITY, "must_visit": ["공공28-0"], "want_to_do": None, "confirmed": False}))
    result = graph.invoke(Command(resume="공공28-0 일정에 넣어 주세요"), run_config("s"))
    assert asked(result)["ready"] and not asked(result)["suggestions"]  # 하고 싶은 것을 다시 묻지 않는다


def test_saved_places_are_used_when_the_api_fails(portal):  # noqa: F811
    portal(broken=("locationBasedList2",))
    _, result = talk(FakeLLM({**ASKING, "destination": "이천"}))
    cards = asked(result)["suggestions"]
    assert cards and {c["source"] for c in cards} == {"저장된 장소"} and all(c["open"] for c in cards)


def test_nothing_found_is_said_plainly(portal):  # noqa: F811
    portal(listed=0)
    llm = FakeLLM({**ASKING, "destination": "없는시"})
    _, result = talk(llm)
    assert asked(result)["suggestions"] == [] and "찾지 못했습니다" in asked(result)["question"]
    assert "Suggestions" not in llm.calls


def test_after_the_plan_suggestions_do_not_change_it():
    llm = FakeLLM(FULL, research=good_research, edits=[edit(action="suggest", suggest={"kind": "attractions", "wants": []})])
    graph = build_graph(llm)
    plan = graph.invoke({"request": "x"}, run_config("s"))
    result = graph.invoke({"message": "볼거리 추천해줘", "decision": None}, run_config("s"))
    assert result["suggestions"] and all(c["near"]["day"] for c in result["suggestions"])
    assert result["itinerary"] == plan["itinerary"] and "__interrupt__" not in result
    assert "보여 준 추천 목록" in result["talk"][-1]["text"]
