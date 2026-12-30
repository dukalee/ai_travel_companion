"""도로 길찾기 결과를 일정과 지도에 쓰는지. 서버 대신 가짜 답을 쓴다."""
import json
import threading
import urllib.error
import urllib.request

import pytest

from travel_harness import roads, tools, web
from travel_harness.graph import build_graph, run_config

from .fakes import FakeLLM
from .test_origin import ICHEON, SEOUL
from .test_web import post


REAL_GET = roads._get  # conftest가 막기 전의 것


def fake_server(calls):
    """거리는 직선의 두 배, 시간은 1km에 1분."""
    def get(path):
        calls.append(path)
        kind, points = path.split("/")[1], path.split("/")[4].split("?")[0].split(";")
        at = [dict(zip(("lon", "lat"), map(float, p.split(",")))) for p in points]
        far = lambda a, b: tools.distance_km(a, b) * 2000
        if kind == "table":
            table = [[far(a, b) for b in at] for a in at]
            return {"distances": table, "durations": [[m / 1000 * 60 for m in row] for row in table]}
        legs = [{"distance": far(a, b), "duration": far(a, b) / 1000 * 60, "steps": [{"geometry": {"coordinates": [[a["lon"], a["lat"]], [a["lon"], b["lat"]], [b["lon"], b["lat"]]]}}]}
                for a, b in zip(at, at[1:])]
        return {"routes": [{"legs": legs}]}
    return get


@pytest.fixture
def calls(monkeypatch):
    found = []
    monkeypatch.setattr(roads, "_get", fake_server(found))
    return found


A, B = {"lat": 37.0, "lon": 127.0}, {"lat": 37.09, "lon": 127.0}  # 직선 10km


def test_road_time_replaces_the_straight_line_guess(calls):
    guess = tools.travel(A, B, True), tools.travel(A, B)
    roads.learn([A, B])
    assert tools.travel(A, B, True) == (26, 2600) and tools.travel(A, B)[0] == 55 and guess != (tools.travel(A, B, True), tools.travel(A, B))
    assert tools.travel(A, {**A, "lat": 37.005}, True)[1] == 0  # 가까우면 여전히 걷는다
    roads.learn([B, A])
    assert len(calls) == 1  # 아는 길은 다시 묻지 않는다


def test_failure_keeps_the_guess():
    before = tools.travel(A, B, True)
    assert "실패" in roads.learn([A, B]) and tools.travel(A, B, True) == before and roads.paths([A, B]) == []


def test_connection_is_reused_and_reopened_once_when_dropped(monkeypatch):
    opened = []

    class Line:
        def __init__(self, host, timeout):
            opened.append(self)
            self.used = 0

        def request(self, method, path, headers):
            self.used += 1
            if self is opened[0] and self.used == 3:
                raise ConnectionResetError

        def getresponse(self):
            return type("R", (), {"status": 200, "read": lambda self: b'{"ok": 1}'})()

        def close(self):
            pass
    monkeypatch.setattr(roads.http.client, "HTTPSConnection", Line)
    monkeypatch.setattr(roads.time, "sleep", lambda s: None)
    monkeypatch.setattr(roads, "_line_open", [])
    assert [REAL_GET("/x") for _ in range(3)] == [{"ok": 1}] * 3 and [line.used for line in opened] == [3, 1]


def test_unreachable_pairs_are_left_to_the_guess(monkeypatch):
    monkeypatch.setattr(roads, "_get", lambda path: {"distances": [[0, None, 1], [5000, 0, 1], [1, 1, 0]], "durations": [[0, None, 1], [600, 0, 1], [1, 1, 0]]})
    roads.learn([A, B, {"lat": 37.5, "lon": 127.0}])
    assert roads.between(A, B) is None and roads.between(B, A) == (5, 10)


def test_plan_uses_road_times_and_stays_valid(calls):
    state = build_graph(FakeLLM({**ICHEON, "transport": "car"})).invoke({"request": "x", "origin": SEOUL}, run_config("roads"))
    way, items = state["constraints"]["transfer"], state["itinerary"]
    assert state["violations"] == [] and way["road"][0] == pytest.approx(way["km"] * 2, abs=.2)
    assert items[0]["travel_min"] == 0  # 첫날은 출발지에서 첫 장소로 바로 간다
    for a, b in zip(items, items[1:]):
        assert b["travel_min"] == tools.travel(a, b, True)[0]
    assert [p.split("/")[1] for p in calls] == ["route", "table"]  # 표는 10초에 한 번만 받으므로 한 번만 묻는다


def test_thin_keeps_corners_and_drops_points_on_the_line():
    assert roads._thin([[0, 0], [1, 0], [2, 0], [2, 1], [2, 2]], 0.01) == [[0, 0], [2, 0], [2, 2]]


def test_web_gives_the_lines_of_the_plan_only(calls):
    server = web.make_server(FakeLLM(ICHEON), port=0)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_address[1]}"

    def ask(thread):
        request = urllib.request.Request(base + "/api/roads", json.dumps({"thread_id": thread}).encode(), {"Content-Type": "application/json"})
        with urllib.request.urlopen(request) as response:
            found = json.loads(response.read())
            return found["legs"]
    try:
        _, done = post(base + "/api/trip", {"text": "x", "origin": SEOUL})
        legs = ask(done["thread_id"])
        assert len(legs) == len(done["itinerary"]) + 1  # 가는 길과 돌아오는 길까지
        assert legs[0]["line"][0] == [SEOUL["lon"], SEOUL["lat"]] == legs[-1]["line"][-1]
        with pytest.raises(urllib.error.HTTPError):
            ask("nope")
    finally:
        server.shutdown()
        server.server_close()
