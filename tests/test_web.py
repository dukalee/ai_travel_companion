import json
import re
import threading
import urllib.error
import urllib.request

import pytest

from travel_harness import tools, web

from .fakes import FULL, FakeLLM


@pytest.fixture
def base():
    server = web.make_server(FakeLLM({**FULL, "budget_krw": None}, FULL), port=0)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_address[1]}"
    server.shutdown()
    server.server_close()


def post(url, body, headers=None):
    """NDJSON 스트림을 읽어 (이벤트 목록, 마지막 이벤트)를 돌려준다."""
    request = urllib.request.Request(url, data=json.dumps(body).encode(),
                                     headers=headers or {"Content-Type": "application/json"})
    with urllib.request.urlopen(request) as response:
        events = [json.loads(line) for line in response]
    return events, events[-1]


def test_page_is_served(base):
    with urllib.request.urlopen(base + "/") as response:
        assert "AI Travel Companion" in response.read().decode()


def test_question_then_answer_returns_itinerary(base):
    _, first = post(base + "/api/trip", {"text": "가온시 1박 2일"})
    assert "예산" in first["question"]
    _, done = post(base + "/api/answer", {"thread_id": first["thread_id"], "text": "20만원"})
    assert "1일차" in done["response"]


@pytest.mark.parametrize("headers", [
    {"Content-Type": "text/plain"},
    {"Content-Type": "application/json", "Host": "evil.example"},
])
def test_rejects_requests_other_sites_could_send(base, headers):
    with pytest.raises(urllib.error.HTTPError) as error:
        post(base + "/api/trip", {"text": "x"}, headers)
    assert error.value.code == 403


def test_app_gets_what_was_read_from_the_talk_every_turn(base):
    read = lambda events: next(dict(e["facts"]) for e in events if e.get("facts"))
    events, first = post(base + "/api/trip", {"text": "가온시 1박 2일"})
    before = read(events)
    assert before["도착지"] == "가온시" and before["날짜"] == "2027년 1월 9일(토)부터 1월 10일(일)까지, 1박 2일"
    assert before["예산"] is None and before["숙소"] == "맡김"
    events, done = post(base + "/api/answer", {"thread_id": first["thread_id"], "text": "20만원"})
    assert read(events)["예산"] == "전체 200,000원"


def test_last_check_sends_the_whole_list_for_the_box():
    server = web.make_server(FakeLLM({**FULL, "confirmed": False}), port=0)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        _, asked = post(f"http://127.0.0.1:{server.server_address[1]}/api/trip", {"text": "가온시 1박 2일"})
    finally:
        server.shutdown()
        server.server_close()
    assert asked["type"] == "question" and asked["ready"]
    assert dict(asked["facts"])["시간"] == "첫날 09:00 출발, 마지막 날 21:00까지 귀가"
    assert all(f"{name}: {value}" in asked["question"] for name, value in asked["facts"])  # 박스와 정리글이 같다


def test_refreshed_app_can_read_the_whole_talk_again(base):
    first, asked = post(base + "/api/trip", {"text": "가온시 1박 2일"})
    thread_id = asked["thread_id"]
    assert first[0]["thread_id"] == thread_id  # 첫 답이 오기 전에 새로고침해도 이어 볼 수 있다
    second, _ = post(base + "/api/answer", {"thread_id": thread_id, "text": "20만원"})
    read = lambda after: json.loads(urllib.request.urlopen(f"{base}/api/chat/{thread_id}?after={after}").read())
    chat = read(0)
    assert chat["busy"] is False
    assert [e["text"] for e in chat["events"] if e["type"] == "me"] == ["가온시 1박 2일", "20만원"]
    sent = [{k: v for k, v in e.items() if k != "at"} for e in chat["events"] if e["type"] != "me"]
    assert sent == [*first, *second]  # 앱에 보낸 것과 순서까지 같다
    assert read(len(chat["events"]))["events"] == []
    with pytest.raises(urllib.error.HTTPError) as error:
        urllib.request.urlopen(base + "/api/chat/nope")
    assert error.value.code == 404


def test_answer_without_pending_question_is_rejected(base):
    with pytest.raises(urllib.error.HTTPError) as error:
        post(base + "/api/answer", {"thread_id": "nope", "text": "x"})
    assert error.value.code == 400


def test_port_already_in_use_is_an_error_not_a_silent_second_server(base):
    port = int(base.rsplit(":", 1)[1])
    with pytest.raises(OSError):
        web.make_server(FakeLLM(), port=port).server_close()


def nodes(events, status):
    return [(e["node"], e.get("domain")) for e in events
            if e["type"] == "node" and e["status"] == status]


def test_stream_reports_each_node_as_it_runs(base):
    events, first = post(base + "/api/trip", {"text": "가온시 1박 2일"})
    assert nodes(events, "start") == [("constraints", None), ("ask_user", None), ("clarify", None)]
    assert nodes(events, "wait") == [("clarify", None)]

    events, done = post(base + "/api/answer", {"thread_id": first["thread_id"], "text": "20만원"})
    started, finished = nodes(events, "start"), nodes(events, "done")
    assert {d for n, d in started if n == "domain_agent"} == {
        "attractions", "restaurants", "hotels", "activities"}
    assert sorted(started, key=str) == sorted(finished, key=str)
    order = [n for n, _ in finished]
    assert order[-5:-2] == ["plan_route", "optimize_route", "validate"] and set(order[-2:]) == {"write_itinerary", "transit_agent"}
    assert done["type"] == "response"


