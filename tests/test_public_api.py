"""무료 API를 먼저 쓰고, 모자란 것만 웹 검색으로 넘기는지. 외부 호출(_get)만 가짜다."""
import pytest

from travel_harness import public_api as api
from travel_harness import tools

from .fakes import FULL, FakeLLM, good_research
from .test_graph import run

TRIP = {**FULL, "destination": "부산", "budget_krw": 1000000, "destination_lat": 37.75, "destination_lon": 128.87}
INTRO = {12: {"usetime": "09:00~18:00", "restdate": "연중무휴"},
         14: {"usetimeculture": "09:00~18:00", "restdateculture": "", "usefee": "무료"},
         28: {"usetimeleports": "10:00~18:00", "restdateleports": "", "usefeeleports": "성인 20,000원"},
         39: {"opentimefood": "11:00~21:00", "restdatefood": "", "firstmenu": "밀면 9,000원"}, 32: {"checkintime": "15:00"}}


class Portal:
    """관광공사, 행정안전부를 흉내 낸다."""

    def __init__(self, listed=20, intro=None, closed=(), broken=()):
        self.listed, self.intro, self.closed, self.broken, self.calls = listed, {**INTRO, **(intro or {})}, closed, broken, []

    def __call__(self, url, params, headers=None):
        op = url.rsplit("/", 1)[1]
        self.calls.append((op, params))
        if op in self.broken:
            raise api.ApiError("HTTP 500")
        kind = params.get("contentTypeId")
        if op == "info_v2":
            assert len(params["cond[OPN_ATMY_GRP_CD::EQ]"]) == 7  # 지자체 코드가 없으면 실제 API는 늘 0건을 준다
            name = params["cond[BPLC_NM::LIKE]"]
            rows = [{"BPLC_NM": name, "SALS_STTS_NM": "폐업", "CLSBIZ_YMD": "20250101"}] if name in self.closed else []
        elif op in ("locationBasedList2", "searchKeyword2"):
            rows = [{"contentid": f'{kind}{n}{params.get("keyword", "")}', "contenttypeid": str(kind), "title": (params.get("keyword", "") + f" 공공{kind}-{n}").strip(), "firstimage": "x", "addr1": "부산광역시 해운대구 1",
                     "mapx": str(128.87 + n * 0.004), "mapy": str(37.75 + n * 0.004)} for n in range(self.listed)]
        elif op == "detailIntro2":
            rows = [self.intro[kind]]
        else:
            rows = [{"roomoffseasonminfee1": "80000", "roomoffseasonminfee2": "100000", "roombasecount": "2"}] if kind == 32 \
                else [{"infoname": "입장료", "infotext": "어른 3,000원 / 어린이 1,000원"}]
        return {"response": {"header": {"resultCode": "0000"}, "body": {"items": {"item": rows} if rows else ""}}}


@pytest.fixture
def portal(monkeypatch):
    def start(**options):
        fake = Portal(**options)
        monkeypatch.setattr(api, "_get", fake)
        monkeypatch.setenv("TOUR_API_KEY", "test%2Bkey")
        return fake
    return start


def test_free_api_is_enough_so_web_search_is_not_used(portal):
    fake, llm = portal(), FakeLLM(TRIP, research=good_research)
    _, result = run(llm)
    assert result["violations"] == [], result["response"]
    assert [j["domain"] for j in llm.jobs] == ["restaurants"] and llm.jobs[0]["rated"]  # 공공 API에는 평점이 없다
    assert {i["source_url"] for i in result["itinerary"] if i["domain"] != "restaurants"} == {api.TOUR_PAGE}
    assert fake.calls[0][1]["serviceKey"] == "test+key"  # 인코딩된 키를 두 번 인코딩하지 않는다


def test_only_what_the_free_api_lacks_goes_to_web_search(portal):
    portal(intro={39: {"opentimefood": "", "restdatefood": ""}})  # 식당만 영업시간이 비어 있다
    jobs = []
    llm = FakeLLM(TRIP, research=lambda job: jobs.append(job) or good_research(job))
    _, result = run(llm)
    assert [j["domain"] for j in jobs] == ["restaurants"] and result["violations"] == []
    assert "공공39-0" in jobs[0]["check"]  # 이름은 아는 곳이므로 빠진 값부터 찾게 한다


def test_without_a_key_web_search_does_everything():
    llm = FakeLLM(TRIP, research=good_research)
    _, result = run(llm)
    assert llm.calls.count("Research") == 4 and result["violations"] == []
    assert "키 없음" in result["api_report"]["note"]


