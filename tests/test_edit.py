import json
import threading
import urllib.error
import urllib.request

import pytest
from langgraph.types import Command

from travel_harness import tools, web
from travel_harness import edit as editing
from travel_harness.graph import build_graph, run_config

from .fakes import FULL, FakeLLM, change, edit, good_research, place
from .test_web import nodes, post

CITY = {**FULL, "destination": "강릉", "budget_krw": 1000000}


def start(*edits, trip=FULL, research=lambda job: []):
    llm, log = FakeLLM(trip, edits=edits, research=research), []
    graph = build_graph(llm, log=log)
    plan = graph.invoke({"request": "x"}, run_config("t"))
    assert plan["violations"] == []
    log.clear()
    return graph, plan, llm, log


def say(graph, text="바꿔줘"):
    return graph.invoke({"message": text, "decision": None}, run_config("t"))


def decide(graph, decision):
    return graph.invoke(Command(resume=decision), run_config("t"))


def offered(result):
    return result["__interrupt__"][0].value["proposal"]


def ids(items, day=None, kinds=("attractions", "activities", "restaurants", "hotels")):
    return [i["place_id"] for i in items if day in (None, i["day"]) and i["domain"] in kinds]


SIGHTS = ("attractions", "activities")


@pytest.mark.parametrize("trip", [{}, {"days": 3, "budget_krw": 1000000}, {"days": 1}, {"budget_krw": 120000},
                                  {"start_date": "2027-01-11"}, {"destination": "이천", "budget_krw": 1000000, "party_size": 2},
                                  {"end_time": "16:00"}])
def test_laying_out_the_same_stops_gives_the_same_plan(trip):
    _, plan, _, _ = start(trip={**FULL, **trip})
    c = plan["constraints"]
    again = editing.lay_out(editing.read_stops(plan["itinerary"], c["days"]), plan["pool"], c)
    assert again == [{k: v for k, v in i.items() if k != "reason"} for i in plan["itinerary"]]


def test_nothing_changes_until_the_user_approves():
    graph, plan, _, _ = start(edit(change("relax", day=2)))
    offer = offered(say(graph, "둘째 날을 느긋하게"))
    assert len(ids(offer["itinerary"], 2, SIGHTS)) == len(ids(plan["itinerary"], 2, SIGHTS)) - 1
    assert ids(offer["itinerary"], 1) == ids(plan["itinerary"], 1)
    assert offer["cost_sum"] == tools.sum_cost(offer["itinerary"])
    assert graph.get_state(run_config("t")).values["itinerary"] == plan["itinerary"]

    done = decide(graph, "apply")
    assert done["itinerary"] == offer["itinerary"] and done["cost_sum"] == offer["cost_sum"]
    assert tools.validate_plan(done["itinerary"], done["constraints"]) == []


def test_declining_keeps_the_plan_and_undo_brings_it_back():
    graph, plan, _, _ = start(edit(change("relax", day=2)), edit(change("relax", day=1)))
    say(graph)
    assert decide(graph, "reject")["itinerary"] == plan["itinerary"]
    say(graph)
    assert decide(graph, "apply")["itinerary"] != plan["itinerary"]
    back = graph.invoke({"message": None, "decision": "undo"}, run_config("t"))
    assert back["itinerary"] == plan["itinerary"] and back["cost_sum"] == plan["cost_sum"]
    assert back["history"] == []


def test_edit_skips_the_agents_that_are_not_needed():
    graph, _, _, log = start(edit(change("relax", day=2)))
    say(graph)
    assert [e["node"] for e in log] == ["edit_request", "revise", "propose", "confirm"]


def test_replacing_a_meal_leaves_every_other_stop():
    graph, plan, _, _ = start()
    old = ids(plan["itinerary"], 1, ("restaurants",))[0]
    graph, plan, _, _ = start(edit(change("replace", place_id=old)))
    offer = offered(say(graph))
    before, after = ids(plan["itinerary"]), ids(offer["itinerary"])
    assert old not in after and len(after) == len(before)
    assert [i for i in before if i != old] == [i for i in after if i in before]


