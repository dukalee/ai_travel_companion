"""내 장소 데이터: 계속 보관하고, 먼저 쓰고, 오래된 곳만 다시 확인한다."""
import json
from datetime import date, timedelta

import pytest
from langgraph.types import Command

from travel_harness import config, my_data, names, place_info, public_api, store, suggest, tools, webpage
from travel_harness.demo import TOPICS, DemoLLM
from travel_harness.graph import build_graph, run_config
from travel_harness.nodes import GO, REQUIRED

from .fakes import FULL, FakeLLM, good_research, place
from .test_public_api import TRIP, Portal
from .test_graph import run

CITY = "강릉"
TRIP_TO = {**FULL, "destination": CITY, "preferences": []}


def ago(days):
    return (date.today() - timedelta(days=days)).isoformat()


def keep(research_dir, days, *places, **changes):
    """days일 전에 확인한 것으로 저장한다."""
    found = tools.verify_research(CITY, {p["domain"]: {"places": [q for q in places if q["domain"] == p["domain"]], "sources": [p["source_url"]]} for p in places})
    tools.save_research(CITY, [{**p, **changes} for p in found["kept"]], {})
    for path in research_dir.glob("*.json"):
        saved = json.loads(path.read_text("utf-8"))
        path.write_text(json.dumps({**saved, "places": [{**p, "checked_at": ago(days)} for p in saved["places"]]}), "utf-8")
    return {p["name"]: p["id"] for p in found["kept"]}


def stored(name):
    return next(p for p in tools.load_research(CITY)["places"] if p["name"] == name)


def answer(monkeypatch, **values):
    monkeypatch.setenv("TOUR_API_KEY", "k")
    asked = []
    monkeypatch.setattr(public_api, "again", lambda city, p: asked.append(p["name"]) or place(p["name"], p["domain"], **values))
    monkeypatch.setattr(public_api, "closed_restaurants", lambda city, food: ([], ""))
    return asked


@pytest.mark.parametrize("domain, fresh", [("hotels", 7), ("restaurants", 30), ("attractions", 90), ("activities", 90)])
def test_each_kind_has_its_own_limit(research_dir, domain, fresh):
    keep(research_dir, fresh, place("a", domain))
    assert my_data.known(TRIP_TO)["stale"] == []
    keep(research_dir, fresh + 1, place("b", domain))
    assert len(my_data.known(TRIP_TO)["stale"]) == 2


def test_adding_a_place_does_not_change_the_date_of_the_others(research_dir):
    keep(research_dir, 200, place("옛것", "attractions"))
    new = tools.verify_research(CITY, {"attractions": {"places": [place("새것", "attractions", 3)], "sources": [place("x", "attractions")["source_url"]]}})
    tools.save_research(CITY, new["kept"], {"attractions": 3})
    assert stored("옛것")["checked_at"] == ago(200) and stored("새것")["checked_at"] == ago(0)


def test_places_saved_before_dates_existed_take_the_city_date(research_dir):
    keep(research_dir, 0, place("a", "attractions"))
    path = next(research_dir.glob("*.json"))
    saved = json.loads(path.read_text("utf-8"))
    del saved["places"][0]["checked_at"]
    path.write_text(json.dumps({**saved, "researched_at": "2026-01-02"}), "utf-8")
    assert stored("a")["checked_at"] == "2026-01-02" and tools.cities().count(CITY) == 1


def test_recheck_updates_values_and_date_without_searching(research_dir, monkeypatch):
    ids = keep(research_dir, 100, place("경포대", "attractions"))
    asked = answer(monkeypatch, price_krw=5000, close="17:00")
    result = my_data.recheck(CITY, list(ids.values()))
    now = stored("경포대")
    assert asked == ["경포대"] and result["changed"] == {"경포대": {"price_krw": 5000, "close": "17:00"}}
    assert (now["price_krw"], now["close"], now["checked_at"]) == (5000, "17:00", ago(0))
    assert my_data.known(TRIP_TO)["stale"] == []


def test_only_the_stale_place_is_asked_about(research_dir, monkeypatch):
    keep(research_dir, 100, place("오래된 곳", "attractions"))
    tools.save_research(CITY, tools.verify_research(CITY, {"attractions": {"places": [place("새로운 곳", "attractions", 5)], "sources": [place("x", "attractions")["source_url"]]}})["kept"], {})
    asked = answer(monkeypatch)
    my_data.recheck(CITY, my_data.known(TRIP_TO)["stale"])
    assert asked == ["오래된 곳"]


def test_closed_restaurant_is_marked_and_no_longer_used(research_dir, monkeypatch):
    ids = keep(research_dir, 40, place("문 닫은 집", "restaurants"))
    answer(monkeypatch)
    monkeypatch.setattr(public_api, "closed_restaurants", lambda city, food: (["문 닫은 집"], ""))
    assert my_data.recheck(CITY, list(ids.values()))["closed"] == ["문 닫은 집"]
    assert stored("문 닫은 집")["closed"] and tools.search_places(CITY, "restaurants") == [] and CITY not in tools.cities()


def test_unconfirmed_place_keeps_its_value_and_old_date(research_dir, monkeypatch):
    ids = keep(research_dir, 40, place("식당", "restaurants"))
    answer(monkeypatch, price_krw=1)
    monkeypatch.setattr(public_api, "closed_restaurants", lambda city, food: ([], "HTTP 500"))  # 폐업했는지 알 수 없다
    assert my_data.recheck(CITY, list(ids.values()))["unconfirmed"] == ["식당"]
    assert stored("식당")["price_krw"] == 10000 and stored("식당")["checked_at"] == ago(40)
    assert tools.search_places(CITY, "restaurants")[0]["checked_on"] == ago(40)


