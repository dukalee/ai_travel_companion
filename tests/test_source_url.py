import pytest

from travel_harness import tools

from .fakes import place

TOKEN = "4ca15f3a76a21f554a6e515f5344f50c4f734814d27260977c0eb574b1e0019a"


@pytest.mark.parametrize("opened, written, same", [
    # 주소에 세션 번호가 낀 같은 페이지
    ("https://a.kr/index.do%3Bjsessionid%3D951DE7?menu=1&seq=365", "https://a.kr/index.do?menu=1&seq=365", True),
    ("https://a.kr/index.do;jsessionid=951DE7?menu=1", "https://a.kr/index.do?menu=1", True),
    # 아주 긴 값의 뒤쪽을 모델이 잘못 옮긴 것
    (f"https://a.kr/index.do?menu=1&paging={TOKEN}aa11", f"https://a.kr/index.do?menu=1&paging={TOKEN}bb", True),
    # 한글을 그대로 적은 주소와 %로 바꿔 적은 주소
    ("https://a.kr/%EB%A7%A4%EC%9E%A5/x", "https://a.kr/매장/x", True),
    # 다른 페이지
    ("https://a.kr/index.do?menu=1&seq=365", "https://a.kr/index.do?menu=1&seq=366", False),
    ("https://a.kr/index.do?menu=1", "https://a.kr/kr/index.do?menu=1", False),
    (f"https://a.kr/index.do?menu=1&paging={TOKEN}", f"https://a.kr/index.do?menu=2&paging={TOKEN}", False),
])
def test_same_page_is_recognised_and_the_opened_address_is_kept(opened, written, same):
    found = {"attractions": {"places": [place("오죽헌", "attractions", source_url=written)], "sources": [opened]}}
    kept = tools.verify_research("강릉", found)["kept"]
    assert [p["source_url"] for p in kept] == ([opened] if same else [])