def test_the_places_the_llm_picked_from_the_list_are_used():
    _, plan, _, _ = start()
    spare = [p["id"] for p in plan["pool"] if p["domain"] == "restaurants" and p["id"] not in ids(plan["itinerary"])]
    old = ids(plan["itinerary"], 2, ("restaurants",))[0]
    for wanted in spare:
        graph, *_ = start(edit(change("replace", place_id=old, options=["zz99", wanted])))
        result = say(graph)
        if "__interrupt__" in result:
            assert wanted in ids(offered(result)["itinerary"])
            return
    pytest.fail("바꿀 수 있는 식당이 하나도 없음")


def test_cheaper_request_really_lowers_the_cost_or_says_so():
    graph, plan, _, _ = start(edit(change("improve", goal="cheap")))
    offer = offered(say(graph, "더 싸게"))
    assert offer["cost_sum"] < plan["cost_sum"]
    assert len(ids(offer["itinerary"])) == len(ids(plan["itinerary"]))


def test_shorter_moves_or_says_so():
    graph, plan, _, _ = start(edit(change("improve", goal="near")))
    result = say(graph, "덜 돌아다니게")
    moved = lambda items: sum(i["travel_min"] for i in items)  # noqa: E731
    if "__interrupt__" in result:
        assert moved(offered(result)["itinerary"]) < moved(plan["itinerary"])
    else:
        assert "그대로" in result["response"]


def test_moving_a_place_to_another_day():
    graph, plan, _, _ = start()
    target = ids(plan["itinerary"], 1, SIGHTS)[0]
    graph, *_ = start(edit(change("move", place_id=target, day=2)))
    offer = offered(say(graph))
    assert target in ids(offer["itinerary"], 2) and target not in ids(offer["itinerary"], 1)


def test_a_day_can_be_added_and_taken_away():
    graph, plan, _, _ = start(edit(conditions={"days": 3}), edit(conditions={"days": 2}), trip={**FULL, "budget_krw": 1000000})
    longer = offered(say(graph, "하루 더"))
    assert ids(longer["itinerary"], 1) == ids(plan["itinerary"], 1)
    assert ids(longer["itinerary"], 3, SIGHTS) and len(ids(longer["itinerary"], 3, ("restaurants",))) == 2
    assert decide(graph, "apply")["constraints"]["days"] == 3
    shorter = offered(say(graph, "하루 줄여"))
    assert {i["day"] for i in shorter["itinerary"]} == {1, 2}


def test_lower_budget_swaps_places_until_it_fits():
    graph, plan, _, _ = start(edit(conditions={"budget_krw": 120000}))
    assert plan["cost_sum"] > 120000
    offer = offered(say(graph, "12만원으로"))
    assert offer["cost_sum"] <= 120000 and offer["trip"]["budget_krw"] == 120000


@pytest.mark.parametrize("bad", [
    change("remove", place_id="zz99"),
    change("relax", day=9),
    change("add", domain="meal", want="없는음식", day=1),
])
def test_what_cannot_be_done_is_said_and_the_plan_stays(bad):
    graph, plan, _, _ = start(edit(bad))
    result = say(graph)
    assert "__interrupt__" not in result
    assert "그대로" in result["response"] and result["itinerary"] == plan["itinerary"]


def test_impossible_budget_is_explained():
    graph, plan, _, _ = start(edit(conditions={"budget_krw": 30000}))
    result = say(graph)
    assert "예산" in result["response"] and result["constraints"]["budget_krw"] == plan["constraints"]["budget_krw"]


def test_a_new_date_replaces_places_closed_that_day():
    graph, plan, _, _ = start(edit(conditions={"start_date": "2027-01-11"}))  # 월요일. a01, a04 휴무
    offer = offered(say(graph))
    assert offer["itinerary"][0]["date"] == "2027-01-11"
    assert tools.validate_hours(offer["itinerary"]) == []


