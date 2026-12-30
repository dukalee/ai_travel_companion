from langgraph.types import Command

from travel_harness import nodes
from travel_harness.config import MAX_CLARIFY
from travel_harness.graph import build_graph, run_config

from .fakes import FULL, FakeLLM


def run(llm, text="가온시 1박 2일", thread="t", log=None):
    graph = build_graph(llm, log=log)
    return graph, graph.invoke({"request": text}, run_config(thread))


def test_normal_trip_passes_validation_and_drops_unknown_ids():
    log = []
    _, result = run(FakeLLM(), log=log)
    assert result["violations"] == []
    assert result["cost_sum"] <= 200000
    assert "zz99" not in result["response"] and "지어낸" not in result["response"]
    assert all("zz99" != p["id"] for p in result["pool"])
    assert set(result["candidates"]) == {"attractions", "restaurants", "hotels", "activities"}
    assert [e["node"] for e in log].count("join") == 1


def test_day_trip_skips_hotel_agent():
    _, result = run(FakeLLM({**FULL, "days": 1}))
    assert "hotels" not in result["candidates"]


def test_missing_budget_interrupts_then_resumes():
    llm = FakeLLM({**FULL, "budget_krw": None}, FULL)
    graph, result = run(llm)
    assert result["__interrupt__"][0].value["missing"] == ["budget_krw"]
    result = graph.invoke(Command(resume="예산 20만원"), run_config("t"))
    assert "__interrupt__" not in result and result["violations"] == []


def test_asks_one_missing_condition_at_a_time_in_order():
    empty = {**FULL, "start_date": None, "days": None, "budget_krw": None}
    llm = FakeLLM(empty, {**empty, "start_date": "2027-01-09"}, {**FULL, "budget_krw": None}, FULL)
    graph, result = run(llm, "가온시")
    for answer in ["1월 9일", "1박 2일", "20만원"]:
        assert "__interrupt__" in result
        result = graph.invoke(Command(resume=answer), run_config("t"))
    assert "__interrupt__" not in result
    assert [a["ask"] for a in llm.asked] == ["시작일, 몇 박 며칠인지", "몇 박 며칠인지", "일행 전체 예산(원)"]
    assert all("missing" not in a for a in llm.asked)  # 나머지 항목은 LLM에 넘기지 않는다


def test_question_is_written_by_the_llm_from_what_is_known():
    llm = FakeLLM({**FULL, "budget_krw": None}, FULL)
    graph, result = run(llm, "가온시 1박 2일")
    assert result["__interrupt__"][0].value["question"] == "좋아요! 일행 전체 예산(원)은 어떻게 할까요?"
    asked = llm.asked[0]
    assert asked["conversation"] == "가온시 1박 2일"
    assert asked["known"]["목적지"] == "가온시"
    graph.invoke(Command(resume="20만원"), run_config("t"))
    assert llm.calls.count("FollowUp") == 1  # 답을 받고 재개할 때 질문을 다시 만들지 않는다


def test_fictional_test_city_is_not_offered_to_the_user(monkeypatch):
    sent = []
    real = nodes.ask
    monkeypatch.setattr(nodes, "ask", lambda llm, schema, messages, *a, **k: (
        sent.append(messages[0][1]) if schema.__name__ == "FollowUp" else None, real(llm, schema, messages, *a, **k))[1])
    run(FakeLLM({**FULL, "destination": None}))
    assert "이천" in sent[0] and "가온시" not in sent[0]


def test_conversation_keeps_both_sides_so_short_answers_make_sense():
    graph, _ = run(FakeLLM({**FULL, "budget_krw": None}, FULL), "가온시 1박 2일")
    result = graph.invoke(Command(resume="응, 그걸로"), run_config("t"))
    assert result["request"] == "가온시 1박 2일\n안내원: 좋아요! 일행 전체 예산(원)은 어떻게 할까요?\n사용자: 응, 그걸로"


def test_keeps_talking_until_conditions_are_filled():
    graph, result = run(FakeLLM(*[{**FULL, "destination": None}] * 9, FULL))
    for _ in range(9):
        assert "__interrupt__" in result
        result = graph.invoke(Command(resume="아직 고민 중"), run_config("t"))
    assert "__interrupt__" not in result and result["violations"] == []


def test_conversation_has_a_safety_limit():
    graph, result = run(FakeLLM({**FULL, "destination": None}))
    for _ in range(MAX_CLARIFY):
        assert "__interrupt__" in result
        result = graph.invoke(Command(resume="몰라"), run_config("t"))
    assert "__interrupt__" not in result
    assert "destination" in result["response"] or "목적지" in result["response"]


def test_closed_museum_day_never_appears_as_violation():
    _, result = run(FakeLLM({**FULL, "start_date": "2027-01-11"}))
    assert result["violations"] == []
    day_one = [i["place_id"] for i in result["itinerary"] if i["day"] == 1]
    assert not {"a01", "a04"} & set(day_one)


def test_impossible_budget_ends_infeasible_after_two_replans():
    log = []
    _, result = run(FakeLLM({**FULL, "budget_krw": 10000}), log=log)
    assert result["retry_count"] == 3
    assert [e["node"] for e in log].count("optimize_route") == 6  # 플래너 3번, 코드 3번
    assert "예산" in result["response"]


def test_unknown_city_is_infeasible():
    _, result = run(FakeLLM({**FULL, "destination": "없는시"}))
    assert "없는시" in result["response"] and "찾지 못했습니다" in result["response"]


def meals_per_day(result):
    days = {}
    for item in result["itinerary"]:
        days[item["day"]] = days.get(item["day"], 0) + (item["domain"] == "restaurants")
    return days


def test_tight_budget_swaps_in_cheaper_places_without_dropping_meals():
    _, result = run(FakeLLM({**FULL, "budget_krw": 120000}))
    assert result["violations"] == [] and result["cost_sum"] <= 120000
    assert meals_per_day(result) == {1: 2, 2: 2}


def test_budget_below_hotel_plus_meals_is_infeasible_not_meal_less():
    _, result = run(FakeLLM({**FULL, "budget_krw": 90000}))  # 최소 비용은 94,000원
    assert "예산" in result["response"] and "1일차" not in result["response"]


def test_three_day_trip_has_enough_sample_data():
    _, result = run(FakeLLM({**FULL, "days": 3, "budget_krw": 1000000}))
    assert result["violations"] == []
    assert meals_per_day(result) == {1: 2, 2: 2, 3: 2}
