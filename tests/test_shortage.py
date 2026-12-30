"""식당 부족: 다시 조사하기, 가격 추정, 안내 문구, 영역별 에이전트 파일."""
from travel_harness import tools

from .fakes import FULL, SOURCE, FakeLLM, good_research, place
from .test_graph import run

TRIP = {**FULL, "destination": "부산", "budget_krw": 1000000}


class Web:
    """부를 때마다 새 식당을 per_round곳만 찾아 주는 가짜 웹."""

    def __init__(self, per_round):
        self.per_round, self.jobs = per_round, []

    def __call__(self, job):
        self.jobs.append(job)
        if job["domain"] != "restaurants":
            return good_research(job)
        start = len([j for j in self.jobs if j["domain"] == "restaurants"]) * 10
        return [place(f"식당{start + n}", "restaurants", n) for n in range(self.per_round)]

    def food(self):
        return [j for j in self.jobs if j["domain"] == "restaurants"]


def test_short_of_restaurants_is_researched_again_in_the_same_request():
    web = Web(per_round=3)  # 네 끼가 필요한데 한 번에 세 곳만 확인된다
    _, result = run(FakeLLM(TRIP, research=web))
    assert result["violations"] == [], result["response"]
    first, second = web.food()
    assert set(second["exclude"]) == {"식당10", "식당11", "식당12"}
    assert len(web.jobs) == 5  # 두 번째에는 부족한 식당만 조사한다


def test_research_stops_after_two_rounds():
    web = Web(per_round=1)
    _, result = run(FakeLLM(TRIP, research=web))
    assert len(web.food()) == 2 and result["violations"]


def test_city_saved_with_too_few_restaurants_is_not_treated_as_done():
    kept = tools.verify_research("부산", {d: {"sources": [SOURCE], "places": good_research({"domain": d, "count": n})}
                                         for d, n in [("attractions", 6), ("restaurants", 3), ("hotels", 3), ("activities", 2)]})["kept"]
    tools.save_research("부산", kept, {"attractions": 8, "restaurants": 8, "hotels": 3, "activities": 2})
    web = Web(per_round=3)
    _, result = run(FakeLLM(TRIP, research=web))
    assert [j["domain"] for j in web.jobs] == ["restaurants"] and result["violations"] == []


def food(*places):
    return tools.verify_research("부산", {"restaurants": {"places": list(places), "sources": [SOURCE]}})


def test_restaurant_without_a_price_gets_the_city_median_and_is_marked():
    report = food(place("a", "restaurants", 0, price_krw=10000), place("b", "restaurants", 1, price_krw=20000),
                  place("c", "restaurants", 2, price_krw=12000), place("모름", "restaurants", 3, price_krw=None))
    by_name = {p["name"]: p for p in report["kept"]}
    assert by_name["모름"]["price_krw"] == 12000 and by_name["모름"]["price_estimated"] is True
    assert by_name["a"]["price_estimated"] is False


def test_restaurant_price_falls_back_to_the_public_price_file():
    kept = food(place("모름", "restaurants", price_krw=None))["kept"]
    assert kept[0]["price_estimated"] and kept[0]["price_krw"] == 10000  # 강릉 한식 착한가격업소의 위쪽 4분의 1 지점


def test_estimated_price_is_shown_in_the_plan():
    def web(job):
        found = good_research(job)
        return [{**p, "price_krw": None} if job["domain"] == "restaurants" and n else p for n, p in enumerate(found)]
    _, result = run(FakeLLM(TRIP, research=web))
    assert result["violations"] == []
    assert any(i["price_estimated"] for i in result["itinerary"]) and "(추정)" in result["response"]


def test_shortage_message_does_not_blame_the_budget():
    _, result = run(FakeLLM(TRIP, research=Web(per_round=1)))
    assert "식당" in result["response"] and "필요 4곳, 확인 2곳" in result["response"]
    assert "예산, 날짜, 기간 중 하나를" not in result["response"]


def test_each_domain_agent_uses_its_own_file(monkeypatch):
    from travel_harness import agents
    sent = {}
    real = agents.common.ask
    monkeypatch.setattr(agents.common, "ask", lambda llm, schema, messages, node, domain=None, **k: (
        sent.__setitem__((node, domain), messages[0][1]), real(llm, schema, messages, node, domain, **k))[1])
    run(FakeLLM(TRIP, research=good_research))
    for domain in tools.DOMAINS:
        agent = agents.BY_DOMAIN[domain]
        assert agent.__name__.endswith("agents." + domain)
        assert agent.RESEARCH in sent["research_agent", domain] and agent.RECOMMEND in sent["domain_agent", domain]
