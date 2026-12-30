"""품질 검사(quality, polish), 이름 확인(names), 실패했을 때의 대안(options)."""
import json
import urllib.request

import pytest

from travel_harness import names, options, polish, public_api, tools

from .fakes import FULL, FakeLLM
from .test_areas import SEOLBONG
from .test_graph import run
from .test_planner import ICHEON
from .test_web import base, post  # noqa: F401

DAY = {**FULL, "start_time": "09:00", "end_time": "21:00"}


def item(i, domain, day, start, end="", travel=0):
    return {"place_id": i, "name": i, "domain": domain, "day": day, "start": start, "end": end or start, "travel_min": travel}


def test_food_is_read_from_the_name_then_the_menu():
    assert tools.food_of({"name": "밀레니엄횟집", "menu": "갈비"}) == "회"
    assert tools.food_of({"name": "수정궁", "menu": "정찬코스 / 모둠생선회"}) == "회"
    assert tools.food_of({"name": "모퉁이집", "menu": None}) is None


def test_similar_meals_in_a_row_are_found_but_a_wanted_food_may_repeat_once():
    pool = [{"id": i, "name": i, "domain": "restaurants"} for i in ("가횟집", "나횟집", "다횟집")]
    meals = [item("가횟집", "restaurants", 1, "12:00"), item("나횟집", "restaurants", 1, "18:00"), item("다횟집", "restaurants", 2, "12:00")]
    count = lambda want: len(tools.same_foods(meals, pool, {**DAY, "want_to_eat": want}))
    assert (count([]), count(["횟집"])) == (2, 1)


def test_late_start_and_day_without_sights_are_found():
    late = [item("요트", "activities", 1, "13:00", travel=10), item("식당", "restaurants", 2, "11:30")]
    assert [w["why"] for w in tools.late_starts(late, DAY)] == ["1일차는 첫 일정이 13:00에 시작합니다", "2일차에는 식사 말고 갈 곳이 없습니다"]
    assert tools.late_starts([item("산책로", "attractions", 1, "09:30", travel=20)], {**DAY, "days": 1}) == []


def test_polish_fills_an_empty_day_without_breaking_anything():
    _, result = run(FakeLLM({**ICHEON, "must_visit": []}))
    pool, c = result["pool"], result["constraints"]
    from travel_harness import edit
    stops = edit.read_stops(result["itinerary"], c["days"])
    stops["days"][1]["sights"] = []
    poor = edit.lay_out(stops, pool, c)
    assert tools.late_starts(poor, c)
    better, changed = polish.polish(poor, pool, c)
    assert changed and not tools.late_starts(better, c) and tools.validate_plan(better, c) == []


def found(**kw):
    return {"place": False, "starts": False, "area": None, **kw}


def test_names_are_settled_by_public_data(monkeypatch):
    beach = {"lat": 35.16, "lon": 129.16}
    known = {"해운대": found(area=beach), "자갈치시장": found(place=True), "놀이공원": found(starts=True, area=beach)}
    monkeypatch.setenv("TOUR_API_KEY", "k")
    monkeypatch.setattr(public_api, "locate", lambda name, city, center: known.get(name) or found())
    c = {"destination": "부산", "center": {"lat": 35.1, "lon": 129.0}, "stay_near": {"name": "해운대", "lat": None, "lon": None},
         "areas": [{"name": "자갈치시장", "lat": None, "lon": None}, {"name": "모르는 동네", "lat": 35.0, "lon": 129.0}], "must_visit": ["해운대", "놀이공원"]}
    new = names.settle_names(c)
    assert new["must_visit"] == ["자갈치시장", "놀이공원"]  # 볼거리가 있는 이름은 장소로 둔다
    assert new["areas"] == [{"name": "모르는 동네", "lat": 35.0, "lon": 129.0}, {"name": "해운대", **beach}]
    assert new["stay_near"] == {"name": "해운대", **beach}


def test_wrong_position_from_the_model_is_corrected(monkeypatch):
    rows = [{"title": f"설봉 {n}", "contenttypeid": "39", "mapx": "127.43", "mapy": "37.277"} for n in range(4)]
    monkeypatch.setenv("TOUR_API_KEY", "k")
    monkeypatch.setattr(public_api, "_tour", lambda op, **params: rows)
    c = {"destination": "이천", "center": {"lat": 37.27, "lon": 127.43}, "areas": [{**SEOLBONG, "lat": 36.0}], "must_visit": []}
    assert names.settle_names(c) == {"areas": [{"name": "설봉", "lat": 37.277, "lon": 127.43}]}


def test_every_way_out_really_works():
    _, result = run(FakeLLM({**FULL, "budget_krw": 60000}))
    ways = result["alternatives"]
    assert ways and all(w["text"] in result["response"] for w in ways)
    need = int(ways[0]["say"].split("예산을 ")[1].split("원")[0].replace(",", ""))
    _, again = run(FakeLLM({**FULL, "budget_krw": need}))
    assert again["violations"] == [], again["response"]


def test_no_way_out_is_not_made_up():
    assert options.ways_out([], {**DAY, "budget_krw": 1000}) == []


@pytest.fixture
def lines():
    def read(raw):
        return [json.loads(line) for line in raw.splitlines()]
    return read


def test_failed_trip_can_go_on_from_the_same_talk(monkeypatch):
    import threading

    from travel_harness import web
    llm = FakeLLM({**FULL, "budget_krw": 60000}, FULL)
    server = web.make_server(llm, port=0)
    threading.Thread(target=server.serve_forever, daemon=True).start()

    def ask(path, **body):
        request = urllib.request.Request(f"http://127.0.0.1:{server.server_address[1]}{path}", json.dumps(body).encode(), {"Content-Type": "application/json"})
        with urllib.request.urlopen(request) as response:
            return [json.loads(line) for line in response.read().decode().splitlines()][-1]
    try:
        first = ask("/api/trip", text="가온시 1박 2일")
        assert first["failed"] and first["alternatives"]
        second = ask("/api/retry", thread_id=first["thread_id"], text=first["alternatives"][0]["say"])
        assert second["itinerary"] and second["thread_id"] != first["thread_id"]
        with pytest.raises(urllib.error.HTTPError):  # 한 번 이어 간 대화는 다시 쓰지 않는다
            ask("/api/retry", thread_id=first["thread_id"], text="또")
    finally:
        server.shutdown()
        server.server_close()


@pytest.mark.parametrize("broken, left", [({"1"}, ["둘"]), ({"1", "2"}, [])])
def test_places_whose_details_fail_are_left_out(monkeypatch, broken, left):
    """상세 조회가 실패한 곳이 빈 값으로 남아 추천이 TypeError로 멈춘 적이 있다."""
    rows = [{"contentid": n, "contenttypeid": "28", "title": t, "mapx": "129.1", "mapy": "35.1"} for n, t in (("1", "하나"), ("2", "둘"))]

    def detail(row, *_):
        if row["contentid"] in broken:
            raise public_api.ApiError("오늘 조회 한도를 넘음")
        return {"name": row["title"], "domain": "activities"}
    monkeypatch.setattr(public_api, "_listed", lambda *_: rows)
    monkeypatch.setattr(public_api, "_detail", detail)
    found = public_api.tour_places("부산", None, [{"domain": "activities"}])["activities"]
    assert [p["name"] for p in found["places"]] == left
    assert found["error"] == ("" if left else "오늘 조회 한도를 넘음")
