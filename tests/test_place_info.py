"""장소를 눌렀을 때의 자세한 정보."""
import json
import threading
import urllib.error
import urllib.request

import pytest

from travel_harness import place_info, web, webpage

from .fakes import FULL, SOURCE, FakeLLM
from .test_web import post

OTHER = "https://other.example/x"
DETAIL = {"address": "강원 강릉시 1", "summary": "호수 옆 누각", "items": [{"name": "누각 관람", "price_krw": 0}], "price_note": "무료",
          "review_summary": "전망이 좋다는 말이 많습니다.",
          "pages": [{"title": "안내", "url": SOURCE, "about": ["address", "summary", "items"]}, {"title": "후기", "url": OTHER, "about": ["reviews"]}]}
PLACE = {"place_id": "w1", "name": "경포대", "domain": "attractions", "lat": 37.79, "lon": 128.89, "source_url": SOURCE}


@pytest.fixture(autouse=True)
def pages(monkeypatch):
    monkeypatch.setattr(place_info, "_read", lambda url: '<meta property="og:image" content="/a.jpg?x=1&amp;y=2">')


def test_only_what_an_opened_page_confirms_is_kept_and_reused():
    llm = FakeLLM()
    llm.detail = DETAIL
    graph = place_info.build(llm)
    info = graph.invoke({"city": "강릉", "place": PLACE})["info"]
    assert info["address"] == "강원 강릉시 1" and info["items"][0]["name"] == "누각 관람" and info["price_note"] == "무료"
    assert info["review_summary"] is None and [p["title"] for p in info["pages"]] == ["안내"]  # 후기 페이지는 조회한 적이 없다
    assert info["photos"][0]["image"] == "https://example.org/a.jpg?x=1&y=2"
    assert graph.invoke({"city": "강릉", "place": PLACE})["info"] == info and len(llm.looked) == 1


def test_nothing_confirmed_is_not_saved():
    llm = FakeLLM()
    llm.detail = {**DETAIL, "pages": DETAIL["pages"][1:]}
    graph = place_info.build(llm)
    for _ in range(2):
        info = graph.invoke({"city": "강릉", "place": PLACE})["info"]
    assert info["address"] is None and info["items"] == [] and info["photos"] == [] and len(llm.looked) == 2


def test_site_banners_and_logos_are_not_photos(monkeypatch):
    tag = '<meta content="{}" property="og:image">'
    pages = {"https://a.kr/1": tag.format("https://a.kr/same.png"), "https://a.kr/2": tag.format("https://a.kr/same.png"),
             "https://b.kr/": tag.format("https://b.kr/logo_og.png"), "https://c.kr/": tag.format("javascript:x"), "https://d.kr/": tag.format("https://d.kr/p.jpg")}
    monkeypatch.setattr(place_info, "_read", pages.get)
    assert [p["image"] for p in place_info.photos([{"url": u, "title": "t"} for u in pages], "경포대")] == ["https://d.kr/p.jpg"]


def test_same_photo_in_two_sizes_is_shown_once(monkeypatch):
    monkeypatch.setattr(place_info, "_read", lambda url: '<meta property="og:image" content="/750_750_a.jpg"><img alt="경포대" src="/300_300_a.jpg"><img alt="경포대" src="/300_300_b.jpg">')
    assert [p["image"] for p in place_info.photos([{"url": "https://a.kr/x", "title": "t"}], "경포대")] == ["https://a.kr/750_750_a.jpg", "https://a.kr/300_300_b.jpg"]


def test_body_photos_need_the_place_name(monkeypatch):
    monkeypatch.setattr(place_info, "_read", lambda url: '<img src="/1.jpg" alt="강릉 경포대 야경"><img src="/2.jpg" alt="광고"><img src="/3.jpg">')
    assert [p["image"] for p in place_info.photos([{"url": "https://a.kr/x", "title": "t"}], "경포대")] == ["https://a.kr/1.jpg"]


@pytest.mark.parametrize("url", ["http://127.0.0.1/", "http://localhost:8010/", "http://192.168.0.1/", "http://169.254.169.254/", "file:///c:/x", "http:///x"])
def test_never_opens_local_addresses(url):
    assert not webpage.public(url)


def test_web_answers_only_for_places_in_the_plan():
    from .fakes import good_research
    llm = FakeLLM({**FULL, "destination": "강릉", "budget_krw": 1000000}, research=good_research)
    llm.detail = DETAIL
    server = web.make_server(llm, port=0)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_address[1]}"

    def ask(**body):
        request = urllib.request.Request(base + "/api/place", json.dumps(body).encode(), {"Content-Type": "application/json"})
        with urllib.request.urlopen(request) as response:
            return json.loads(response.read())
    try:
        _, done = post(base + "/api/trip", {"text": "x"})
        first = done["itinerary"][0]
        assert ask(thread_id=done["thread_id"], place_id=first["place_id"])["summary"] == "호수 옆 누각"
        assert llm.looked[0]["name"] == first["name"]
        for wrong in ({"thread_id": done["thread_id"], "place_id": "zz"}, {"thread_id": "nope", "place_id": first["place_id"]}, {"thread_id": None}):
            with pytest.raises(urllib.error.HTTPError):
                ask(**wrong)
    finally:
        server.shutdown()
        server.server_close()


def test_timetable_photos_come_from_public_data_without_the_model(monkeypatch):
    asked = []

    def about(city, place):
        asked.append(place["place_id"])
        return {"address": "강원 강릉시 1", "summary": None, "items": [], "pages": [{"title": "한국관광공사", "url": SOURCE, "about": []}],
                "photos": [{"image": "https://t.kr/1.jpg", "url": SOURCE, "title": "한국관광공사"}]} if place["place_id"] == "w1" else None
    monkeypatch.setattr(place_info, "_public_data", about)
    places = [PLACE, {**PLACE, "place_id": "w2"}, PLACE]
    assert place_info.covers("강릉", places) == {"w1": "https://t.kr/1.jpg"}
    assert sorted(asked) == ["w1", "w2"]  # 이틀 묵는 숙소도 한 번만 찾는다
    llm = FakeLLM()
    assert place_info.build(llm).invoke({"city": "강릉", "place": PLACE})["info"]["address"] == "강원 강릉시 1"
    assert not llm.looked and sorted(asked) == ["w1", "w2"]  # 누르면 저장된 것을 그대로 쓴다


def test_web_gives_photos_only_for_a_known_plan():
    server = web.make_server(FakeLLM(FULL), port=0)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_address[1]}"

    def ask(thread_id):
        request = urllib.request.Request(base + "/api/photos", json.dumps({"thread_id": thread_id}).encode(), {"Content-Type": "application/json"})
        with urllib.request.urlopen(request) as response:
            return json.loads(response.read())
    try:
        _, done = post(base + "/api/trip", {"text": "x"})
        assert ask(done["thread_id"]) == {"photos": {}}  # 가상 도시라 사진이 없다
        with pytest.raises(urllib.error.HTTPError):
            ask("nope")
    finally:
        server.shutdown()
        server.server_close()
