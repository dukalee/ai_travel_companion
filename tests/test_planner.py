"""조건 모으기, 확인받기, 숙소와 평점, 이동 수단, 플래너 에이전트."""
import pytest
from langgraph.types import Command

from travel_harness import nodes, planner, tools
from travel_harness.graph import build_graph, run_config
from travel_harness.schemas import DayRoute, Route

from .fakes import FULL, SOURCE, FakeLLM, good_research, place, simple_route
from .test_graph import run

ICHEON = {**FULL, "destination": "이천", "budget_krw": 1000000, "want_to_eat": ["한식"]}
BLANK = {k: None for k in ("origin", "start_date", "days", "party_size", "transport", "purpose", "pace", "want_to_do", "want_to_eat",
                           "want_to_stay", "budget_krw")}


def test_every_topic_is_asked_in_order_and_then_confirmed():
    said, steps = {**FULL, **BLANK, "confirmed": False}, []
    for change in ({"origin": "서울"}, {"start_date": "2027-01-09", "days": 2}, {"party_size": 2}, {"transport": "car"},
                   {"purpose": "쉬기"}, {"want_to_eat": []}, {"want_to_stay": []}, {"budget_krw": 300000}, {"confirmed": True}):
        said = {**said, **change}
        steps.append(said)
    llm = FakeLLM({**FULL, **BLANK, "confirmed": False}, *steps)
    graph, result = run(llm, "가온시")
    missing = []
    while "__interrupt__" in result:
        missing.append((result["__interrupt__"][0].value["missing"] or ["확인"])[0])
        result = graph.invoke(Command(resume="답"), run_config("t"))
    assert missing == ["origin", "start_date", "party_size", "transport", "want_to_do", "want_to_eat", "want_to_stay", "budget_krw", "확인"]
    assert result["violations"] == [] and result["constraints"]["party_size"] == 2


def test_summary_shows_what_was_understood_and_a_change_is_confirmed_again():
    first = {**ICHEON, "confirmed": False, "stay_kind": "hotel", "stay_min_stars": 4, "avoid": ["해산물"], "companions": ["6살 아이"]}
    graph, result = run(FakeLLM(first, {**first, "days": 1}, {**first, "days": 1, "confirmed": True}))
    asked = result["__interrupt__"][0].value
    for word in ("이천", "1박 2일", "4성급 이상", "호텔", "해산물", "6살 아이", "대중교통", "한식", "1,000,000원"):
        assert word in asked["question"]
    assert asked["ready"] is True
    result = graph.invoke(Command(resume="당일로 바꿔줘"), run_config("t"))
    assert "당일" in result["__interrupt__"][0].value["question"] and "숙소" not in result["__interrupt__"][0].value["question"]
    result = graph.invoke(Command(resume="응"), run_config("t"))
    assert "__interrupt__" not in result and result["violations"] == []


def test_confirm_button_does_not_depend_on_the_llm():
    graph, result = run(FakeLLM({**ICHEON, "confirmed": False}))
    assert "__interrupt__" in result
    assert "__interrupt__" not in graph.invoke(Command(resume=nodes.GO), run_config("t"))


def test_day_trip_does_not_ask_for_lodging():
    _, result = run(FakeLLM({**FULL, "days": 1, "want_to_stay": None}))
    assert "__interrupt__" not in result


# 숙소
def test_hotel_that_meets_more_wishes_is_put_first_and_the_rest_is_reported():
    llm = FakeLLM({**ICHEON, "stay_kind": "hotel", "stay_min_stars": 4, "want_to_stay": ["수영장"]})
    _, result = run(llm)
    job = next(j for j in llm.jobs if j["domain"] == "hotels")
    assert job["stay"] == {"stay_kind": "hotel", "stay_min_stars": 4, "want_to_stay": ["수영장"]}
    assert next(i["name"] for i in result["itinerary"] if i["domain"] == "hotels") != "테르메덴 카라반"
    assert set(result["unmet_wishes"]) == {"4성급 이상", "수영장"} and "호텔" not in result["unmet_wishes"]


