"""하고 싶은 것과 먹고 싶은 것: 묻기, 없으면 추천, 있으면 찾아서 일정에 넣기, 못 넣으면 알리기."""
from langgraph.types import Command

from travel_harness import tools
from travel_harness.graph import run_config

from .fakes import FULL, SOURCE, FakeLLM, good_research, place
from .test_graph import run
from .test_public_api import portal  # noqa: F401  fixture

TRIP = {**FULL, "destination": "부산", "budget_krw": 1000000, "destination_lat": 37.75, "destination_lon": 128.87}


class Web:
    """wishes가 오면 그것이 되는 곳을 하나씩 더 찾아 주는 가짜 웹. can: 찾을 수 있는 것."""

    def __init__(self, *can, domain=None, **changes):
        self.can, self.domain, self.changes, self.jobs = can, domain, changes, []

    def __call__(self, job):
        self.jobs.append(job)
        found = [place(f"{w} 하는 곳", self.domain or job["domain"], 5, matches=[w], **self.changes)
                 for w in job["wishes"] if w in self.can]
        return good_research(job) + found  # 맨 뒤에 둬도 앞으로 와야 한다


def test_wishes_are_asked_with_the_other_conditions():
    empty = {**FULL, "pace": None, "budget_krw": None, "want_to_do": None, "want_to_eat": None}
    llm = FakeLLM(empty, {**empty, "want_to_do": []}, {**FULL, "budget_krw": None}, FULL)
    graph, result = run(llm)
    for answer in ["딱히 없어", "아무거나", "20만원"]:
        assert "__interrupt__" in result
        result = graph.invoke(Command(resume=answer), run_config("t"))
    assert [a["ask"].split("(")[0] for a in llm.asked] == ["여행의 목적", "식사 취향", "일행 전체 예산"]
    assert "없음(추천에 맡김)" in llm.asked[2]["known"].values()
    assert "__interrupt__" not in result and result["violations"] == []


def test_no_wish_means_our_own_recommendation_without_extra_research():
    llm = FakeLLM()
    _, result = run(llm)
    assert result["violations"] == [] and "FollowUp" not in llm.calls and result["unmet_wishes"] == []


def test_wishes_are_researched_and_put_in_the_plan():
    web = Web("서핑", "돼지국밥")
    _, result = run(FakeLLM({**TRIP, "want_to_do": ["서핑"], "want_to_eat": ["돼지국밥"]}, research=web))
    assert {j["domain"]: j["wishes"] for j in web.jobs if j["wishes"]} == {"activities": ["서핑"], "restaurants": ["돼지국밥"]}
    names = [i["name"] for i in result["itinerary"]]
    assert "서핑 하는 곳" in names and "돼지국밥 하는 곳" in names
    assert result["violations"] == [] and result["unmet_wishes"] == []


def test_sightseeing_wish_may_be_an_attraction():
    _, result = run(FakeLLM({**TRIP, "want_to_do": ["야경"]}, research=Web("야경", domain="attractions")))
    item = next(i for i in result["itinerary"] if i["name"] == "야경 하는 곳")
    assert item["domain"] == "attractions"


def saved_city():
    kept = tools.verify_research("부산", {d: {"sources": [SOURCE], "places": good_research({"domain": d, "count": n})}
                                         for d, n in [("attractions", 6), ("restaurants", 6), ("hotels", 3), ("activities", 2)]})["kept"]
    tools.save_research("부산", kept, {"attractions": 6, "restaurants": 6, "hotels": 3, "ratings": 4, "activities": 2})


def test_saved_city_is_researched_only_for_the_new_wish_and_only_once():
    saved_city()
    web = Web("밀면")
    trip = {**TRIP, "want_to_eat": ["밀면"]}
    run(FakeLLM(trip, research=web))
    assert [(j["domain"], j["wishes"]) for j in web.jobs] == [("restaurants", ["밀면"])]
    _, result = run(FakeLLM(trip, research=web))
    assert len(web.jobs) == 1 and "밀면 하는 곳" in [i["name"] for i in result["itinerary"]]