def test_typed_yes_approves_and_a_question_changes_nothing():
    graph, _, llm, _ = start(edit(change("relax", day=2)), edit(action="accept"), edit(action="reply", message="이런 이유예요"))
    offer = offered(say(graph))
    assert say(graph, "응 그렇게 해줘")["itinerary"] == offer["itinerary"]
    result = say(graph, "왜 이 식당이야?")
    assert result["response"] == "이런 이유예요" and result["itinerary"] == offer["itinerary"]
    assert llm.edit_inputs[1]["pending"]["title"] == "바꾸기"


def test_typing_yes_without_a_proposal_changes_nothing():
    graph, plan, _, _ = start(edit(action="accept"))
    assert say(graph, "응")["itinerary"] == plan["itinerary"]


def test_a_new_request_replaces_or_builds_on_the_pending_one():
    graph, plan, _, _ = start(edit(change("relax", day=2)), edit(change("relax", day=1)),
                              edit(change("relax", day=2), on_pending=True))
    say(graph)
    second = offered(say(graph, "아니 첫째 날을"))
    assert ids(second["itinerary"], 2) == ids(plan["itinerary"], 2)
    third = offered(say(graph, "둘째 날도"))
    assert ids(third["itinerary"], 1) == ids(second["itinerary"], 1)
    assert len(ids(third["itinerary"], 2)) == len(ids(plan["itinerary"], 2)) - 1


def test_removed_wish_is_not_reported_as_missing():
    trip = {**FULL, "want_to_eat": ["국밥"]}
    graph, plan, _, _ = start(trip=trip)
    eaten = [p for p in plan["pool"] if p["id"] in ids(plan["itinerary"]) and tools.fulfils(p, "국밥")]
    if not eaten:
        pytest.skip("가온시에 국밥집이 일정에 없음")
    graph, *_ = start(edit(change("replace", place_id=eaten[0]["id"])), trip=trip)
    offer = offered(say(graph))
    assert offer["unmet_wishes"] == []


def wished(job):
    if job.get("wishes"):
        return [place(f"{w} 맛집", job["domain"], 1, matches=[w]) for w in job["wishes"]]
    return good_research(job)


def test_a_place_we_do_not_have_is_researched_by_the_same_agents():
    graph, plan, _, log = start(edit(change("add", domain="meal", want="막국수")), trip=CITY, research=wished)
    offer = offered(say(graph, "막국수 먹고 싶어"))
    assert "막국수 맛집" in [i["name"] for i in offer["itinerary"]]
    ran = [e["node"] for e in log]
    assert ran == ["edit_request", "free_api", "research_agent", "verify_sources", "revise", "propose", "confirm"]
    assert "막국수" in decide(graph, "apply")["constraints"]["want_to_eat"]


def test_not_found_even_after_research_is_said():
    graph, plan, _, _ = start(edit(change("add", domain="meal", want="막국수")), trip=CITY,
                              research=lambda job: [] if job.get("wishes") else good_research(job))
    result = say(graph)
    assert "막국수" in result["response"] and result["itinerary"] == plan["itinerary"]


def test_reasons_come_from_the_llm_only_for_new_places():
    graph, plan, _, _ = start()
    old = ids(plan["itinerary"], 1, ("restaurants",))[0]
    graph, plan, _, _ = start(edit(change("replace", place_id=old)))
    offer = offered(say(graph))
    before = {i["place_id"]: i["reason"] for i in plan["itinerary"]}
    for i in offer["itinerary"]:
        assert i["reason"] == before.get(i["place_id"], f'새 설명-{i["place_id"]}')


@pytest.fixture
def served():
    llm = FakeLLM(FULL, edits=[edit(change("relax", day=2)), edit(action="new_trip", new_request="강릉 1박 2일")])
    server = web.make_server(llm, port=0)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_address[1]}"
    _, plan = post(base + "/api/trip", {"text": "x"})
    yield base, plan
    server.shutdown()
    server.server_close()


