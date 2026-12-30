import pytest

from travel_harness import config, public_api, roads, store, tools, webpage


@pytest.fixture(autouse=True)
def no_public_api(monkeypatch):
    """테스트는 실제 API를 부르지 않는다. 키도 없는 상태에서 시작한다."""
    def blocked(*args, **kwargs):
        raise AssertionError("테스트에서 실제 API를 불렀습니다")
    monkeypatch.setattr(public_api, "_get", blocked)
    monkeypatch.delenv("TOUR_API_KEY", raising=False)


@pytest.fixture(autouse=True)
def web_search(monkeypatch):
    """기본 설정은 웹 검색을 끈 것이다. 켰을 때의 길도 계속 지키도록 테스트는 켠 채로 시작하고, 끈 길은 test_free_only.py가 확인한다."""
    monkeypatch.setattr(config, "WEB_SEARCH_ON", True)
    monkeypatch.setattr(webpage, "read", lambda url: "")


@pytest.fixture(autouse=True)
def no_roads(monkeypatch):
    """길찾기 서버도 부르지 않는다. 연결되지 않은 것처럼 두어 직선거리로 어림하게 한다."""
    def offline(path):
        raise roads.RoadError("offline")
    monkeypatch.setattr(roads, "_get", offline)
    roads._known.clear()
    roads._asked.clear()


@pytest.fixture(autouse=True)
def research_dir(tmp_path, monkeypatch):
    """조사 결과를 실제 data/researched에 쓰지 않는다."""
    for module in (store, tools):
        monkeypatch.setattr(module, "RESEARCH_DIR", tmp_path)
    return tmp_path