def test_broken_free_api_falls_back_to_web_search(portal):
    portal(broken=("locationBasedList2",))
    llm = FakeLLM(TRIP, research=good_research)
    _, result = run(llm)
    assert llm.calls.count("Research") == 4 and result["violations"] == []
    assert "HTTP 500" in result["api_report"]["note"]


def test_second_round_goes_straight_to_web_search(portal):
    fake = portal(listed=0)
    log = []
    run(FakeLLM(TRIP, research=lambda job: good_research({**job, "count": 1})), log=log)
    assert [e["node"] for e in log].count("free_api") == 1
    assert [c[0] for c in fake.calls].count("locationBasedList2") == 8  # 관광지는 두 유형과 전통시장이고, 체험은 관광지 유형에서도 찾는다


def test_closed_restaurants_are_dropped(portal):
    portal(closed=("공공39-0",))
    _, result = run(FakeLLM(TRIP, research=good_research))
    assert "공공39-0" not in {p["name"] for p in result["pool"]}
    assert {"name": "공공39-0", "domain": "restaurants", "reason": "폐업 (행정안전부 인허가)"} in result["api_report"]["dropped"]


def test_failed_closure_check_is_reported_not_hidden(portal):
    portal(broken=("info_v2",))
    _, result = run(FakeLLM(TRIP, research=good_research))
    assert result["violations"] == []
    assert "폐업 확인 실패 (HTTP 500)" in result["api_report"]["note"]


@pytest.mark.parametrize("text, expected", [
    ("11:00~21:00 (브레이크타임 15:00~17:00)", ("11:00", "21:00", ["15:00-17:00"])),
    ("평일 10:00 - 20:00<br>주말 11:00 - 21:00", ("10:00 11:00", "20:00 21:00", [])),
    ("오전 9시~오후 6시 30분", ("09:00", "18:30", [])),
    ("상시 개방", ("00:00", "23:59", [])),
    ("문의 요망", (None, None, [])),
    (None, (None, None, [])),
])
def test_read_hours(text, expected):
    assert api.read_hours(text) == expected


def test_read_closed_and_fee():
    assert api.read_closed("매주 월요일, 명절 당일") == [0]
    assert api.read_closed("매주 화, 수요일") == [1, 2]
    assert api.read_closed("연중무휴") == [] == api.read_closed(None)
    assert api.read_fee("어린이 1,000원 / 어른 3,000원") == 3000
    assert api.read_fee("무료") == 0 and api.read_fee("홈페이지 참조") is None


def test_errors_never_contain_the_key(monkeypatch):
    import io
    import urllib.request
    monkeypatch.undo()
    monkeypatch.setenv("TOUR_API_KEY", "very-secret")
    monkeypatch.setattr(urllib.request, "urlopen", lambda *a, **k: io.BytesIO(
        b"<OpenAPI_ServiceResponse><returnReasonCode>30</returnReasonCode></OpenAPI_ServiceResponse>"))
    error = api.tour_places("부산", None, [{"domain": "hotels", "count": 1, "names": [], "exclude": []}])["hotels"]["error"]
    assert error == "공공데이터포털 오류 30"


def shop(no, title, code, lat="37.75"):
    return {"contentid": no, "contenttypeid": "38", "title": title, "lclsSystm3": code, "mapx": "128.87", "mapy": lat, "addr1": "부산광역시 중구", "firstimage": "x"}


def test_markets_are_sights_but_shops_are_not(monkeypatch):
    rows = [shop("1", "올리브영 자갈치시장점", "SH040300"), shop("2", "신자갈치시장", "SH060200", "35.0"),
            shop("3", "자갈치시장 별관", "SH060200"), shop("4", "부산 자갈치시장", "SH060200")]
    replies = {"searchKeyword2": rows, "detailIntro2": [{"opentime": "05:00~22:00", "restdateshopping": "매월 첫째 화요일"}], "detailCommon2": [{}]}
    monkeypatch.setattr(api, "_tour", lambda op, **params: replies[op])
    found = api.tour_places("부산", {"lat": 37.75, "lon": 128.87}, [{"domain": "must_visit", "count": 2, "names": ["자갈치시장", "올리브영"], "exclude": []}])
    places = found["must_visit"]["places"]
    assert [p["name"] for p in places] == ["부산 자갈치시장"]  # 가깝고 이름이 똑같은 시장
    assert places[0]["domain"] == "attractions" and places[0]["price_krw"] == 0
    assert (places[0]["open"], places[0]["close"], places[0]["closed_weekdays"]) == ("05:00", "22:00", [1])


def test_recommender_evidence_must_be_in_the_data():
    place = {"name": "윤희횟집", "menu": "모둠회 / 매운탕", "tags": ["korean"], "matches": []}
    assert tools.says(place, "모둠 회") and not tools.says(place, "해산물") and not tools.says(place, " ")