def test_values_from_a_homepage_are_confirmed_only_if_still_written_there(research_dir, monkeypatch):
    ids = list(keep(research_dir, 100, place("박물관", "attractions")).values())
    monkeypatch.setattr(webpage, "read", lambda url: "<p>어른 12,000원 09:00~21:00</p>")
    assert my_data.recheck(CITY, ids)["confirmed"] == []
    monkeypatch.setattr(webpage, "read", lambda url: "<p>어른 10,000원 09:00~21:00</p>")
    assert my_data.recheck(CITY, ids)["confirmed"] == ["박물관"]


def test_rechecks_are_limited_and_start_with_what_the_trip_needs(research_dir, monkeypatch):
    monkeypatch.setattr(config, "MAX_RECHECK", 2)
    ids = keep(research_dir, 100, *(place(f"곳{n}", "attractions", n) for n in range(5)))
    stale = my_data.known({**TRIP_TO, "must_visit": ["곳4"]})["stale"]
    assert len(stale) == 2 and stale[0] == ids["곳4"]


def test_named_place_we_already_know_is_not_looked_up(research_dir, monkeypatch):
    keep(research_dir, 0, place("경포대", "attractions"))
    monkeypatch.setenv("TOUR_API_KEY", "k")
    asked = []
    monkeypatch.setattr(public_api, "locate", lambda name, *a: asked.append(name) or {"place": True, "starts": True, "area": None})
    names.settle_names({**TRIP_TO, "center": {"lat": 37.7, "lon": 128.8}, "must_visit": ["경포대", "모르는 곳"]})
    assert asked == ["모르는 곳"]


def test_second_trip_to_the_same_city_makes_no_search_calls(monkeypatch):
    monkeypatch.setattr(config, "WEB_SEARCH_ON", False)
    monkeypatch.setenv("TOUR_API_KEY", "k")
    fake = Portal()
    monkeypatch.setattr(public_api, "_get", fake)
    run(FakeLLM(TRIP))
    assert fake.calls
    fake.calls.clear()
    _, result = run(FakeLLM(TRIP))
    assert fake.calls == [] and result["violations"] == [] and result["known"]["recheck"] is None


def test_suggestions_come_from_my_data_when_there_is_enough(research_dir, monkeypatch):
    monkeypatch.setenv("TOUR_API_KEY", "k")
    keep(research_dir, 0, *(place(f"체험{n}", "activities", n) for n in range(6)))
    found = suggest.look_up(TRIP_TO, {"kind": "activities", "wants": []}, [])  # conftest가 API 호출을 막아 둔다
    assert len(found["places"]) == 6


def test_new_suggestions_are_saved(monkeypatch):
    monkeypatch.setenv("TOUR_API_KEY", "k")
    monkeypatch.setattr(public_api, "_get", Portal())
    center = {"lat": 37.75, "lon": 128.87}
    suggest.look_up({**TRIP_TO, "center": center}, {"kind": "activities", "wants": []}, [])
    assert tools.search_places(CITY, "activities")


def test_popup_keeps_the_old_answer_when_a_new_look_finds_nothing(monkeypatch):
    spot = {"place_id": "w1", "name": "경포대", "domain": "attractions"}
    page = {"pages": [{"url": "u"}], "photos": [], "summary": "처음"}
    first = place_info._record(CITY, spot, lambda: page)
    assert place_info._record(CITY, spot, lambda: pytest.fail("다시 찾으면 안 된다")) == first
    assert place_info._record(CITY, spot, lambda: None, again=True) == first
    assert place_info._record(CITY, spot, lambda: {**page, "summary": "새것"}, again=True)["summary"] == "새것"


def test_knowing_the_city_does_not_skip_any_question(research_dir):
    """내 데이터는 장소를 다시 찾지 않으려고 쓸 뿐이다. 여행 조건은 아는 도시라도 처음부터 모두 묻는다."""
    run(FakeLLM({**TRIP_TO, "budget_krw": 1000000}, research=good_research))
    assert CITY in tools.cities()
    unknown = {**TRIP_TO, "origin": None, "start_date": None, "days": None, "party_size": None, "transport": None, "want_to_do": None,
               "pace": None, "want_to_eat": None, "want_to_stay": None, "budget_krw": None, "confirmed": False}
    log = []
    result = build_graph(FakeLLM(unknown), log).invoke({"request": "강릉"}, run_config("again"))
    assert result["missing"] == [k for k in REQUIRED if k != "destination"]
    assert result["__interrupt__"] and "data_lookup" not in [e["node"] for e in log]  # 장소는 조건을 확인받은 뒤에만 본다


def test_demo_asks_one_topic_at_a_time_before_planning():
    graph, at = build_graph(DemoLLM()), run_config("demo")
    result = graph.invoke({"request": "안내원: 어디로 가세요?\n사용자: 출발지: 서울, 도착지: 강릉"}, at)
    for question, _ in TOPICS:
        asked = result["__interrupt__"][0].value
        assert question in asked["question"] and not asked["ready"]
        result = graph.invoke(Command(resume="네"), at)
    assert result["__interrupt__"][0].value["ready"]
    assert graph.invoke(Command(resume=GO), at)["itinerary"]
