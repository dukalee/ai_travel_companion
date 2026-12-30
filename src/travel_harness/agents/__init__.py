"""영역별 서브에이전트. 파일 하나가 한 영역의 조사 지시(RESEARCH)와 추천 지시(RECOMMEND)를 가진다.
부르는 방법은 모두 같아서 common.py에 있다. 일정을 엮는 플래너는 planner.py, 구간마다 탈것을 정하는 교통 에이전트는 transit.py다. 모델은 모두 gpt-6-luna다."""
from . import activities, attractions, common, hotels, must_visit, planner, restaurants, transit

BY_DOMAIN = {"must_visit": must_visit, "attractions": attractions, "restaurants": restaurants,
             "hotels": hotels, "activities": activities}