def test_lodging_found_on_the_web_is_used_when_it_fits():
    def web(job):
        return [place("좋은 호텔", "hotels", lat=37.27, lon=127.43, stars=4, price_krw=150000, matches=["수영장"])] if job["domain"] == "hotels" else []
    _, result = run(FakeLLM({**ICHEON, "stay_min_stars": 4, "want_to_stay": ["수영장"]}, research=web))
    assert "좋은 호텔" in [i["name"] for i in result["itinerary"]] and result["unmet_wishes"] == []


def test_lodging_area_is_measured_by_distance():
    near = {"name": "설봉공원", "lat": 37.277, "lon": 127.43}
    c = {"stay_near": near}
    assert tools.stay_unmet({"name": "가까운 호텔", "lat": 37.28, "lon": 127.44}, c) == []
    assert tools.stay_unmet({"name": "먼 호텔", "lat": 37.19, "lon": 127.44}, c) == ["설봉공원 근처 숙소"]


# 평점
def test_rating_is_kept_only_when_its_page_was_opened():
    seen = place("가", "restaurants", rating=4.6, rating_count=120, rating_url=SOURCE)
    made_up = place("나", "restaurants", 1, rating=4.9, rating_url="https://never-opened.example/x")
    kept = {p["name"]: p for p in tools.verify_research("부산", {"restaurants": {"places": [seen, made_up], "sources": [SOURCE]}})["kept"]}
    assert kept["가"]["rating"] == 4.6 and "rating" not in kept["나"]


def test_when_food_is_left_to_us_the_best_rated_restaurants_come_first():
    def web(job):
        found = good_research(job)
        return [{**p, "rating": 3 + n / 10, "rating_count": 10, "rating_url": SOURCE} for n, p in enumerate(found)]
    llm = FakeLLM({**FULL, "destination": "부산", "budget_krw": 1000000}, research=web)
    _, result = run(llm)
    ratings = [p["rating"] for p in result["candidates"]["restaurants"]]
    picked, rest = ratings[:2], ratings[2:]  # 가짜 추천 에이전트는 두 곳을 고른다
    assert picked == sorted(picked, reverse=True) and rest == sorted(rest, reverse=True)
    assert any(i.get("rating") for i in result["itinerary"])


# 이동 수단
def test_car_and_transit_have_different_times_and_costs():
    a, b = {"lat": 37.0, "lon": 127.0}, {"lat": 37.1, "lon": 127.0}
    assert tools.travel(a, b, car=True)[0] < tools.travel(a, b)[0]
    way = tools.transfer("이천", {"lat": 35.18, "lon": 129.08}, {"lat": 37.27, "lon": 127.43}, "car")
    one, six = ({"transport": "car", "party_size": n, "transfer": way} for n in (1, 6))
    assert tools.transfer_cost(six) == 2 * tools.transfer_cost(one) == way["fare"] * 4  # 다섯 명까지 차 한 대


def test_same_car_cost_for_four_people_on_local_roads():
    trip = {**ICHEON, "transport": "car"}
    route = fixed_route((["ic11"], "ic25", "ic27"), (["ic14"], "ic24", "ic26"))
    fares = [sum(i["travel_cost"] for i in run(FakeLLM({**trip, "party_size": n}, route=route))[1]["itinerary"]) for n in (1, 4)]
    assert fares[0] == fares[1] > 0


# 플래너
def test_planner_gets_only_the_top_picks_with_facts_worked_out_by_code():
    llm = FakeLLM({**ICHEON, "days": 1, "pace": "relaxed"})
    _, result = run(llm)
    brief = llm.briefs[0]
    count = {d: sum(p["domain"] == d for p in brief["places"]) for d in tools.DOMAINS}
    assert count["restaurants"] <= 5 and count["attractions"] <= 5 and count["hotels"] == 0
    assert brief["max_sights_per_day"] == 2 and brief["days"][0]["meals"] == ["점심", "저녁"]
    assert all("move_min" in p for p in brief["places"]) and "center" not in str(brief)
    assert len([i for i in result["itinerary"] if i["domain"] in tools.SIGHTS]) <= 2


def fixed_route(*days, hotel="ich2"):
    return lambda data: Route(hotel=hotel, note="n", days=[DayRoute(day=n, sights=s, lunch=l, dinner=d) for n, (s, l, d) in enumerate(days, 1)])


