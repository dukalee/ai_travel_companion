import json

from travel_harness import tools

from .fakes import FULL, SOURCE, FakeLLM, good_research, place
from .test_graph import run

GANGNEUNG = {**FULL, "destination": "강릉", "budget_krw": 1000000}


def test_unknown_city_is_researched_then_planned():
    log, llm = [], FakeLLM(GANGNEUNG, research=good_research)
    _, result = run(llm, log=log)
    assert result["violations"] == [], result["response"]
    assert llm.calls.count("Research") == 4  # 관광지·식당·숙소·액티비티
    assert [e["node"] for e in log].count("verify_sources") == 1
    assert all(i["source_url"] == SOURCE for i in result["itinerary"])


def test_research_uses_web_search_and_other_calls_do_not():
    llm = FakeLLM(GANGNEUNG, research=good_research)
    run(llm)
    for name, options in zip(llm.calls, llm.options):
        used = [t["type"] for t in options.get("tools", [])]
        assert used == (["web_search"] if name == "Research" else [])


def test_second_request_reuses_saved_research():
    run(FakeLLM(GANGNEUNG, research=good_research))
    llm = FakeLLM(GANGNEUNG, research=good_research)
    _, result = run(llm)
    assert "Research" not in llm.calls and result["violations"] == []


def test_old_places_are_kept_and_not_searched_again(research_dir):
    run(FakeLLM(GANGNEUNG, research=good_research))
    for path in research_dir.glob("*.json"):
        saved = json.loads(path.read_text("utf-8"))
        old = [{**p, "checked_at": "2020-01-01"} for p in saved["places"]]
        path.write_text(json.dumps({**saved, "researched_at": "2020-01-01", "places": old}), "utf-8")
    llm = FakeLLM(GANGNEUNG, research=good_research)
    _, result = run(llm)
    assert result["violations"] == [] and {j["domain"] for j in llm.jobs} <= {"restaurants"}  # 평점만 다시 찾는다
    assert result["known"]["recheck"]["unconfirmed"] and "1월 1일에 확인한 정보" in result["response"]


def test_known_city_is_not_researched():
    for city in ("가온시", "이천"):
        llm = FakeLLM({**FULL, "destination": city, "budget_krw": 1000000})
        run(llm)
        assert llm.calls.count("Research") == (city == "이천")  # 음식을 맡겼으므로 평점만 찾는다
        assert not llm.jobs or llm.jobs[0]["rated"]


def test_unknown_named_place_in_known_city_is_looked_up():
    llm = FakeLLM({**FULL, "destination": "이천", "budget_krw": 1000000, "must_visit": ["새로운 체험관"]},
                  research=lambda job: [place(n, "activities", lat=37.27, lon=127.43) for n in job["names"]])
    _, result = run(llm)
    assert llm.calls.count("Research") == 2  # 새 장소, 식당 평점
    assert "새로운 체험관" in {i["name"] for i in result["itinerary"]}


def test_nothing_found_on_the_web_ends_infeasible():
    _, result = run(FakeLLM(GANGNEUNG))
    assert "강릉" in result["response"] and "itinerary" not in result


def verify(*places, sources=(SOURCE,)):
    return tools.verify_research("강릉", {"attractions": {"places": list(places), "sources": list(sources)}})


def reasons(*places, **kw):
    return [d["reason"] for d in verify(*places, **kw)["dropped"]]


def test_place_whose_source_was_never_opened_is_dropped():
    assert reasons(place("가짜", "attractions", source_url="https://made.up/x")) == ["출처가 실제 검색 결과에 없음"]


def test_places_missing_facts_are_dropped():
    assert reasons(place("a", "attractions", lat=None)) == ["좌표 없음"]
    assert reasons(place("b", "attractions", price_krw=None)) == ["요금 없음"]
    assert reasons(place("c", "attractions", open=None)) == ["운영시간 없음"]
    assert reasons(place("d", "attractions", permanently_closed=True)) == ["폐업"]


def test_place_far_from_the_others_is_dropped():
    near = [place(f"n{n}", "attractions", n) for n in range(4)]
    assert reasons(*near, place("먼 곳", "attractions", lat=35.1, lon=129.0)) == ["다른 장소들과 너무 멂"]


def test_seasonal_hours_use_the_narrowest_range():
    kept = verify(place("선교장", "attractions", open="09:00 (하절기) / 10:00 (동절기)",
                        close="18:00 (하절기) / 17:00 (동절기)"))["kept"]
    assert (kept[0]["open"], kept[0]["close"]) == ("10:00", "17:00")


def test_closing_after_midnight_is_cut_to_the_same_day():
    for close in ("24:00", "02:00"):
        assert verify(place("야시장", "attractions", open="17:00", close=close))["kept"][0]["close"] == "23:59"


def test_city_name_cannot_escape_the_research_folder(research_dir):
    tools.save_research("../../밖", verify(place("a", "attractions"))["kept"], {})
    assert [p.parent for p in research_dir.rglob("*.json")] == [research_dir]


def without_hotels(job):
    return [] if job["domain"] == "hotels" else good_research(job)


def test_overnight_trip_without_lodging_is_not_a_success():
    _, result = run(FakeLLM(GANGNEUNG, research=without_hotels))
    assert "숙소" in result["response"] and "1일차 (" not in result["response"]


def test_domain_with_nothing_confirmed_is_searched_again_next_time():
    run(FakeLLM(GANGNEUNG, research=without_hotels))
    llm = FakeLLM(GANGNEUNG, research=good_research)
    _, result = run(llm)
    assert llm.calls.count("Research") == 1 and result["violations"] == []


def test_estimated_location_is_kept_and_marked():
    _, result = run(FakeLLM(GANGNEUNG, research=lambda job: [
        {**p, "location_estimated": True} for p in good_research(job)]))
    assert result["violations"] == []
    assert all(i["location_estimated"] for i in result["itinerary"])