def area_of(events):
    return next(e["area"] for e in events if e["type"] == "node" and e["node"] == "constraints" and e["status"] == "done")


def test_map_area_is_sent_while_still_talking(base):
    events, last = post(base + "/api/trip", {"text": "가온시"})
    assert last["type"] == "question"
    area, stored = area_of(events), tools.search_places("가온시", "attractions")
    assert area["name"] == "가온시"
    assert min(p["lat"] for p in stored) - 0.2 < area["lat"] < max(p["lat"] for p in stored) + 0.2


@pytest.mark.parametrize("lat, lon, shown", [(33.5, 126.5, True), (None, None, False), (999, 126.5, False)])
def test_map_area_of_a_city_without_stored_places_comes_from_the_llm(lat, lon, shown):
    trip = {**FULL, "destination": "제주", "budget_krw": None, "destination_lat": lat, "destination_lon": lon}
    server = web.make_server(FakeLLM(trip), port=0)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        events, _ = post(f"http://127.0.0.1:{server.server_address[1]}/api/trip", {"text": "제주"})
        assert area_of(events) == ({"name": "제주", "lat": lat, "lon": lon} if shown else None)
    finally:
        server.shutdown()
        server.server_close()


def test_response_carries_rows_for_table_and_map(base):
    _, first = post(base + "/api/trip", {"text": "가온시 1박 2일"})
    _, done = post(base + "/api/answer", {"thread_id": first["thread_id"], "text": "20만원"})
    assert done["cost_sum"] > 0 and done["itinerary"]
    for item in done["itinerary"]:
        assert {"day", "date", "name", "start", "end", "lat", "lon", "reason"} <= set(item)
    assert any(item["reason"].startswith("설명-") for item in done["itinerary"])


def test_response_carries_trip_conditions_for_budget_and_timetable(base):
    _, first = post(base + "/api/trip", {"text": "가온시 1박 2일"})
    _, done = post(base + "/api/answer", {"thread_id": first["thread_id"], "text": "20만원"})
    trip = done["trip"]
    assert (trip["destination"], trip["days"], trip["budget_krw"]) == (
        FULL["destination"], FULL["days"], FULL["budget_krw"])
    assert trip["party_size"] >= 1 and trip["start_time"] < trip["end_time"]


def test_home_pins_outside_files_by_version_and_hash(base):
    with urllib.request.urlopen(base + "/") as response:
        page = response.read().decode()
    tags = re.findall(r'<(?:script|link)[^>]*https://[^>]*>', page)
    assert tags
    for tag in tags:
        assert re.search(r"@v?\d+\.\d+\.\d+/", tag) and 'integrity="sha384-' in tag


def test_failed_plan_sends_no_rows():
    server = web.make_server(FakeLLM({**FULL, "budget_krw": 10000}), port=0)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        _, done = post(f"http://127.0.0.1:{server.server_address[1]}/api/trip", {"text": "x"})
        assert "itinerary" not in done and "예산" in done["response"]
    finally:
        server.shutdown()
        server.server_close()


def test_plan_shows_the_timetable_once_beside_the_map_with_a_color_per_leg(base):
    with urllib.request.urlopen(base + "/") as response:
        page = response.read().decode()
    assert '<section id="list"' in page and page.index('id="list"') < page.index('id="map"')
    assert page.index('id="line"') < page.index('id="list"')  # 모든 날을 한눈에 보는 타임라인
    assert '#line .row{' in page and not re.search(r'(?<!#line )(?<!\.picks )\.row\b[^{}]*\{', page)  # 타임라인 줄 높이가 추천 카드에 번지지 않게
    assert 'id="grid"' not in page and 'id="rows"' not in page  # 같은 일정을 두 번 보여 주지 않는다
    colors = re.findall(r"#[0-9a-f]{6}", re.search(r"LEG_COLORS = \[(.*?)\]", page)[1])
    assert len(set(colors)) == len(colors) >= 8


def test_place_and_transport_details_open_over_the_map(base):
    with urllib.request.urlopen(base + "/") as response:
        page = response.read().decode()
    side = re.search(r'<section class="mapside".*?</section>', page, re.S)[0]
    assert 'id="place"' in side and "row.after(sheet)" not in page  # 시간표 안에 끼워 넣지 않는다


def test_home_shows_the_title_and_start_button_then_the_first_question(base):
    with urllib.request.urlopen(base + "/") as response:
        page = response.read().decode()
    assert '<body data-state="home"' in page and "[data-state=home]>:not(.begin){display:none!important}" in page
    begin = re.search(r'<main class="begin".*?</main>', page, re.S).group(0)
    assert re.sub(r"<[^>]+>|\s+", " ", begin).split() == ["AI", "Travel", "Companion", "시작하기"]
    routes = json.loads(re.search(r"const ROUTES = (\[.*?\]);\n", page)[1])  # 길은 미리 받아 두어 열 때마다 길찾기 서버를 부르지 않는다
    assert len(routes) >= 5 and all(r["from"] != r["to"] and len(r["line"]) > 50 for r in routes)
    assert "경로 FOSSGIS OSRM" in page[page.index("function titleMap"):page.index("let intro")]
    assert '<template id="opening">어디로 여행을 가실 예정이실까요?</template>' in page
    # 채팅창 맨 위에서 출발지와 도착지를 먼저 적는다
    chat = page[page.index('<section class="chat"'):]
    assert chat.index('id="depart"') < chat.index('id="arrive"') < chat.index('id="log"') < chat.index('id="text"')
    assert re.search(r'id="depart" required', chat) and re.search(r'id="arrive" required', chat)