def test_the_plan_follows_the_order_and_meals_the_planner_chose():
    route = fixed_route((["ic11", "ic12", "ic14"], "ic25", "ic27"), (["ic17", "ic13", "ic15"], "ic24", "ic26"))
    _, result = run(FakeLLM({**ICHEON, "start_time": "10:00"}, route=route))
    assert [i["place_id"] for i in result["itinerary"]] == ["ic11", "ic12", "ic25", "ic14", "ic27", "ich2", "ic17", "ic13", "ic24", "ic15", "ic26"]
    assert result["violations"] == [] and result["plan_round"] == 1


def test_meal_inside_a_sight_counts_as_a_meal_only_when_the_user_asked():
    route = fixed_route((["ic01"], "ic01", "ic27"), (["ic14"], "ic24", "ic26"))
    wish = {**ICHEON, "must_visit": ["테르메덴"], "meal_requests": ["첫날 점심은 테르메덴 안에서"]}
    _, result = run(FakeLLM(wish, route=route))
    first = [i for i in result["itinerary"] if i["day"] == 1]
    assert [i["place_id"] for i in first] == ["ic01", "ic27", "ich2"] and first[0]["meals_inside"] == 1
    assert first[0]["cost"] > 55000 and first[0]["price_estimated"] and result["violations"] == []
    _, result = run(FakeLLM({**wish, "meal_requests": []}, route=route))
    assert [i["domain"] for i in result["itinerary"] if i["day"] == 1].count("restaurants") == 2


def test_problems_go_back_to_the_planner_and_then_the_code_takes_over():
    llm = FakeLLM({**ICHEON, "budget_krw": 330000}, route=fixed_route((["ic01"], "ic26", "ic24"), (["ic14"], "ic25", "ic27"), hotel="ich3"))
    _, result = run(llm)
    assert len(llm.briefs) == 3 and any("예산" in p for p in llm.briefs[1]["problems"]) and llm.briefs[1]["previous"]["hotel"] == "ich3"
    assert result["violations"] == [] and result["cost_sum"] <= 330000 and result["route"] is None


def test_planner_answer_with_unknown_or_repeated_places_is_cleaned():
    pool = [{**p, "reason": "", "top": True} for d in tools.DOMAINS for p in tools.search_places("이천", d)]
    c = {"days": 2, "pace": "relaxed", "want_to_do": [], "want_to_eat": [], "must_visit": [], "meal_requests": []}
    raw = {"hotel": "ic11", "days": [{"day": 1, "sights": ["zz", "ic11", "ic11", "ic12", "ic13", "ic25"], "lunch": "ic25", "dinner": "ic25"},
                                     {"day": 7, "sights": ["ic14"], "lunch": None, "dinner": None}]}
    stops = planner.accept(raw, pool, c)["stops"]
    assert stops["hotel"] is None and stops["days"][0]["sights"] == ["ic11", "ic12"]
    assert list(stops["days"][0]["meals"].values()) == ["ic25", None] and stops["days"][1]["sights"] == []


def test_better_first_plan_is_kept_when_the_second_is_worse():
    good, bad = fixed_route((["ic11"], "ic25", "ic27"), (["ic14"], "ic24", "ic26")), fixed_route(([], None, None), ([], None, None))
    rounds = []

    def route(data):
        rounds.append(data)
        return (good if len(rounds) == 1 else bad)(data)
    _, result = run(FakeLLM({**ICHEON, "want_to_do": ["온천"], "must_visit": []}, route=route,
                            research=lambda job: [place("새 온천", "activities", lat=37.27, lon=127.43, matches=["온천"])] if "온천" in job["wishes"] else []))
    assert len(rounds) == 3 and "ic11" in [i["place_id"] for i in result["itinerary"]]


def test_late_lunch_is_told_to_the_planner():
    trip = {**ICHEON, "must_visit": ["테르메덴"]}
    llm = FakeLLM(trip, route=fixed_route((["ic11", "ic01"], "ic25", "ic27"), (["ic14"], "ic24", "ic26")))
    _, result = run(llm)
    assert any("점심" in p for p in llm.briefs[1]["problems"]) and result["violations"] == []


def test_a_lodging_wish_beats_a_name_shared_with_a_sight():
    _, result = run(FakeLLM({**ICHEON, "must_visit": ["테르메덴"], "stay_kind": "hotel"}))
    assert "테르메덴 카라반" not in [i["name"] for i in result["itinerary"]] and "호텔" not in result["unmet_wishes"]