def test_web_proposes_then_applies_then_undoes(served):
    base, plan = served
    thread = plan["thread_id"]
    events, offer = post(base + "/api/edit", {"thread_id": thread, "text": "둘째 날을 느긋하게"})
    assert offer["type"] == "proposal" and offer["message"] == "이렇게 바꿔 봤어요"
    assert len(offer["itinerary"]) == len(plan["itinerary"]) - 1 and offer["trip"]["days"] == 2
    assert ("confirm", None) in nodes(events, "wait")
    _, done = post(base + "/api/decide", {"thread_id": thread, "text": "apply"})
    assert done["type"] == "plan" and done["itinerary"] == offer["itinerary"] and done["can_undo"]
    _, back = post(base + "/api/decide", {"thread_id": thread, "text": "undo"})
    assert back["itinerary"] == plan["itinerary"] and not back["can_undo"]


def test_web_hands_a_new_trip_back_to_the_app(served):
    base, plan = served
    post(base + "/api/edit", {"thread_id": plan["thread_id"], "text": "느긋하게"})
    _, last = post(base + "/api/edit", {"thread_id": plan["thread_id"], "text": "강릉으로 새로 짜줘"})
    assert last["type"] == "new_trip" and last["request"] == "강릉 1박 2일"


@pytest.mark.parametrize("path, body", [
    ("/api/edit", {"thread_id": "nope", "text": "x"}),
    ("/api/decide", {"thread_id": "nope", "text": "apply"}),
    ("/api/decide", {"thread_id": None, "text": "apply"}),
    ("/api/decide", {"thread_id": None, "text": "undo"}),
    ("/api/decide", {"thread_id": None, "text": "rm"}),
])
def test_web_rejects_edits_that_make_no_sense(served, path, body):
    base, plan = served
    with pytest.raises(urllib.error.HTTPError) as error:
        post(base + path, {**body, "thread_id": body["thread_id"] or plan["thread_id"]})
    assert error.value.code == 400


def test_each_edit_is_its_own_run_in_the_workflow_view(served):
    base, plan = served
    post(base + "/api/edit", {"thread_id": plan["thread_id"], "text": "느긋하게"})
    post(base + "/api/decide", {"thread_id": plan["thread_id"], "text": "apply"})
    with urllib.request.urlopen(base + "/api/runs") as response:
        listed = json.loads(response.read())
    assert [(r["text"], r["state"]) for r in listed] == [("느긋하게", "done"), ("x", "done")]


def test_a_named_place_is_researched_and_added():
    graph, _, _, _ = start(edit(change("add", domain="sight", want="오죽헌", want_is_name=True)), trip=CITY, research=good_research)
    result = say(graph, "오죽헌 넣어줘")
    assert "__interrupt__" in result, result["response"]
    assert "오죽헌" in [i["name"] for i in offered(result)["itinerary"]]


@pytest.mark.parametrize("vague", ["숙소", "저렴한 숙소", "다른 호텔", "더 싼 곳"])
def test_vague_words_are_not_searched_as_if_they_were_something_specific(vague):
    asked = []

    def research(job):
        asked.extend(job["wishes"])
        return good_research(job)
    graph, *_ = start(edit(change("replace", domain="hotel", goal="cheap", want=vague)), trip=CITY, research=research)
    say(graph, "숙소를 더 저렴한 곳으로")
    assert asked == ["1박 60,000원보다 저렴한 숙소"]  # 저장된 숙소가 모두 같은 값이라 더 싼 곳을 찾는다


def test_lower_budget_changes_no_more_than_needed():
    trip = {**FULL, "budget_krw": 1000000}
    _, plan, _, _ = start(trip=trip)
    goal = plan["cost_sum"] - 1000
    graph, plan, _, _ = start(edit(conditions={"budget_krw": goal}), trip=trip)
    offer = offered(say(graph))
    cheapest = editing.Draft(plan["itinerary"], plan["pool"], plan["constraints"])
    cheapest.improve({"goal": "cheap", "day": None}, 1)
    assert offer["cost_sum"] <= goal
    assert offer["cost_sum"] > tools.sum_cost(cheapest.items)  # 가장 싼 것이 아니라 예산에 가장 가까운 것


