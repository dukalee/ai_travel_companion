"""workflow 페이지가 그리는 그래프 설명. 실제 그래프와 다르면 테스트가 실패한다."""
from . import agents
from .config import MAX_CLARIFY, MAX_PLAN, MAX_REPLAN, MAX_HOMEPAGES, MAX_RESEARCH, MODEL, RESEARCH_TTL_DAYS


CODE = "코드 (에이전트 없음)"
PLACES = ("places.csv", "hotels.csv", "researched/*.json")
HOURS = ("hours.json", "researched/*.json")


OPEN_FILES = "open/*.csv"  # 공공 파일: 착한가격업소, 호텔 등급
# 노드가 밖에서 정보를 가져오는 API. LLM 노드의 OpenAI는 _node가 붙인다. 테스트가 실제 호출과 견준다
OSRM = "길찾기(OSRM)"
TOUR = "관광공사"
PERMITS = "행정안전부"


def _node(kind, title, does, reads=(), writes=(), schema=None, tools=(), limit="",
          agent=CODE, files_in=(), files_out="", expect=0, lanes=(), apis=(), pages="", outside=""):
    """files_in: 읽는 파일, files_out: 파일에 쓰는 내용(없으면 State에만 쓴다), expect: LLM 호출에 보통 걸리는 초,
    lanes: 영역별로 나뉘어 실행되는 노드의 영역. 지시문이 agents/<영역>.py에 있다.
    apis: 부르는 API, pages: 검색 없이 주소로 바로 여는 웹페이지, outside: 무엇을 보내고 받는지"""
    return {"kind": kind, "title": title, "does": does, "reads": list(reads), "writes": list(writes),
            "schema": schema, "tools": list(tools), "limit": limit, "agent": agent,
            "apis": [*(["OpenAI"] if kind in ("llm", "web") else []), *apis], "pages": pages, "outside": outside,
            "files_in": list(files_in), "files_out": files_out, "expect": expect,
            "lanes": {d: {"agent": f"{agents.BY_DOMAIN[d].NAME} {agent}", "file": f"agents/{d}.py"} for d in lanes}}


def _edge(source, target, when, *fields):
    return {"from": source, "to": target, "when": when, "fields": list(fields)}


