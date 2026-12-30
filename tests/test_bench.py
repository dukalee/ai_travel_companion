"""벤치마크 자체의 시험. 채점이 틀린 일정을 잡아내는지 본다."""
from travel_harness import bench, tools

from .fakes import FULL, FakeLLM
from .test_graph import run
from .test_planner import fixed_route

TRIP = {**FULL, "destination": "이천", "budget_krw": 1000000, "want_to_eat": ["한식"]}
CASE = {"name": "x", "city": "이천", "opening": "이천", "answers": {}, "expect": {"days": 2, "party_size": 9}, "must": ["없는 곳"]}


def test_grading_finds_what_is_wrong():
    _, r = run(FakeLLM({**TRIP, "start_time": "10:00"}, route=fixed_route((["ic11", "ic12", "ic14"], "ic25", "ic27"), (["ic17", "ic13", "ic15"], "ic24", "ic26"))))
    good = bench.grade(r["itinerary"], r["pool"], r["constraints"], {})
    assert good["faults"] == [] and good["wishes"] == 100
    late = [{**i, "start": "23:10", "end": "23:50"} if i["domain"] == "restaurants" else i for i in r["itinerary"]]
    assert any("영업시간" in f for f in bench.broken(late, r["constraints"]))
    assert "예산" in bench.broken(r["itinerary"], {**r["constraints"], "budget_krw": 1000})
    assert "1일차 끼니" in bench.broken([i for i in r["itinerary"] if i["domain"] != "restaurants"], r["constraints"])
    bad = bench.grade(r["itinerary"], r["pool"], r["constraints"], CASE)
    assert bad["missed"] == ["없는 곳 방문"] and bad["score"] < good["score"]


def test_runs_a_conversation_and_writes_a_report():
    row = bench.run_case(FakeLLM({**TRIP, "budget_krw": None, "confirmed": False}, {**TRIP, "confirmed": False}), CASE)
    assert row["asked"] == ["budget_krw", "확인"] and row["confirmed"] and row["made"], row
    assert row["wrong"] == {"party_size": 1} and row["planner"]["score"] and row["code"]["score"]
    assert "| x |" in bench.report([row, {"name": "y", "seconds": 1, "error": "멈춤"}])


def test_every_scenario_answers_every_topic():
    from travel_harness.nodes import REQUIRED
    for case in bench.SCENARIOS:
        assert set(case["answers"]) == set(REQUIRED) - {"destination", "days"}, case["name"]
        assert case["city"] in case["opening"] and tools.DOMAINS