def test_recommender_can_tell_that_a_saved_place_fulfils_a_wish():
    llm = FakeLLM({**ICHEON, "want_to_do": ["도자기 체험", "유명 관광지", "박물관 방문"]})
    llm.judged = {"ic11": [("도자기 체험", "설봉공원"), ("박물관", "지어낸 근거"), ("말하지 않은 것", "설봉공원")]}
    _, result = run(llm)
    assert result["constraints"]["want_to_do"] == ["도자기 체험", "박물관"]
    assert result["unmet_wishes"] == [] and "ic11" in [i["place_id"] for i in result["itinerary"]]
    assert next(p for p in result["pool"] if p["id"] == "ic11")["matches"] == ["도자기 체험"]


def test_planner_is_told_what_lodging_really_costs():
    llm = FakeLLM({**ICHEON, "party_size": 3, "start_date": "2027-01-15"})
    run(llm)
    stay = {p["id"]: p["stay_total_krw"] for p in llm.briefs[0]["places"] if p["domain"] == "hotels"}
    assert stay["ich1"] == 320000  # 금요일 요금, 4인실 하나
    assert llm.briefs[0]["budget_after_transfer"] == 1000000


def test_facts_tell_unasked_from_left_to_us():
    from travel_harness.nodes import facts
    c = {**{k: None for k in ("destination", "origin", "start_date", "days", "party_size", "transport", "purpose", "pace",
                              "want_to_do", "want_to_eat", "want_to_stay", "budget_krw", "stay_kind", "stay_min_stars", "stay_near")},
         **{k: [] for k in ("companions", "must_visit", "meal_requests", "avoid")}, "start_time": "09:00", "end_time": "21:00"}
    assert {value for _, value in facts(c)} == {None}
    now = dict(facts({**c, "days": 2, "companions": ["부모님"], "want_to_eat": [], "stay_min_stars": 4, "avoid": ["해산물"], "end_time": "18:00"}))
    assert now["날짜"] == "1박 2일 (출발일은 아직)" and now["인원"] == "부모님" and now["식사"].startswith("맡김")
    assert now["숙소"] == "4성급 이상" and now["피할 것"] == "해산물" and "18:00" in now["시간"] and now["하고 싶은 것"] is None
    assert "숙소" not in dict(facts({**c, "days": 1}))


def test_long_idle_time_is_told_to_the_planner():
    llm = FakeLLM(ICHEON, route=fixed_route(([], "ic25", "ic27"), (["ic14"], "ic24", "ic26")))
    run(llm)
    assert any("비어 있습니다" in p for p in llm.briefs[1]["problems"])


def test_lodging_kind_is_read_from_the_name_when_it_was_not_saved():
    c = {"stay_kind": "hotel"}
    assert tools.stay_unmet({"name": "파라다이스 호텔 부산", "domain": "hotels"}, c) == []
    assert tools.stay_unmet({"name": "바다 펜션", "domain": "hotels"}, c) == ["호텔"]


def test_places_to_avoid_are_never_used_even_when_replanning_or_editing():
    from travel_harness import edit as editing
    llm = FakeLLM({**ICHEON, "avoid": ["막국수"]})
    llm.rejected = ["ic21"]
    _, result = run(llm)
    assert "ic21" not in {p["id"] for p in result["pool"]} | {p["id"] for p in llm.briefs[0]["places"]}
    assert "ic21" not in {p["id"] for p in editing.all_places(result["pool"], result["constraints"])}


def test_changing_the_transport_recalculates_the_trip():
    from .fakes import change, edit
    graph = build_graph(FakeLLM({**ICHEON, "origin": "부산", "origin_lat": 35.18, "origin_lon": 129.08},
                                edits=[edit(conditions={"transport": "car"})]))
    before = graph.invoke({"request": "x"}, run_config("car"))
    offer = graph.invoke({"message": "차로 갈게", "decision": None}, run_config("car"))["__interrupt__"][0].value["proposal"]
    assert offer["trip"]["transport"] == "car" and offer["trip"]["transfer"]["fare"] != before["constraints"]["transfer"]["fare"]