WORKFLOW = {
    "model": MODEL,
    "state": {
        "request": "사용자 문장. 이어진 대화(안내원, 사용자)가 뒤에 붙는다",
        "origin": "출발지의 위치. 사용자가 쓴 곳은 LLM이 위치를 어림하고, 내 위치 버튼으로 받은 좌표는 LLM에 보내지 않는다",
        "constraints": "목적지, 날짜, 일수, 인원과 동행, 이동 수단, 여행의 목적과 속도, 하고 싶은 것, 식사 취향과 못 먹는 것, 끼니 부탁, 숙소(종류, 성급, 지역, 바라는 점), 예산, 시간, 꼭 갈 곳, 지도에 보여 줄 지역 중심(center), 출발지에서 편도 시간과 요금(transfer)",
        "missing": "빠진 필수 조건",
        "confirmed": "정리한 조건을 보고 사용자가 이대로 짜라고 했는지",
        "suggest": "추천해 달라고 한 것: 종류(액티비티, 관광지, 식당, 숙소)와 원하는 특징",
        "suggestions": "이번에 보여 줄 추천 카드: 장소, 무엇을 하는 곳, 위치, 선호도, 시간, 요금",
        "suggested": "이미 추천한 곳의 이름. 또 물으면 다른 곳을 보여 준다",
        "question": "대화 에이전트가 쓴, 사용자에게 보낼 말",
        "clarify_count": "사용자가 답한 횟수",
        "research_jobs": "더 찾아야 하는 영역과 개수. 무료 API가 채우고 남은 것만 있다",
        "api_report": "무료 API로 찾은 장소와 버린 이유",
        "research": "영역별 조사 결과와 조회한 URL (병렬 병합)",
        "research_report": "채택한 장소와 버린 이유",
        "research_round": "이번 요청에서 조사한 횟수",
        "shortage": "조사하고도 꼭 필요한 만큼 모이지 않은 영역 (필요한 수, 확인된 수)",
        "candidates": "영역별 추천 순위. 앞의 top X개만 플래너에게 넘긴다 (병렬 병합)",
        "pool": "중복을 없앤 전체 후보",
        "excluded_ids": "재계획에서 뺄 장소",
        "route": "플래너 에이전트가 정한 구조: 숙소, 날마다 가는 곳과 순서, 끼니. 비어 있으면 코드가 구조까지 정한다",
        "plan_round": "플래너가 일정을 짠 횟수",
        "draft": "제약은 지켰지만 아쉬운 점이 있어 다시 짜게 한 안. 다시 짠 안이 더 나쁘면 이것을 쓴다",
        "itinerary": "일자별 시간표",
        "cost_sum": "총비용(원)",
        "unmet_wishes": "하고 싶은 것, 먹고 싶은 것 중 일정에 넣지 못한 것",
        "violations": "제약 위반 목록",
        "retry_count": "검증 실패 횟수",
        "response": "사용자에게 보낼 최종 글",
        "message": "완성된 일정을 두고 사용자가 이번에 한 말",
        "decision": "수정안에 대한 결정 (apply 승인, reject 거절, undo 되돌리기)",
        "edit": "읽어 낸 변경: 무엇을, 어느 날, 무엇으로. 바뀐 조건도 여기에 둔다",
        "proposal": "승인을 기다리는 수정안. 승인하기 전에는 itinerary를 바꾸지 않는다",
        "passed": "권했지만 사용자가 받지 않은 장소. 다음에는 뒤로 미룬다",
        "history": "되돌릴 수 있는 이전 일정",
        "talk": "일정을 고치며 나눈 최근 대화 8개",
    },
    "nodes": {
        "start": _node("io", "사용자 요청", "앱에서 보낸 문장", writes=["request", "origin", "message", "decision"], agent="사용자"),
        "constraints": _node("llm", "조건 추출", "문장에서 여행 조건을 뽑고, 빠진 필수 조건을 코드로 확인한다. 출발지를 알면 여행지까지 도로 거리를 길찾기 서버(OSRM)에서 받아 오가는 시간과 요금을 코드로 어림한다. 앱은 여기서 정해진 지역을 바로 지도에 보여 준다",
                             ["request", "origin"], ["origin", "constraints", "missing", "confirmed", "suggest", "suggestions"], "ExtractedConstraints",
                             tools=["learn", "transfer"], agent="조건 추출 에이전트", files_in=("user_preferences.json", *PLACES), expect=2,
                             apis=[OSRM], outside="OpenAI에 대화 글을 보내 조건을 받고, OSRM에 출발지와 여행지 좌표를 보내 도로 거리와 시간을 받는다"),
        "ask_user": _node("llm", "대화로 묻기", "빠진 조건을 한 주제씩 순서대로 묻는다(목적지, 출발지, 날짜, 인원과 동행, 이동 수단, 여행의 목적, 식사, 숙소, 예산). 목적, 식사, 숙소는 상관없다고 하면 추천에 맡긴 것으로 본다",
                          ["request", "constraints", "missing"], ["question"], "FollowUp",
                          agent="대화 에이전트", files_in=PLACES, expect=2),
        "suggest": _node("llm", "추천 답하기", "추천해 달라고 하면 관광공사에서 장소를 찾아 카드로 답한다. 모델은 맞는 곳을 고르고 이유를 쓴다. 위치, 시간, 요금은 API 값을 코드가 그대로 옮기고 모르면 '확인 필요'로 적는다. 관광공사에서 못 찾으면 저장된 장소를 쓴다",
                         ["constraints", "missing", "suggest", "suggested", "itinerary", "edit", "talk"], ["question", "response", "suggestions", "suggested", "talk"], "Suggestions",
                         tools=["look_up"], limit="한 번에 5곳", agent="추천 답변 에이전트", files_in=(*PLACES, "hours.json", OPEN_FILES), expect=8,
                         apis=[TOUR, PERMITS], outside="관광공사에서 장소, 위치, 시간, 요금, 소개, 사진을 받는다. 식당이면 행정안전부에서 폐업했는지 받는다. 소개 글과 취향을 OpenAI에 보내 고르게 한다"),
        "summarize": _node("code", "조건 확인", "모은 조건을 모두 정리해 보여 주고 이대로 짤지 묻는다. 빠뜨리거나 지어내지 않게 코드가 쓴다",
                           ["constraints"], ["question"]),
        "clarify": _node("human", "답변 받기", "질문을 말풍선으로 보내고, 그래프를 멈춘 채 사용자의 답을 기다린다",
                         ["request", "missing", "question", "clarify_count", "suggestions"], ["request", "clarify_count"],
                         limit=f"최대 {MAX_CLARIFY}회", agent="사용자"),
        "check_data": _node("code", "데이터 확인", "저장된 장소가 일정에 충분한지 세고 조사 작업을 만든다. 하고 싶은 것, 먹고 싶은 것, 숙소에 바라는 것에 맞는 곳이 없으면 그것부터 찾게 한다. 예전에 조사한 도시라도 끼니나 숙소가 모자라면 다시 조사하게 한다",
                            ["constraints", "research_round"], ["research_jobs"], tools=["research_plan"], files_in=(*PLACES, "hours.json")),
        "free_api": _node("code", "무료 API 조회", "관광공사에서 장소·운영시간·요금·소개를 찾고, 공공 파일(data/open)에서 식당 메뉴 가격과 호텔 성급을 채운다. 행정안전부 인허가로 폐업한 식당을 거른다. 요금이나 시간이 빠졌는데 공식 홈페이지를 아는 곳만 조사로 넘긴다",
                          ["constraints", "research_jobs", "edit", "pool"], ["research_jobs", "api_report"],
                          tools=["tour_places", "drop_closed"], limit="무료 한도 안에서", files_in=(*PLACES, "hours.json", OPEN_FILES),
                          apis=[TOUR, PERMITS], outside="관광공사에서 장소, 시간, 요금, 소개를 받고, 행정안전부에서 식당이 폐업했는지 받는다. 메뉴 가격과 호텔 성급은 내려받아 둔 공공 파일에서 읽는다",
                          files_out="researched/<도시>.json에 관광공사 장소"),
        "research_agent": _node("llm", "홈페이지 확인", "공공데이터에 적힌 공식 홈페이지를 열어 빠진 요금과 운영시간을 읽는다. 검색은 하지 않고, 글에 그대로 적힌 금액만 쓴다. 설정(WEB_SEARCH_ON)을 켜면 대신 웹 검색으로 찾는다",
                                ["constraints"], ["research"], "PageFacts", ["read_pages"],
                                f"영역별 병렬, 홈페이지 최대 {MAX_HOMEPAGES}곳",
                                agent="조사 에이전트", pages="공식 홈페이지", expect=6,
                                outside="공공데이터에 적힌 홈페이지를 직접 열고, 그 글을 OpenAI에 보내 요금과 시간을 받는다. 검색 도구는 주지 않는다", lanes=agents.BY_DOMAIN),
        "verify_sources": _node("code", "출처 검증", "실제로 조회한 URL이 근거인 장소만 남겨 저장한다. 가격을 못 찾은 식당은 어림값을 쓰고 추정이라고 표시한다. 요금이 있는 숙소가 하나도 없으면 숙소 요금도 어림한다. 꼭 필요한 장소가 모자라면 다시 조사하게 한다",
                                ["constraints", "research", "research_jobs", "research_round", "edit"],
                                ["research_report", "research_round", "shortage"],
                                tools=["verify_research", "shortage"],
                                limit=f"{RESEARCH_TTL_DAYS}일간 재사용, 조사 최대 {MAX_RESEARCH}회", files_in=(*PLACES, "hours.json", OPEN_FILES),
                                apis=[PERMITS], outside="조사로 새로 채운 식당이 폐업했는지 행정안전부에서 받는다. 식당 가격 어림값은 공공 파일에서 읽는다",
                                files_out="researched/<도시>.json에 확인된 장소, 요금, 시간, 출처"),
        "domain_agent": _node("llm", "영역별 추천", "저장된 장소를 조회해 목적과 취향에 맞는 top X개를 고르고 이유를 쓴다. 음식을 맡겼으면 소개와 메뉴를 보고 고르고, 숙소는 바라는 것이 많이 확인된 순이다",
                              ["constraints"], ["candidates"], "Picks", ["search_places"], "영역별 병렬, top X개",
                              agent="추천 에이전트", files_in=PLACES, expect=3,
                              lanes=[d for d in agents.BY_DOMAIN if d != "must_visit"]),
        "join": _node("code", "후보 병합", "영역별 후보를 ID로 합치고, 장소 사이의 도로 거리와 시간을 길찾기 서버에서 한 번에 받는다",
                      ["candidates", "constraints"], ["pool", "constraints"], tools=["learn"],
                      apis=[OSRM], outside="장소 좌표만 보내고 도로 거리와 시간을 받는다"),
        "plan_route": _node("llm", "일정 구성", "추천받은 곳을 엮어 묵을 곳, 날마다 갈 곳과 순서, 어느 끼니를 어디서 먹을지 정한다. 시각과 비용은 정하지 않는다. 검사에 걸리면 까닭을 받아 다시 짠다",
                            ["constraints", "pool", "violations", "route", "plan_round"], ["route", "plan_round", "constraints"], "Route", ["brief"],
                            f"최대 {MAX_PLAN}회", agent="플래너 에이전트", files_in=HOURS, expect=8),
        "optimize_route": _node("code", "동선·시간표", "플래너가 정한 순서대로 시각, 이동 시간, 비용을 계산한다. 플래너가 한도 안에 못 짜면 코드가 가까운 곳끼리 묶어 순서까지 정한다. 첫날 도착하기 전과 마지막 날 돌아가는 시간은 비워 둔다",
                                ["pool", "constraints", "route", "excluded_ids"], ["itinerary", "cost_sum"],
                                tools=["lay_out", "schedule", "trip_cost"], files_in=HOURS),
        "validate": _node("code", "제약 검사", "휴무·운영시간·끼니·숙소·돌아가는 시각·예산(왕복 교통비 포함)을 검사한다. 플래너의 안이면 뜻한 대로 되지 않은 점도 찾아 돌려주고, 코드의 안이면 뺄 장소를 고른다",
                          ["itinerary", "cost_sum", "constraints", "pool", "route", "plan_round", "draft", "excluded_ids", "retry_count"],
                          ["violations", "retry_count", "excluded_ids", "route", "draft", "itinerary", "cost_sum", "constraints"],
                          tools=["validate_plan", "gaps", "exclusions"], limit=f"플래너 {MAX_PLAN}회, 코드 재계획 {MAX_REPLAN}회", files_in=HOURS),
        "write_itinerary": _node("llm", "일정 작성", "확정된 일정에 추천 이유를 쓴다. 장소·시간·비용은 바꾸지 못한다. 원하는 것 중 넣지 못한 것을 알린다",
                                 ["itinerary", "constraints", "pool", "cost_sum"], ["itinerary", "response", "unmet_wishes"],
                                 "Writeup", agent="일정 작성 에이전트", expect=5),
        "infeasible": _node("code", "실패 안내", "왜 일정을 만들지 못했는지 알린다. 장소가 부족한 것과 조건이 안 맞는 것을 구분한다",
                            ["missing", "violations", "constraints"], ["response"], files_in=(*PLACES, "hours.json")),
        "edit_request": _node("llm", "수정 요청 읽기", "완성된 일정을 두고 한 말에서 무엇을 바꿀지 읽는다. 질문이면 답하고, 새로 원하는 곳이 저장돼 있지 않으면 조사하게 한다",
                              ["message", "itinerary", "constraints", "cost_sum", "pool", "proposal", "history", "talk", "passed"],
                              ["edit", "research_jobs", "research_round", "decision", "proposal", "passed", "talk", "response", "suggest", "suggestions"], "PlanEdit",
                              agent="수정 에이전트", files_in=(*PLACES, "hours.json"), expect=4),
        "revise": _node("code", "시간표 고치기", "바꾸는 방법마다 가능한 안을 모두 짜 보고, 다른 곳을 가장 덜 건드리는 안을 고른다. 안 되면 까닭을 알리고 일정을 그대로 둔다",
                        ["edit", "itinerary", "constraints", "pool", "proposal", "passed", "talk"], ["proposal", "response", "talk"],
                        tools=["learn", "revise"], files_in=(*PLACES, "hours.json"),
                        apis=[OSRM], outside="새로 넣을 곳의 좌표를 보내 도로 거리와 시간을 받는다"),
        "propose": _node("llm", "수정안 설명", "무엇이 어떻게 달라지는지 말하고 새로 넣은 곳의 추천 이유를 쓴다. 장소·시간·비용은 바꾸지 못한다",
                         ["proposal", "edit", "itinerary", "cost_sum", "message", "talk"], ["proposal", "talk"], "EditNote",
                         agent="수정 설명 에이전트", expect=3),
        "confirm": _node("human", "승인 받기", "지금과 바뀐 뒤를 나란히 보여 주고, 그래프를 멈춘 채 사용자의 결정을 기다린다",
                         ["proposal"], ["decision"], agent="사용자"),
        "apply_edit": _node("code", "반영·되돌리기", "승인하면 일정을 바꾸고 이전 일정을 남긴다. 거절하면 그대로 두고, 되돌리기면 이전 일정을 꺼낸다",
                            ["decision", "proposal", "history", "passed", "talk", "itinerary", "cost_sum", "constraints", "unmet_wishes"],
                            ["itinerary", "cost_sum", "constraints", "unmet_wishes", "history", "passed", "proposal", "response", "talk"]),
        "end": _node("io", "앱에 결과 표시", "날짜마다 시간표와 지도를 나란히 보여 준다. 이동 구간마다 색이 다르다. 장소를 누르면 여행 그래프와 따로 도는 장소 정보(place_info.py)가 관광공사 자료에서 사진, 소개, 메뉴를 찾는다",
                     ["response", "itinerary", "cost_sum", "unmet_wishes", "route", "suggestions"], agent="앱 화면",
                     apis=[OSRM, TOUR], outside="지도에 그릴 도로 모양은 OSRM에서, 지도 그림은 OpenFreeMap에서 받는다. 시간표 사진은 관광공사에서만 받는다. 장소를 누르면 관광공사에서 소개와 사진을 받고, 거기 없는 곳만 저장된 출처 페이지를 열어 OpenAI가 읽는다"),
    },
    "edges": [
        _edge("start", "constraints", "", "request", "origin"),
        _edge("constraints", "ask_user", "빠진 조건이 있음", "missing"),
        _edge("ask_user", "clarify", "", "question"),
        _edge("clarify", "constraints", "답변 받음", "request"),
        _edge("constraints", "infeasible", f"{MAX_CLARIFY}번 답해도 부족", "missing"),
        _edge("constraints", "summarize", "모두 모음, 확인 전"),
        _edge("summarize", "clarify", "", "question"),
        _edge("constraints", "suggest", "추천을 물음", "suggest"),
        _edge("suggest", "clarify", "대화 중", "question", "suggestions"),
        _edge("edit_request", "suggest", "추천을 물음", "suggest"),
        _edge("suggest", "end", "일정이 있을 때", "response", "suggestions"),
        _edge("constraints", "check_data", "사용자가 확인함", "constraints"),
        _edge("check_data", "free_api", "데이터 부족", "research_jobs"),
        _edge("check_data", "research_agent", "웹 검색을 켰을 때", "research_jobs"),
        _edge("free_api", "research_agent", "읽을 홈페이지 있음", "research_jobs"),
        _edge("free_api", "verify_sources", "읽을 곳 없음", "research_jobs"),
        _edge("free_api", "domain_agent", "충분", "api_report"),
        _edge("check_data", "domain_agent", "데이터 충분", "constraints"),
        _edge("research_agent", "verify_sources", "모두 끝나면", "research"),
        _edge("verify_sources", "check_data", "모자라면 다시 찾기", "shortage"),
        _edge("verify_sources", "domain_agent", "확인된 장소 있음", "research_report"),
        _edge("verify_sources", "infeasible", "확인된 장소 없음", "research_report"),
        _edge("domain_agent", "join", "모두 끝나면", "candidates"),
        _edge("join", "plan_route", "", "pool"),
        _edge("plan_route", "optimize_route", "", "route"),
        _edge("optimize_route", "validate", "", "itinerary", "cost_sum"),
        _edge("validate", "write_itinerary", "위반 없음", "itinerary", "violations"),
        _edge("validate", "plan_route", "플래너가 다시 짬", "violations"),
        _edge("validate", "optimize_route", "그래도 안 되면 프로그램이 짬", "violations", "excluded_ids"),
        _edge("validate", "infeasible", "끝내 안 됨", "violations"),
        _edge("write_itinerary", "end", "", "response", "itinerary"),
        _edge("infeasible", "end", "", "response"),
        _edge("start", "edit_request", "일정이 완성된 뒤의 말", "message"),
        _edge("start", "apply_edit", "되돌리기 버튼", "decision"),
        _edge("edit_request", "free_api", "저장된 곳에 없음", "research_jobs"),
        _edge("edit_request", "revise", "바꿀 수 있음", "edit"),
        _edge("edit_request", "apply_edit", "말로 승인·거절·되돌리기", "decision"),
        _edge("edit_request", "end", "질문에 답하거나 새 여행으로", "response"),
        _edge("free_api", "revise", "수정 중", "api_report"),
        _edge("verify_sources", "revise", "수정 중", "research_report"),
        _edge("revise", "propose", "되는 안 있음", "proposal"),
        _edge("revise", "end", "되는 안 없음", "response"),
        _edge("propose", "confirm", "", "proposal"),
        _edge("confirm", "apply_edit", "승인 또는 거절", "decision"),
        _edge("apply_edit", "end", "", "itinerary", "response"),
    ],
}