def test_wish_that_cannot_be_found_is_reported_and_the_plan_is_still_made():
    saved_city()
    _, result = run(FakeLLM({**TRIP, "want_to_do": ["스키"]}, research=Web()))
    assert result["violations"] == [] and result["itinerary"]
    assert result["unmet_wishes"] == ["스키"] and "넣지 못한 것: 스키" in result["response"]


def test_far_restaurant_is_still_used_when_it_is_what_the_user_wants():
    saved_city()
    _, result = run(FakeLLM({**TRIP, "want_to_eat": ["대게"]}, research=Web("대게", lat=37.9, lon=129.0)))
    assert "대게 하는 곳" in [i["name"] for i in result["itinerary"]]


def test_wishes_use_the_free_api_before_the_web(portal):  # noqa: F811
    fake, web = portal(), Web()
    _, result = run(FakeLLM({**TRIP, "want_to_do": ["서핑"], "want_to_eat": ["돼지국밥"]}, research=web))
    assert {p["keyword"] for op, p in fake.calls if op == "searchKeyword2"} == {"서핑", "돼지국밥"}
    assert web.jobs == [] and result["unmet_wishes"] == []
    assert any("돼지국밥" in i["name"] for i in result["itinerary"])


def test_one_letter_wish_does_not_match_inside_a_name():
    assert not tools.fulfils({"name": "제일교회 카페"}, "회")
    assert tools.fulfils({"name": "바다횟집", "matches": ["회"]}, "회")
    assert tools.fulfils({"name": "할매 돼지국밥"}, "돼지 국밥")
    assert tools.fulfils({"name": "요트투어", "matches": ["야경 보기"]}, "야경")  # 예전 요청이 조금 다르게 적은 말
    assert not tools.fulfils({"name": "요트투어", "matches": ["회전초밥"]}, "회")


def test_same_place_under_two_names_is_kept_once():
    """실제 부산 실행에서 해변열차가 하고 싶은 것과 꼭 갈 곳으로 두 번 들어갔다."""
    train = place("해운대블루라인파크 해변열차(미포정거장)", "activities", matches=["해변열차"])
    again = place("해운대 해변열차", "attractions", lat=37.751)
    report = tools.verify_research("부산", {"activities": {"places": [train], "sources": [SOURCE]},
                                          "must_visit": {"places": [again], "sources": [SOURCE]}})
    assert [p["name"] for p in report["kept"]] == [train["name"]]
    assert report["dropped"][0]["reason"] == "이미 있는 장소"
    assert tools.must_have(train["name"], {"must_visit": ["해운대 해변열차"]})  # 남은 곳이 꼭 갈 곳을 채운다


def test_similar_names_far_apart_or_with_a_new_wish_are_both_kept():
    beach = place("광안리 해변", "attractions")
    far = place("광안리 해변 분점", "attractions", lat=37.80)
    show = place("광안리 해변 드론쇼", "activities", matches=["드론쇼"])
    report = tools.verify_research("부산", {"attractions": {"places": [beach, far], "sources": [SOURCE]},
                                          "activities": {"places": [show], "sources": [SOURCE]}})
    assert len(report["kept"]) == 3


def test_area_name_as_must_visit_does_not_force_every_place_with_that_name():
    """실제 부산 실행에서 '해운대'가 꼭 갈 곳으로 뽑혀, 해운대가 이름에 든 곳을 모두 넣으려다 실패했다."""
    def web(job):
        return [{**p, "name": f"해운대 {p['name']}", "duration_min": 240} if p["domain"] == "attractions" else p
                for p in good_research(job)]
    _, result = run(FakeLLM({**TRIP, "must_visit": ["해운대"]}, research=web))
    assert result["violations"] == [], result["response"]
    assert any("해운대" in i["name"] for i in result["itinerary"])


def test_wish_is_stored_without_the_verb():
    """LLM이 '야경 보기'와 '야경'을 섞어 적어도 같은 것으로 다룬다."""
    _, result = run(FakeLLM({**FULL, "want_to_do": ["야경 보기", "야경", "해변열차 타기", " "]}))
    assert result["constraints"]["want_to_do"] == ["야경", "해변열차"]
