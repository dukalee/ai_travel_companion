"""웹 검색을 끈 기본 설정. 공공 API, 공공 파일, 공식 홈페이지만으로 일정을 만든다."""
import io
import threading
import urllib.error
import urllib.request

import pytest

from travel_harness import my_data, names, config, store, open_data, place_info, public_api, roads, tools, transit, webpage
from travel_harness import graph as graph_module
from travel_harness.agents import homepage
from travel_harness.graph import build_graph, run_config
from travel_harness.schemas import PageFact
from travel_harness.spec import BUS, OPEN_FILES, OSRM, PERMITS, TOUR, WORKFLOW

from .fakes import FakeLLM, change, edit
from .test_graph import run
from .test_public_api import TRIP, Portal

HOME = "https://official.example/"


@pytest.fixture(autouse=True)
def free_only(monkeypatch):
    monkeypatch.setattr(config, "WEB_SEARCH_ON", False)
    monkeypatch.setenv("TOUR_API_KEY", "k")


def use_portal(monkeypatch, homepage_of=(), **options):
    """homepage_of에 든 유형은 공식 홈페이지가 적혀 있다."""
    fake = Portal(**options)

    def get(url, params):
        if url.endswith("detailCommon2"):
            fake.calls.append(("detailCommon2", params))
            home = f'<a href="{HOME}">홈</a>' if str(params["contentId"])[:2] in homepage_of else ""
            return {"response": {"body": {"items": {"item": [{"contentid": params["contentId"], "contenttypeid": "39", "title": "x", "overview": "바다가 보이는 곳이다.",
                                                              "addr1": "부산 1", "homepage": home, "firstimage": "http://t.kr/a.jpg"}]}}}}
        return fake(url, params)
    monkeypatch.setattr(public_api, "_get", get)
    return fake


def test_a_new_city_is_planned_without_any_web_search(monkeypatch):
    use_portal(monkeypatch)
    llm = FakeLLM(TRIP)
    _, result = run(llm)
    assert result["violations"] == [], result["response"]
    assert "Research" not in llm.calls and not any(o.get("tools") for o in llm.options)
    assert {i["source_url"] for i in result["itinerary"]} == {public_api.TOUR_PAGE}


def test_missing_price_is_read_from_the_official_page_only_if_written_there(monkeypatch):
    use_portal(monkeypatch, homepage_of=("28",), intro={28: {"usetimeleports": "10:00~18:00"}}, broken=())
    monkeypatch.setattr(public_api, "read_fee", lambda text: None)  # 체험과 관광지 모두 요금이 적혀 있지 않다
    monkeypatch.setattr(webpage, "read", lambda url: "<p>성인 15,000원</p>" if url == HOME else "")
    llm = FakeLLM(TRIP)
    llm.facts = lambda data: [PageFact(name=p["name"], price_krw=15000 if n else 99000, weekend_price_krw=None, open=None, close=None, url=HOME)
                              for n, p in enumerate(data["places"])]
    _, result = run(llm)
    kept = [p for p in result["pool"] if p["source_url"] == HOME]
    assert kept and {p["price_krw"] for p in kept} == {15000} and {p["source_url"] for p in kept} == {HOME}
    assert all(p["name"] != llm.pages[0]["places"][0]["name"] for p in kept)  # 99,000원은 페이지에 없는 금액이다


@pytest.mark.parametrize("price, text, ok", [(15000, "성인 15,000원", True), (15000, "1.5만원", True), (15000, "115,000원", False), (5000, "15,000원", False),
                                             (15000, "15,000,000원", False), (0, "입장 무료", True), (0, "5,000원", False)])
def test_price_must_be_written_on_the_page(price, text, ok):
    assert homepage._written(price, text) is ok


def test_hotels_without_any_price_are_estimated_and_marked(monkeypatch):
    use_portal(monkeypatch)
    real = public_api._get
    monkeypatch.setattr(public_api, "_get", lambda url, params: {"response": {"body": {"items": ""}}}
                        if url.endswith("detailInfo2") and params["contentTypeId"] == 32 else real(url, params))
    _, result = run(FakeLLM(TRIP))
    hotel = next(i for i in result["itinerary"] if i["domain"] == "hotels")
    assert hotel["price_estimated"] and hotel["cost"] > 0 and "(추정)" in result["response"]