def _step(node, who, does, reads, tools, writes, when="", back="", sources=()):
    """쉬운 화면의 한 줄. tools는 '이름: 하는 일', when은 늘 하지 않는 단계의 조건, back은 되돌아가는 경우,
    sources는 [분야, 부르는 곳, 받는 것, 기능이나 파일 이름]."""
    return {"node": node, "who": who, "does": does, "reads": reads, "tools": [t.split(": ") for t in tools],
            "writes": writes, "when": when, "back": back, "sources": [list(s) for s in sources]}


AI = "gpt-6-luna"
KTO, MOIS = "한국관광공사 API", "행정안전부 API"
GOOD_PRICE, HOTEL_FILE = "착한가격업소 파일", "전국호텔현황 파일"
# 처음 보는 사람을 위한 설명. 노드의 API와 파일을 빠뜨리면 테스트가 실패한다
WORKFLOW["easy"] = [
    {"title": "여행 조건 듣기", "about": "필요한 것을 다 알 때까지 한 가지씩 묻습니다.", "steps": [
        _step("constraints", "조건 정리 에이전트", "대화에서 날짜, 인원, 예산, 취향을 뽑고 아직 모르는 것을 찾습니다.",
              ["내가 쓴 말", "저장된 도시 목록", "기본 출발·귀가 시각"], [f"{AI}: 말뜻 읽기", "길찾기 서버: 여행지까지 거리와 시간"], ["여행 조건", "빠진 조건"]),
        _step("ask_user", "대화 에이전트", "빠진 조건을 한 주제씩 묻는 말을 씁니다.",
              ["여행 조건", "빠진 조건", "저장된 도시 목록"], [f"{AI}: 질문 쓰기"], ["나에게 할 질문"], when="빠진 조건이 있을 때"),
        _step("summarize", "조건 정리표", "모은 조건을 한눈에 보여 주고 이대로 짤지 묻습니다.", ["여행 조건"], [], ["확인할 조건 목록"], when="조건이 다 모였을 때"),
        _step("clarify", "나", "질문에 답하거나, 정리한 조건이 맞는지 확인합니다.", ["질문이나 조건 목록"], [], ["내 답"],
              back=f"답하면 처음으로 돌아가 조건을 다시 읽습니다 (최대 {MAX_CLARIFY}번)")]},
    {"title": "장소 찾기", "about": "저장된 장소가 충분하면 첫 줄만 하고 넘어갑니다. 웹 검색은 하지 않습니다.", "steps": [
        _step("check_data", "장소 수 확인", "저장된 식당, 숙소, 볼거리가 이번 여행에 충분한지 셉니다.", ["여행 조건", "저장된 장소"], [], ["더 찾을 목록"]),
        _step("free_api", "공공데이터 조회", "모자란 장소를 공공데이터에서 찾고, 폐업한 식당을 뺍니다.",
              ["더 찾을 목록", "저장된 장소", "착한가격업소·호텔 등급 파일"], ["한국관광공사 API: 장소, 시간, 요금, 소개", "행정안전부 API: 폐업한 식당 확인"], ["저장된 장소에 추가"], when="장소가 모자랄 때", sources=[
                  ("숙소", KTO, "위치, 객실 요금, 정원", "국문 관광정보: locationBasedList2, detailInfo2, detailCommon2"),
                  ("숙소", HOTEL_FILE, "성급", "data/open/hotel_ratings.csv (문화체육관광부)"),
                  ("식당", KTO, "위치, 메뉴, 영업시간", "국문 관광정보: locationBasedList2, detailIntro2, detailCommon2"),
                  ("식당", GOOD_PRICE, "메뉴 가격", "data/open/goodprice.csv (행정안전부)"),
                  ("식당", MOIS, "폐업 여부", "일반음식점 조회: general_restaurants_v2"),
                  ("관광·체험", KTO, "위치, 운영시간, 입장료", "국문 관광정보: locationBasedList2, detailIntro2, detailInfo2, detailCommon2"),
                  ("원한 곳", KTO, "이름으로 찾기", "국문 관광정보: searchKeyword2")]),
        _step("research_agent", "홈페이지 확인 에이전트", "요금이나 시간이 빠진 곳의 공식 홈페이지를 읽습니다.",
              ["요금이나 시간이 빠진 곳"], ["공식 홈페이지 열기: 이미 아는 주소만", f"{AI}: 적힌 요금과 시간 읽기"], ["찾은 요금과 시간"], when="읽을 홈페이지가 있을 때"),
        _step("verify_sources", "출처 검사", "출처, 위치, 요금, 시간이 확인된 곳만 남깁니다. 어림한 값에는 '추정'을 붙입니다.",
              ["찾은 요금과 시간", "저장된 장소", "착한가격업소 파일"], ["행정안전부 API: 폐업한 식당 확인"], ["저장된 장소에 추가"], when="공공데이터만으로 모자랄 때",
              back=f"끼니나 숙소가 모자라면 다시 찾습니다 (최대 {MAX_RESEARCH}번)",
              sources=[("식당", MOIS, "폐업 여부", "일반음식점 조회: general_restaurants_v2"), ("식당", GOOD_PRICE, "가격을 모를 때의 어림값", "data/open/goodprice.csv (행정안전부)")])]},
    {"title": "고르고 일정 짜기", "about": "추천과 구성은 AI가, 시간과 돈 계산은 프로그램이 합니다.", "steps": [
        _step("domain_agent", "추천 에이전트", "각자 맡은 분야에서 취향에 맞는 곳을 고르고 이유를 적습니다. 동시에 일합니다.",
              ["여행 조건", "저장된 장소"], [f"{AI}: 고르고 이유 쓰기"], ["분야별 추천"]),
        _step("join", "추천 모으기", "추천을 하나로 합치고 장소 사이의 길을 알아봅니다.", ["분야별 추천"], ["길찾기 서버: 장소 사이 거리와 시간"], ["전체 후보"]),
        _step("plan_route", "플래너 에이전트", "묵을 곳, 날마다 갈 곳과 순서, 끼니를 정합니다.", ["여행 조건", "전체 후보", "영업시간"], [f"{AI}: 하루 구성 짜기"], ["하루하루의 순서"]),
        _step("optimize_route", "시간표 계산", "도착 시각, 이동 시간, 비용을 계산합니다.", ["하루하루의 순서", "영업시간"], [], ["시간표", "총비용"]),
        _step("validate", "규칙 검사", "휴무, 영업시간, 끼니, 예산, 귀가 시각을 지켰는지 봅니다.", ["시간표", "총비용", "영업시간"], [], ["고칠 점"],
              back=f"어긋나면 플래너가 다시 짭니다 (모두 {MAX_PLAN}번). 그래도 안 되면 프로그램이 짭니다")]},
    {"title": "보여 주기", "about": "완성된 일정을 앱 화면에 펼칩니다.", "steps": [
        _step("write_itinerary", "설명 에이전트", "장소마다 고른 이유를 씁니다. 장소, 시간, 돈은 바꾸지 못합니다.", ["시간표", "전체 후보"], [f"{AI}: 이유 쓰기"], ["완성된 일정", "넣지 못한 것"]),
        _step("infeasible", "실패 안내", "왜 만들지 못했는지, 무엇을 바꾸면 되는지 알립니다.", ["고칠 점", "저장된 장소"], [], ["안내 글"], when="조건에 맞는 일정이 없을 때"),
        _step("end", "앱 화면", "시간표, 지도, 예산을 보여 줍니다. 장소를 누르면 사진과 소개가 뜹니다.",
              ["완성된 일정"], ["길찾기 서버: 지도에 그릴 길 모양", "한국관광공사 API: 누른 장소의 사진과 소개"], ["누른 장소의 정보"],
              sources=[("누른 장소", KTO, "소개, 사진, 메뉴, 객실 요금", "국문 관광정보: detailCommon2, detailIntro2, detailInfo2, detailImage2")])]},
    {"title": "말로 고치기", "about": "일정이 나온 뒤 바꾸고 싶은 점을 말하면 시작합니다. 승인하기 전에는 바뀌지 않습니다.", "steps": [
        _step("edit_request", "수정 요청 에이전트", "무엇을 어떻게 바꾸고 싶은지 읽습니다. 질문이면 바로 답합니다.",
              ["내가 쓴 말", "지금 일정", "저장된 장소"], [f"{AI}: 말뜻 읽기"], ["바꿀 내용"], back="원하는 곳이 저장돼 있지 않으면 '장소 찾기'를 다시 합니다"),
        _step("revise", "시간표 다시 계산", "다른 곳을 가장 덜 건드리는 방법을 찾습니다.", ["바꿀 내용", "지금 일정", "저장된 장소"], ["길찾기 서버: 새 장소까지 거리와 시간"], ["수정안"]),
        _step("propose", "수정 설명 에이전트", "무엇이 달라지는지 쉽게 풀어 씁니다.", ["수정안", "지금 일정"], [f"{AI}: 설명 쓰기"], ["달라지는 점"]),
        _step("confirm", "나", "지금 일정과 수정안을 견주어 보고 정합니다.", ["달라지는 점"], [], ["승인 또는 거절"]),
        _step("apply_edit", "일정 바꾸기", "승인하면 바꾸고, 되돌릴 수 있게 이전 일정을 남깁니다.", ["내 결정", "수정안"], [], ["새 일정", "이전 일정"])]},
    {"title": "추천만 받기", "about": "언제든 '액티비티 추천해 줘'처럼 말하면 시작합니다. 관광지, 식당, 숙소도 됩니다.", "steps": [
        _step("suggest", "추천 답변 에이전트", "공공데이터에서 찾아 취향에 맞는 곳을 카드로 보여 줍니다.",
              ["여행 조건", "지금 일정", "저장된 장소", "착한가격업소·호텔 등급 파일"], [f"{AI}: 고르고 이유 쓰기", f"{KTO}: 장소, 위치, 시간, 요금, 사진", f"{MOIS}: 폐업한 식당 확인"], ["추천 카드"], when="추천해 달라고 말했을 때",
              back="고른 곳은 일정에 넣습니다. 조건을 묻던 중이면 이어서 묻습니다", sources=[
                  ("모든 분야", KTO, "이름, 위치, 소개, 사진", "국문 관광정보: locationBasedList2, searchKeyword2, detailCommon2"),
                  ("액티비티", KTO, "운영시간, 체험료", "국문 관광정보: detailIntro2, detailInfo2"),
                  ("식당", MOIS, "폐업 여부", "일반음식점 조회: general_restaurants_v2")])]},
]
