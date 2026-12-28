import pytest

from travel_harness import public_api, tools


@pytest.fixture(autouse=True)
def no_public_api(monkeypatch):
    """테스트는 실제 API를 부르지 않는다. 키도 없는 상태에서 시작한다."""
    def blocked(*args, **kwargs):
        raise AssertionError("테스트에서 실제 API를 불렀습니다")
    monkeypatch.setattr(public_api, "_get", blocked)
    for key in ("TOUR_API_KEY", "KAKAO_REST_API_KEY"):
        monkeypatch.delenv(key, raising=False)


@pytest.fixture(autouse=True)
def research_dir(tmp_path, monkeypatch):
    """조사 결과를 실제 data/researched에 쓰지 않는다."""
    monkeypatch.setattr(tools, "RESEARCH_DIR", tmp_path)
    return tmp_path