def test_a_wished_place_with_unknown_price_is_kept_and_said(monkeypatch):
    use_portal(monkeypatch, intro={28: {"usetimeleports": "10:00~18:00", "usefeeleports": "홈페이지 참조"},
                                   14: {"usetimeculture": "09:00~18:00", "usefee": "홈페이지 참조"}})
    real = public_api._get
    monkeypatch.setattr(public_api, "_get", lambda url, params: {"response": {"body": {"items": ""}}}
                        if url.endswith("detailInfo2") and params["contentTypeId"] != 32 else real(url, params))
    _, result = run(FakeLLM({**TRIP, "want_to_do": ["패러글라이딩 체험"]}))
    item = next(i for i in result["itinerary"] if "패러글라이딩" in i["name"])
    assert item["price_unknown"] and item["cost"] == 0 and "요금 확인 필요" in result["response"] and "패러글라이딩" not in result["unmet_wishes"]


def test_fee_ignores_lines_that_are_not_entry():
    assert public_api.read_fee("무료<br>유람선 어른 15,000원<br>주차 3,000원") == 0
    assert public_api.FEE_NAMES.search("입 장 료") and not public_api.FEE_NAMES.search("시설이용료")
    assert public_api.read_fee("주차 3,000원") is None and public_api.read_fee("어른 11,000원<br>야영장 20,000원") == 11000


def test_without_a_key_the_reason_is_told(monkeypatch):
    monkeypatch.delenv("TOUR_API_KEY")
    llm = FakeLLM(TRIP)
    _, result = run(llm)
    assert "TOUR_API_KEY" in result["response"] and llm.calls == ["ExtractedConstraints"]


def test_cafes_and_bakeries_are_not_meals_and_well_known_places_come_first(monkeypatch):
    rows = [{"contentid": i, "contenttypeid": "39", "title": t, "lclsSystm3": c, "mapx": "128.9", "mapy": "37.7", "addr1": "강릉시", "firstimage": "x"}
            for i, t, c in (("900", "새 식당", "FD010100"), ("100", "카페", "FD050100"), ("200", "빵집", "FD030100"), ("300", "오래된 식당", "FD010100"))]
    monkeypatch.setattr(public_api, "_tour", lambda op, **params: rows)
    job = {"domain": "restaurants", "count": 4, "names": [], "exclude": []}
    assert [r["title"] for r in public_api._listed("강릉", {"lat": 37.7, "lon": 128.9}, job)] == ["오래된 식당", "새 식당"]


def test_popup_uses_public_data_without_the_model(monkeypatch):
    use_portal(monkeypatch)
    llm = FakeLLM()
    info = place_info.build(llm).invoke({"city": "부산", "place": {"place_id": "w1", "name": "공공39-0", "domain": "restaurants", "lat": 37.75, "lon": 128.87,
                                                                  "source_url": public_api.TOUR_PAGE}})["info"]
    assert info["summary"] == "바다가 보이는 곳이다." and info["address"] == "부산 1" and info["photos"][0]["image"] == "https://t.kr/a.jpg"
    assert llm.calls == [] and info["items"][0]["name"].startswith("밀면")


def test_popup_reads_the_source_page_when_public_data_has_nothing(monkeypatch):
    use_portal(monkeypatch, listed=0)
    monkeypatch.setattr(webpage, "read", lambda url: "<p>호수 옆 누각</p>")
    llm = FakeLLM()
    llm.detail = {"address": None, "summary": "호수 옆 누각", "items": [], "price_note": None, "review_summary": None,
                  "pages": [{"title": "안내", "url": HOME, "about": ["summary"]}]}
    info = place_info.build(llm).invoke({"city": "강릉", "place": {"place_id": "w1", "name": "경포대", "domain": "attractions", "lat": 37.79, "lon": 128.89, "source_url": HOME}})["info"]
    assert info["summary"] == "호수 옆 누각" and not llm.options[0].get("tools")  # 검색 도구를 주지 않는다


def test_public_files_give_menu_prices_and_stars():
    assert open_data.menu("이천", "설봉산냉면") == [{"name": "설봉산냉면(물/비빔)", "price_krw": 8000}]
    assert open_data.stars("강릉", "씨마크호텔") == 5 and open_data.stars("부산", "씨마크호텔") is None
    assert open_data.menu("부산", "없는 식당") == []


def test_only_the_per_second_limit_is_retried(monkeypatch):
    def limited(reason):
        calls = []

        def urlopen(url, timeout):
            calls.append(url)
            if len(calls) == 1:
                raise urllib.error.HTTPError(url, 429, "", {}, io.BytesIO(reason))
            return io.BytesIO(b'{"ok": 1}')
        monkeypatch.setattr(urllib.request, "urlopen", urlopen)
        return calls
    monkeypatch.setattr(public_api.time, "sleep", lambda s: None)
    assert limited(b"REQUESTS_PER_SECOND_EXCEEDS") == [] and REAL_GET("https://x", {}) == {"ok": 1}
    calls = limited(b"LIMITED_NUMBER_OF_SERVICE_REQUESTS_EXCEEDS")
    with pytest.raises(public_api.ApiError):
        REAL_GET("https://x", {})
    assert len(calls) == 1


