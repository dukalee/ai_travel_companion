# PRD: AI Travel Companion Multi Agent Harness (V2)

## 1. 목표
자연어 여행 요청을 받아, 출처가 확인된 장소만으로 예산·운영시간·동선 제약을 지키는 일별 일정을 만든다. 제약을 만족할 수 없으면 이유를 알려주고 끝낸다.

근거: DocentPro 사례(LangChain Team, 2025, https://www.langchain.com/blog/customers-docentpro)를 바탕으로 한 학습용 재설계안이다. DocentPro의 실제 내부 구조가 아니다.

## 2. 범위
**포함:** 조건 추출과 되묻기, 데이터가 부족한 도시의 무료 API 조회, 웹 조사와 출처 검증, 4개 도메인 에이전트 병렬 검색, 경로 최적화, 제약 검사와 재계획, 일정 작성, 완성된 일정을 대화로 고치기, CLI와 웹 실행, 실행 기록, workflow 상세 화면
**제외:** V1(LLM 단독), 예약·결제, TTS·오디오 가이드, OpenAI 외 유료 API
**후속:** 일정 없이 장소만 추천받는 채팅, CLI에서 일정 고치기 (지금은 웹에서만)

## 3. 기능 요구사항
| ID | 요구사항 | 수용 기준 |
|---|---|---|
| F1 | 조건 추출 | 목적지·시작일·기간·예산·하고 싶은 것·먹고 싶은 것을 구조화한다 |
| F2 | 되묻기 | 목적지·시작일·일수·예산·하고 싶은 것·먹고 싶은 것이 모두 찰 때까지 LLM이 대화로 묻는다. 한 번에 하나씩, 이 순서로 묻는다(사용자가 여러 개를 한꺼번에 말하면 모두 받는다). 앞의 넷은 정하지 못하면 값을 제안하고, 뒤의 둘은 없다고 답하면 묻지 않고 추천에 맡긴 것으로 본다. 질문은 앱에서 말풍선으로 보인다. 끝없이 이어지지 않게 답변 20회를 안전 한도로 둔다 |
| F3 | 도메인 검색 | 결과의 모든 ID가 데이터에 있고 폐업 장소가 없다 |
| F4 | 경로 최적화 | 같은 입력에는 같은 결과가 나온다 (seed 고정) |
| F5 | 제약 검사 | 예산 초과, 휴관, 시간 겹침, 끼니 누락(하루 2끼, 일정이 18:30 전에 끝나면 1끼), 숙소 누락, 지정 장소 누락을 코드로 검출한다 |
| F6 | 재계획 | 위반 장소를 제외하고 다시 계산하며 최대 2회다 |
| F7 | 일정 작성 | 일별 표, 추천 이유, 근거 ID를 포함하고 일정에 없는 장소를 넣지 않는다 |
| F12 | 취향 반영 | 하고 싶은 것, 먹고 싶은 것에 맞는 곳이 저장돼 있지 않으면 그것부터 찾고(무료 API, 웹 순서), 하나마다 적어도 한 곳을 시간표에 먼저 넣는다. 못 넣은 것은 결과에 "넣지 못한 것"으로 알린다 |
| F13 | 대화로 고치기 | 완성된 일정을 두고 말하면 무엇을 바꿀지 LLM이 읽고(빼기, 바꾸기, 넣기, 옮기기, 느긋하게, 더 싸게·덜 이동하게, 날짜·일수·예산·인원·시각), 코드가 시간표와 비용을 다시 계산한다. 말하지 않은 곳은 되도록 그대로 둔다. 지금과 바뀐 뒤를 나란히 보여 주고, 사용자가 승인해야 반영한다. 반영한 것은 하나씩 되돌릴 수 있다. 원하는 곳이 저장돼 있지 않으면 같은 조사 에이전트로 찾는다. 할 수 없으면 까닭을 알리고 일정을 그대로 둔다. 목적지를 바꾸면 새 여행으로 넘긴다 |
| F11 | 무료 API 우선 | 저장된 장소가 부족하면 웹 검색보다 먼저 한국관광공사(장소, 운영시간, 휴무, 요금)를 조회하고, 행정안전부 인허가로 폐업한 식당을 거른다. 카카오 로컬은 추정한 위치를 바로잡는 데만 쓰고 저장하지 않는다. 키가 없거나 호출이 실패하면 건너뛰고 이유를 기록한다 |
| F9 | 웹 조사 | 무료 API로도 부족한 것만 `gpt-6-luna`가 웹에서 찾는다. 실제로 조회한 URL이 출처이고 좌표·요금·운영시간이 있는 장소만 채택하며, 버린 이유를 남긴다. 식당은 가격을 못 찾아도 그 도시 식당의 중간 가격으로 추정해 쓰고 "가격 추정"으로 표시한다. 끼니나 숙소가 모자라면 같은 요청에서 한 번 더 조사한다(최대 2회). 결과는 30일간 재사용하되, 필수 장소가 모자란 도시는 다시 조사한다 |
| F10 | 두 화면 | 앱(`/`)은 요청과 결과를, workflow(`/workflow`)는 실행 중인 노드와 노드가 주고받은 값·LLM 메시지·출처를 보여 준다. 노드 박스는 진행률만큼 색이 차고(LLM 응답을 기다리는 동안은 평소 걸린 시간으로 추정), 담당 에이전트와 읽고 쓰는 파일을 적는다. 앱의 "workflow 보기"를 누르면 채팅을 가리지 않고 옆에서 열려, 대화하면서 함께 볼 수 있다. 일정이 없는 동안(대화 중, 계산 중, 실패)에는 오른쪽에 해당 지역 지도를 보여 준다 |
| F8 | 기록 | 노드 이름, 소요 시간, 토큰 수, 오류, 재시도 횟수를 남긴다 |

## 4. LangGraph 구현

![HARNESS ARCHITECTURE](HARNESS_ARCHITECTURE.png)

### 4.1 파이프라인
1. `START → constraints`
2. `constraints` 뒤 조건부 분기
   - 누락 있음 → `ask_user`(LLM이 질문 작성) → `clarify`(답변 대기) → `constraints`
   - 누락 있고 답변 20회 소진 → `infeasible`
   - 충족 → `check_data`
   - `check_data`: 데이터 충분 → 도메인마다 `Send("domain_agent", ...)` (fan-out)
   - `check_data`: 데이터 부족 → `free_api` → 충분하면 `domain_agent`. 같은 요청의 재조사는 `free_api`를 건너뛰고 바로 웹 조사로 간다
   - `free_api` 뒤에도 부족 → 남은 영역마다 `Send("research_agent", ...)` → `verify_sources` → `domain_agent` (확인된 장소가 없으면 `infeasible`, 끼니·숙소가 모자라면 `check_data`로 돌아가 최대 2회까지 조사)
3. `domain_agent → join`: 같은 superstep의 실행이 모두 끝난 뒤 `join`이 한 번 실행된다 (fan-in)
4. `join → optimize_route → validate`
5. `validate` 뒤 조건부 분기
   - 위반 없음 → `write_itinerary` → END
   - 위반 있고 재시도 2회 이하 → `optimize_route`
   - 한도 초과 → `infeasible` → END

6. 완성된 일정 고치기: 같은 `thread_id`에 사용자의 말(`message`)이나 되돌리기(`decision`)를 넣으면 `START`가 이 길로 보낸다
   - `edit_request`: 질문이면 답하고 END. 목적지를 바꾸는 말이면 새 여행 요청 문장을 만들고 END. 말로 승인·거절·되돌리기를 하면 `apply_edit`
   - 저장된 곳에 없는 것을 원함 → `free_api` → `research_agent` → `verify_sources` → `revise` (한 번만 조사)
   - 바꿀 수 있음 → `revise` → 되는 안이 있으면 `propose` → `confirm`(`interrupt`로 승인 대기) → `apply_edit` → END. 되는 안이 없으면 까닭을 알리고 END
   - 승인을 기다리는 동안 다른 말을 하면 그 수정안은 버리고(이어서 바꾸라는 말이면 그 위에서) 새로 만든다

PDF의 Dispatcher 상자는 별도 노드가 아니라 2번의 분기 함수로 구현한다.

### 4.2 그래프 코드 골격
아래는 대화(`ask_user`)와 조사(`check_data`, `free_api`, `research_agent`, `verify_sources`)를 더하기 전의 골격이다. 전체는 `graph.py`를 본다.

```python
from typing import Annotated, TypedDict

from langgraph.graph import StateGraph, START, END
from langgraph.types import Send, RetryPolicy, interrupt
from langgraph.checkpoint.memory import InMemorySaver

MAX_CLARIFY = 20
MAX_REPLAN = 2


def merge_dict(a: dict, b: dict) -> dict:
    return {**a, **b}


class TravelState(TypedDict, total=False):
    request: str
    constraints: dict
    missing: list[str]
    clarify_count: int
    candidates: Annotated[dict, merge_dict]  # 병렬 쓰기: {domain: [place]}
    pool: list[dict]
    excluded_ids: list[str]
    itinerary: list[dict]
    cost_sum: int
    violations: list[dict]
    retry_count: int
    response: str


def clarify(state: TravelState):
    # 재개하면 노드가 처음부터 다시 실행되므로 interrupt 앞에 부수 효과를 두지 않는다
    answer = interrupt({"missing": state["missing"]})
    return {
        "request": f'{state["request"]}\n{answer}',
        "clarify_count": state.get("clarify_count", 0) + 1,
    }


def route_after_constraints(state: TravelState):
    if state["missing"]:
        if state.get("clarify_count", 0) >= MAX_CLARIFY:
            return "infeasible"
        return "clarify"
    domains = ["attractions", "restaurants", "activities"]
    if state["constraints"]["days"] > 1:
        domains.append("hotels")
    return [
        Send("domain_agent", {"domain": d, "constraints": state["constraints"]})
        for d in domains
    ]


def route_after_validate(state: TravelState):
    if not state["violations"]:
        return "write_itinerary"
    if state["retry_count"] <= MAX_REPLAN:
        return "optimize_route"
    return "infeasible"


def build_graph(nodes: dict):
    """nodes: 이름 -> 함수. 테스트에서는 LLM 노드를 가짜 함수로 바꿔 넣는다."""
    g = StateGraph(TravelState)
    llm_retry = RetryPolicy(max_attempts=3)
    for name in ["constraints", "domain_agent", "write_itinerary"]:
        g.add_node(name, nodes[name], retry_policy=llm_retry)
    for name in ["join", "optimize_route", "validate", "infeasible"]:
        g.add_node(name, nodes[name])
    g.add_node("clarify", clarify)

    g.add_edge(START, "constraints")
    g.add_conditional_edges(
        "constraints", route_after_constraints,
        ["clarify", "infeasible", "domain_agent"],
    )
    g.add_edge("clarify", "constraints")
    g.add_edge("domain_agent", "join")
    g.add_edge("join", "optimize_route")
    g.add_edge("optimize_route", "validate")
    g.add_conditional_edges(
        "validate", route_after_validate,
        ["write_itinerary", "optimize_route", "infeasible"],
    )
    g.add_edge("write_itinerary", END)
    g.add_edge("infeasible", END)
    return g.compile(checkpointer=InMemorySaver())
```

### 4.3 실행과 재개
```python
from langgraph.types import Command

config = {"configurable": {"thread_id": "trip-1"}, "recursion_limit": 50}
result = graph.invoke({"request": user_text}, config)
while "__interrupt__" in result:
    answer = input(f'추가 정보: {result["__interrupt__"][0].value["missing"]} > ')
    result = graph.invoke(Command(resume=answer), config)
print(result["response"])
```
여행 하나에 `thread_id` 하나를 쓴다. 다른 여행의 후보와 재시도 횟수가 섞이지 않게 하기 위해서다. 일정을 고칠 때는 같은 `thread_id`를 이어 쓴다. 상태는 메모리에 있어 서버를 다시 시작하면 사라진다.

### 4.4 LLM 사용 지점
모델은 **`gpt-6-luna` 하나만** 쓴다. 설정 파일의 상수로 두며 대체 모델은 두지 않는다. 키는 환경 변수 `OPENAI_API_KEY`로 받는다.

```python
from langchain_openai import ChatOpenAI

MODEL = "gpt-6-luna"
llm = ChatOpenAI(model=MODEL, use_responses_api=True)
structured = llm.with_structured_output(PydanticModel)  # 노드별 Pydantic 모델
```

Responses API를 쓰는 이유: 이 모델은 Chat Completions에서 `reasoning_effort="none"`일 때만 function calling을 지원한다 ([모델 문서](https://developers.openai.com/api/docs/models/gpt-6-luna)).
- `constraints`: 요청에서 조건 추출. 누락 판정은 코드가 한다.
- `ask_user`: 지금까지의 대화와, 코드가 고른 다음 항목 하나를 받아 질문을 쓴다. 답을 받고 재개할 때 LLM을 다시 부르지 않도록 `interrupt`가 있는 `clarify`와 나눴다.
- 영역별 지시문은 `agents/<영역>.py`에 있고(식당, 관광지, 숙소, 액티비티, 지정 장소), 부르는 방법은 `agents/common.py`가 공통으로 맡는다.
- `research_agent`: OpenAI `web_search` 도구로 장소를 조사한다. 조회한 URL 목록은 API가 돌려준 값을 쓴다. 페이지에 좌표가 없으면 주소로 추정하고 표시한다.
- `domain_agent`: 코드로 검색한 후보 중 ID와 이유만 고른다. 검색 결과에 없는 ID는 코드가 버린다.
- `edit_request`: 바꿀 것과, 후보 목록에서 말한 것에 맞는 곳의 ID를 고른다. 시간과 비용은 정하지 못하고, 목록에 없는 ID는 코드가 버린다.
- `propose`: 코드가 계산한 전후 값을 받아 설명과 새로 넣은 곳의 이유만 쓴다.
- `write_itinerary`: 추천 이유만 작성한다. 표는 항상 코드가 만들고, 일정에 없는 ID의 이유는 버린다.

### 4.5 결정론적 처리
- 군집 수는 여행 일수, 군집 안 순서는 최근접 이웃.
- 식당은 앞 장소에서 식당을 거쳐 다음 장소까지 걸리는 시간이 가장 짧은 곳을 고른다. LLM이 추천한 식당은 10분까지 더 돌아가도 고른다. 끼니가 모자라면 쓰지 않은 식당을 다른 날에 넣어 다시 짠다.
- 재계획 때 결과가 달라지도록 `validate`가 위반 원인 장소를 `excluded_ids`에 추가한다. 예산 초과면 비싼 항목부터 하나씩 빼고 다시 계산하며, 끼니나 숙박이 줄어드는 교체는 하지 않는다.
- 일정을 고칠 때는 날마다 가는 곳과 순서를 고정해 두고, 바꿀 자리마다 가능한 안을 모두 짜 본다. 위반이 적고, 빠지는 곳이 적고, 원하는 것을 덜 잃는 안을 먼저 고른다. "더 싸게"와 "덜 이동하게"는 한 번에 두 곳까지만 바꾸며, 이동 1분을 500원으로 쳐서 싸지만 너무 먼 곳과 가깝지만 비싼 곳을 피한다. 예산을 줄이면 새 예산에 가장 가까운 안을 고른다.
- 거리는 좌표로 계산한다 (1km 이하 도보, 그 밖에는 대중교통 1인 1,500원).

## 5. 파일 구조
```
src/travel_harness/  graph.py, nodes.py, tools.py, edit.py(일정 고치기), public_api.py(무료 API), state.py, schemas.py, config.py, cli.py,
                     agents/(영역별 조사·추천 지시: restaurants, attractions, hotels, activities, must_visit, common),
                     trace.py(LLM·도구 기록), spec.py(화면용 그래프 설명), web.py, page.html, workflow.html
data/                places.csv, hotels.csv, hours.json, user_preferences.json, researched/(무료 API와 웹 조사 결과)
tests/               test_tools.py, test_graph.py, test_cli.py, test_public_api.py, test_wishes.py, test_edit.py, test_web.py 등, fakes.py
```

## 6. 평가 시나리오
| 시나리오 | 기대 결과 |
|---|---|
| 정상 1박 2일, 20만원 | 일정 생성, 위반 0건 |
| 당일 여행 | hotels 에이전트를 실행하지 않음 |
| 예산 누락 | 질문 후 재개하여 일정 생성 |
| 방문일이 휴관일 | 대체 장소로 재계획 |
| 달성 불가능한 예산 | 재계획 2회 후 infeasible |
| LLM이 없는 ID 반환 | 해당 ID 제거 |
| 완성된 일정에서 "둘째 날을 느긋하게" | 그날만 한 곳 줄고, 승인 전에는 일정이 그대로 |
| 바꿀 수 없는 요청 | 까닭을 알리고 일정이 그대로 |

지표: 제약 충족률, 폐업·휴관 포함률(목표 0), 이동 거리, LLM 호출 수.

## 7. 가정
- Python을 쓴다.
- "가온시"는 가상 도시, "이천"은 조사값이고 그 밖의 도시는 실행 중에 조사한다. CSV 컬럼은 HARNESS_ARCHITECTURE.md의 제안을 따른다.
- 4.2는 구조를 보여 주는 골격이다. 실제 코드는 `src/travel_harness/`를 따른다.
