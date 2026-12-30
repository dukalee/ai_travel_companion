import os
from pathlib import Path

MODEL = "gpt-6-luna"  # 이 모델만 사용한다 (CLAUDE.md)
DATA_DIR = Path(__file__).resolve().parents[2] / "data"
RESEARCH_DIR = DATA_DIR / "researched"  # 웹 조사 결과. 도시마다 JSON 하나
RESEARCH_TTL_DAYS = 30
ROAD_SERVER = "https://routing.openstreetmap.de/routed-car"  # 도로 길찾기(OSRM). 이용 조건은 roads.py
WEB_SEARCH_ON = False  # 끄면 공공 API, 공공 파일, 공식 홈페이지만 쓴다. 켜면 모자란 것을 OpenAI 웹 검색으로 찾고 평점도 쓴다
WEB_SEARCH = {"type": "web_search",
              "user_location": {"type": "approximate", "country": "KR", "timezone": "Asia/Seoul"}}
MAX_SEARCHES = 6  # research_agent 호출 하나가 쓸 수 있는 도구 호출 수
MAX_HOMEPAGES = 6  # research_agent 호출 하나가 읽는 공식 홈페이지 수
MAX_CLARIFY = 20  # 필수 조건이 찰 때까지 대화한다. 끝없이 이어질 때만 막는 안전 한도
MAX_REPLAN = 2
MAX_PLAN = 3  # 플래너 에이전트가 짜는 횟수. 넘으면 플래너가 짠 것 중 쓸 수 있는 안이나 코드가 짠 안을 쓴다
MAX_RESEARCH = 2  # 요청 하나에서 웹 조사를 하는 횟수. 꼭 필요한 장소가 모자랄 때만 두 번째를 한다


def load_env(path: Path = DATA_DIR.parent / ".env") -> None:
    """.env의 KEY=값을 환경 변수로 올린다. 이미 설정된 값은 그대로 둔다."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        key, sep, value = line.strip().partition("=")
        value = value.strip().strip("\"'")
        if sep and value and not key.startswith("#"):
            os.environ.setdefault(key.strip(), value)