REAL_GET = public_api._get  # conftest가 막기 전의 것


def test_euc_kr_pages_and_same_site_links(monkeypatch):
    page = '<a href="/fee">이용요금</a><a href="https://other.kr/fee">요금</a><a href="/news">소식</a>'
    assert webpage.useful_links(page, "https://a.kr/") == ["https://a.kr/fee"]
    assert tools.guess_prices([{"stars": None}])[0]["price_krw"] > 0


def test_workflow_says_where_each_node_gets_its_information(monkeypatch):
    """화면에 적은 'API, 홈페이지, 공공 파일, 웹 검색 안 함'이 실제 호출과 같은지."""
    now, seen = threading.local(), set()

    def spy(module, name, label):
        real = getattr(module, name)

        def wrapped(*args, **kwargs):
            if getattr(now, "node", None):
                seen.add((now.node, label))
            return real(*args, **kwargs)
        monkeypatch.setattr(module, name, wrapped)
    use_portal(monkeypatch, homepage_of=("28",), intro={28: {"usetimeleports": "10:00~18:00", "usefeeleports": "홈페이지 참조"}})
    for module, name, label in ((roads, "learn", OSRM), (names, "settle_names", TOUR), (public_api, "tour_places", TOUR), (public_api, "drop_closed", PERMITS),
                                (my_data, "recheck", TOUR), (my_data, "recheck", OPEN_FILES), (public_api, "closed_restaurants", PERMITS),
                                (homepage, "read_pages", "공식 홈페이지"), (open_data, "stars", OPEN_FILES), (open_data, "meal_price", OPEN_FILES), (transit, "compare", OPEN_FILES), (transit, "compare", BUS)):
        spy(module, name, label)
    logged = graph_module._logged

    def tracked(name, fn, log):
        def run_node(state):
            now.node = name
            return fn(state)
        return logged(name, run_node, log)
    monkeypatch.setattr(graph_module, "_logged", tracked)
    llm = FakeLLM({**TRIP, "origin": "서울", "origin_lat": 37.55, "origin_lon": 126.97}, edits=[edit(change("remove", day=1, target="공공12-0"))])
    graph = build_graph(llm)
    for step in ({"request": "x"}, {"message": "느긋하게", "decision": None}):
        graph.invoke(step, run_config("sources"))
    for kind in ("restaurants", "hotels"):  # 추천만 물었을 때
        ask_for = {**TRIP, "destination": "속초", "origin": None, "suggest": {"kind": kind, "wants": []}}
        graph_module.build_graph(FakeLLM(ask_for)).invoke({"request": "x"}, run_config(kind))
    with monkeypatch.context() as old:  # 저장된 곳이 모두 오래됐을 때
        old.setattr(store, "FRESH_DAYS", dict.fromkeys(store.FRESH_DAYS, -1))
        graph_module.build_graph(FakeLLM(TRIP)).invoke({"request": "x"}, run_config("stale"))
    # 요금이 없는 도시에서는 홈페이지까지 읽는다
    monkeypatch.setattr(public_api, "read_fee", lambda text: None)
    graph_module.build_graph(FakeLLM({**TRIP, "destination": "여수"})).invoke({"request": "x"}, run_config("sources2"))
    said = {(name, label) for name, n in WORKFLOW["nodes"].items() if name != "end"
            for label in [*n["apis"], *filter(None, [n["pages"]]), *n["files_in"]] if label in (OSRM, TOUR, PERMITS, BUS, OPEN_FILES, "공식 홈페이지")}
    assert seen - said == set() and said - seen <= {("verify_sources", OPEN_FILES)}  # 가격을 아는 식당이 없을 때만 읽는다
    assert not any("web_search" in n["tools"] for n in WORKFLOW["nodes"].values()) and not any(o.get("tools") for o in llm.options)


@pytest.mark.parametrize("city, address, codes", [("속초", "", ["4231000"]), ("부산", "부산광역시 중구 광복로 1", ["3250000"]), ("부산", "", []),
                                                  ("여수", "전라남도 여수시 1", ["5785000"]), ("광주", "광주광역시 서구 1", ["5810000"]), ("고성", "경상남도 고성군 1", ["5420000"])])
def test_local_government_code_is_found_from_the_address(city, address, codes):
    assert open_data.local_codes(city, address) == codes