def test_shorter_moves_do_not_pick_an_expensive_place_when_a_free_one_is_close():
    near_paid, near_free = [{"travel_min": 10, "travel_cost": 0, "cost": 60000}], [{"travel_min": 14, "travel_cost": 0, "cost": 0}]
    assert editing.worth("near", near_free, 0) < editing.worth("near", near_paid, 0)


def test_the_explanation_gets_labelled_numbers_and_changed_conditions():
    graph, _, llm, _ = start(edit(conditions={"budget_krw": 150000}, title=""))
    offer = offered(say(graph))
    assert offer["title"] == "예산 150,000원으로"
    told = llm.notes_for[0]
    assert told["conditions"] == {"예산": ["200,000원", "150,000원"]}
    assert set(told["before"]) == {"총비용(원)", "총 이동(분)"}


def test_dropped_by_source_check_is_said_as_such():
    unsourced = lambda job: [place("오죽헌", "attractions", 3, source_url="https://nowhere.example/x")] if job["names"] else good_research(job)  # noqa: E731
    graph, _, _, _ = start(edit(change("add", want="오죽헌", want_is_name=True)), trip=CITY, research=unsourced)
    assert "출처" in say(graph)["response"]


def test_demo_can_be_edited_too():
    from travel_harness.demo import DemoLLM
    graph = build_graph(DemoLLM())
    result = graph.invoke({"request": "x"}, run_config("t"))
    while not result["__interrupt__"][0].value["ready"]:  # 한 주제씩 묻는다
        result = decide(graph, "네")
    assert "이대로 일정을 짤까요" in result["question"]
    decide(graph, "이대로 짜 주세요")
    assert offered(say(graph))["title"] == "하루를 느긋하게"


def test_more_of_a_food_already_in_the_plan_is_researched():
    asked = []

    def research(job):
        asked.append(job.get("wishes"))
        return [place(f"막국수 {len(asked)}호점", "restaurants", len(asked), matches=["막국수"])] if job["wishes"] else good_research(job)
    graph, plan, _, _ = start(trip={**CITY, "want_to_eat": ["막국수"]}, research=research)
    first = next(i for i in plan["itinerary"] if "막국수" in i["name"])
    other = next(i for i in plan["itinerary"] if i["domain"] == "restaurants" and i["day"] != first["day"])
    asked.clear()
    graph, plan, _, _ = start(edit(change("replace", place_id=other["place_id"], domain="meal", want="막국수")),
                              trip={**CITY, "want_to_eat": ["막국수"]}, research=research)
    asked.clear()
    say(graph, "둘째 날도 막국수로")
    assert asked == [["막국수"]]


def one_hotel(job):
    if job["domain"] != "hotels":
        return good_research(job)
    if job.get("wishes"):
        return [place("싼 호텔", "hotels", 1, price_krw=40000)]
    return [place("비싼 호텔", "hotels", 0, price_krw=300000)]


@pytest.mark.parametrize("asked", [
    edit(change("replace", domain="hotel", goal="cheap")),
    edit(conditions={"budget_krw": 300000}),
])
def test_cheaper_hotel_is_researched_when_only_one_is_stored(asked):
    graph, plan, _, log = start(asked, trip=CITY, research=one_hotel)
    assert "비싼 호텔" in [i["name"] for i in plan["itinerary"]]
    offer = offered(say(graph))
    assert "싼 호텔" in [i["name"] for i in offer["itinerary"]]
    assert [e["node"] for e in log].count("research_agent") == 1


def test_going_over_budget_says_what_to_ask_next():
    graph, *_ = start(edit(conditions={"days": 3}), trip={**FULL, "budget_krw": 150000})
    assert "예산을 늘려" in say(graph, "하루 더")["response"]
