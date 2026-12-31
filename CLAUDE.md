# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## 프로젝트

**AI Travel Companion Multi Agent harness를 구현하는 프로젝트다.** DocentPro의 AI Travel Companion 사례를 바탕으로, 여행 조건을 받아 검증된 일정을 만드는 멀티 에이전트 실행 환경(그래프, 상태, 도구, 검증, 평가)을 만든다.

## 명령 (작업 폴더에서, PowerShell)

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -e ".[dev]"
.venv\Scripts\python -m pytest -q                                    # 전체 테스트 (API 키 불필요)
.venv\Scripts\python -m pytest tests/test_graph.py -k three_day -q   # 테스트 하나
# API 키는 .env의 OPENAI_API_KEY= 에 넣는다 (cli·web 실행 때 읽음). .env 내용은 출력하지 않는다
# 공공데이터포털 키: .env의 TOUR_API_KEY (관광공사 국문 관광정보, 행정안전부 일반음식점을 각각 활용 신청). 없으면 새 도시를 찾지 못한다
.venv\Scripts\python -m travel_harness.public_api 부산          # 무료 API 키와 응답 확인
.venv\Scripts\python -m travel_harness.cli "가온시 1박 2일, 20만원, 1월 9일 출발"
.venv\Scripts\python -m travel_harness.web --port 8010          # 웹 서버 (127.0.0.1 전용)
.venv\Scripts\python -m travel_harness.web --demo --port 8010   # API 키 없이 고정 결과
.venv\Scripts\python -m travel_harness.bench                   # 벤치마크. 실제 모델 비용이 들고 몇 분 걸린다. 결과는 docs/benchmark.md
```

린터는 아직 두지 않았다. 테스트는 OpenAI 호출만 `tests/fakes.py`로 대신한다.

## 코드 구조

`src/travel_harness/`: `graph.py`(분기·그래프 조립·노드 기록), `nodes.py`(노드), `agents/`(영역별 조사·추천 지시문. 식당은 `restaurants.py`), `tools.py`(아래 일곱 파일을 `tools.이름`으로 부르게 모은 것. 새 함수는 그 파일에 쓰고 여기에 이름을 더한다: `store.py` 저장된 장소, `moves.py` 이동·비용, `wishes.py` 원하는 것과 맞는지, `research.py` 더 찾기·근거 확인, `timetable.py` 시간표, `checks.py` 제약 검사·재계획 제외, `quality.py` 아쉬운 점), `my_data.py`(내 장소 데이터 먼저 찾기, 오래된 곳만 다시 확인), `polish.py`(아쉬운 점을 모델 없이 고치기), `names.py`(말한 이름이 장소인지 동네인지 자료로 확인), `options.py`(실패했을 때 되는 안 찾기), `edit.py`(완성된 일정 고치기), `suggest.py`(추천 카드), `planner.py`(플래너 에이전트에게 줄 자료, 답 정리, 아쉬운 점 찾기), `bench.py`(벤치마크), `public_api.py`(공공 API), `open_data.py`(공공 파일), `webpage.py`(웹페이지 읽기), `roads.py`(도로 길찾기), `transit.py`(대중교통 구간마다 지하철·버스·택시 계산), `place_info.py`(장소 정보 팝업), `schemas.py`(LLM 출력), `trace.py`(LLM·도구 호출 기록), `spec.py`(화면용 그래프 설명), `cli.py`, `web.py`. 화면은 앱 `page.html`(`/`)과 `workflow.html`(`/workflow`) 두 개다. 앱의 결과 화면은 `mockups/plan/a-day.html` 시안에 타임라인을 더한 것으로(모든 날 타임라인 `drawLine`, 하루 시간표, 지도), 하루 안에서는 이동 구간마다 색이 다르고 시간표와 지도가 같은 색을 쓴다(`legs()`의 `color`). 완성된 일정은 대화로 고친다. 새로고침하면 서버가 대화별로 적어 둔 것(`web.Chats`, `/api/chat/<thread_id>`, 메모리)을 `restore`·`retell`이 다시 그린다. 앱에 새 이벤트나 화면 상태를 더하면 다시 그릴 때도 맞는지 확인한다. 첫 화면(`home`)은 바다 위의 타이틀(AI Travel Companion. 앱 이름은 ATC로 대화창 위와 탭에 쓴다)과 시작하기 버튼, 그 뒤에 출발지와 목적지가 바뀌며 길이 그려지는 지도이고(`title.js`. 길 모양은 미리 받아 둔 것), 누르면 대화 화면으로 넘어간다(`trip`). 채팅창 맨 위(`#route`)에 출발지와 도착지를 적어야 대화 입력이 열리고, 적은 것은 `출발지: …, 도착지: …`라는 첫 말로 보낸다(정해진 첫 질문 `nodes.OPENING`은 시작 버튼을 누른 뒤에 나온다). 사용자가 쓴 글에서 LLM이 이름과 대략적인 위치를 읽는다. '내 위치' 버튼으로 받은 좌표는 State의 `origin`에만 두고 LLM에 보내지 않는다. `tools.transfer`가 이동 수단에 맞춰 어림한 편도 시간과 비용만 `constraints.transfer`에 넣는다(대중교통이면 1인, 차면 한 대 값). 입력칸 위의 '읽은 정보'(평소 한 줄, 누르면 펼침)는 `nodes.facts`가 만든 줄을 `constraints` 노드가 끝날 때마다 받아 보여 준다(마지막 정리도 같은 함수를 쓴다). 조건이 다 모이면 `summarize`가 정리해 보여 주고, 사용자가 확인해야(`confirmed`) 일정을 짠다. 추천 에이전트가 고른 top X개(`top`)를 `plan_route`(플래너 에이전트)가 하루하루의 구조(`route`)로 엮고, 시각과 비용은 `optimize_route`가 계산한다. 검사에 걸리면 플래너가 `MAX_PLAN`회까지 다시 짜고, 그래도 안 되면 `route`를 비워 코드(`tools.schedule`)가 순서까지 짠다. 대중교통이면 `transit_agent`(교통 에이전트)가 `write_itinerary`와 동시에, 고칠 때는 `apply_edit` 뒤에 `transit.compare`가 계산한 방법 가운데 구간마다 나은 것을 고른다(State의 `transit`). 계산은 코드가 하고, `transit.settle`이 늦는 방법과 예산을 넘는 선택을 막는다. 총비용과 시간표는 `tools.travel`의 어림값 그대로다. 버스 번호는 국토교통부 TAGO(버스정류소정보, 버스노선정보)를 활용 신청한 키일 때만 나오고, 403이면 10분 동안 다시 묻지 않는다. 총비용은 `sum_cost`가 아니라 `trip_cost`를 쓴다. 같은 thread에 `{"message", "decision"}`을 넣으면 `START`가 `edit_request`(LLM이 무엇을 바꿀지 읽음) → `revise`(`edit.py`가 시간표를 다시 계산) → `propose`(LLM 설명) → `confirm`(interrupt) → `apply_edit`로 보낸다. 승인하기 전에는 `itinerary`를 바꾸지 않고, 저장된 곳에 없는 것을 원하면 `free_api`·`research_agent`·`verify_sources`를 그대로 다시 쓴다(이때 조건은 `nodes.goal`로 읽는다). 웹은 `/api/edit`와 `/api/decide`(apply, reject, undo)다. 일정을 만들지 못한 대화는 `/api/retry`가 새 thread로 이어 간다. workflow 화면은 '쉽게 보기'(기본, 노선도. 글은 `spec.py`의 `WORKFLOW["easy"]`, 역과 노선은 `workflow.html`의 `STATIONS`·`TRACKS`)와 '자세히 보기'(그래프)가 있고, 앱 안에서 `/workflow?embed=1` 서랍으로도 열린다. 이동 시간은 `roads.learn`이 받아 둔 OSRM 도로 거리로 계산하고(실패하면 직선거리), 지도의 경로 모양은 `/api/roads`가 준다. OSRM(FOSSGIS)은 1초에 1번, 1분에 평균 10번 이하로만 쓰고 출처를 표시한다. 웹에 공개하려면 OSRM을 직접 띄우고 `config.ROAD_SERVER`를 바꾼다. 장소 정보와 교통편 비교는 지도 위 팝업(`#place`)에 띄우고, 시간표에는 한 줄만 둔다(사용자가 시간표를 복잡하게 하지 말라고 했다). 장소를 누르면 `/api/place`가 여행 그래프와 따로 도는 `place_info` 그래프를 불러(관광공사 자료 먼저) `data/researched/places/`에 저장한다(사진은 주소만). 시간표 사진은 `/api/photos`가 저장된 것과 관광공사 자료로만 찾는다(LLM 없음). 지도는 MapLibre(CDN, 버전·해시 고정)와 OpenFreeMap 타일(liberty 스타일)을 쓴다(키 불필요). 웹은 `graph.stream`의 tasks(노드 시작·종료)와 custom(trace) 이벤트를 메모리에 최근 20건 남기고, workflow 화면이 `/api/runs`로 읽는다. **workflow를 고치면 관련된 것을 모두 같은 작업에서 고친다**: `spec.py`(설명, 도구 명단 `WORKFLOW["tools"]`(`trace.use`로 부르는 함수와 같아야 한다), 담당 에이전트, 읽고 쓰는 파일, 부르는 API, 쉬운 설명 `easy`), `workflow.html`의 `POS`·`ROUTES`·`STORES`와 노선도의 `STATIONS`·`TRACKS`, `PRD.md`, `HARNESS_ARCHITECTURE.md`/`.png`(그림 원본은 `docs/harness_architecture.html`. 테스트가 노드, 간선, 파일을 검사), `docs/workflow_history.html`(`VERSIONS`에 새 버전을 더하고 첫 줄 주석의 명령으로 PDF를 다시 뽑는다). `original.md`/`.pdf`는 비교 기준이라 고치지 않는다.

**내 장소 데이터를 먼저 쓴다.** 확인된 장소는 `data/researched/`에 계속 보관하고 장소마다 `checked_at`을 적는다. `data_lookup`(코드)이 `check_data` 앞에서 아는 곳을 찾고, `config.FRESH_DAYS`(숙소 7일, 식당 30일, 관광지·체험 90일)가 지난 곳만 검색 없이 그곳만 다시 확인한다. 확인하지 못한 곳은 `checked_on`이 붙어 일정에 날짜가 나온다. 폐업은 지우지 않고 `closed`로 표시한다. 장소를 찾는 기능을 더할 때도 내 데이터를 먼저 보고, 새로 찾은 곳은 `save_research`로 저장한다.

추천을 물으면 `suggest` 노드가 내 데이터에서, 모자라면 관광공사 API로 찾아 카드(`suggestions`)로 답한다. 대화 중이면 `clarify`로, 일정이 있으면 END로 간다. 모델은 고르기와 이유만 쓰고 값은 `suggest.card`가 옮긴다. 행정안전부 API는 지자체 코드(`data/open/local_codes.csv`)가 없으면 오류 없이 늘 0건을 준다.

이름을 말한 장소는 `must_visit`, 해운대 같은 동네는 `areas`(이름과 위치)다. 동네는 `tools.AREA_KM` 안의 관광지나 체험 한 곳으로 채운다. 자료에 없는 곳은 `join`이 `not_found`로 옮기고 결과에서 알린다. 필수 조건은 `nodes.REQUIRED`이고 그 순서로 묻는다. `want_to_do`·`want_to_eat`·`want_to_stay`는 `None`(안 물음)과 `[]`(없음, 추천에 맡김)이 다르다. 웹 검색과 평점은 `config.WEB_SEARCH_ON = False`로 껐다(켠 길의 테스트도 남아 있다. 끈 길은 `tests/test_free_only.py`). 모든 LLM 호출은 `trace.ask`를 거친다. 저장된 장소가 부족한 도시는 `free_api`가 관광공사 API와 공공 파일(`data/open`)로 채우고, 요금이나 시간만 빠진 곳은 `research_agent`가 공공데이터에 적힌 공식 홈페이지를 읽는다(글에 그대로 적힌 금액만). 가격을 모르면 어림하고 '추정', 사용자가 원한 곳의 요금을 모르면 '요금 확인 필요'(`price_unknown`)로 표시한다. `tools.verify_research`가 근거 없는 장소를 버린 뒤 `data/researched/`에 저장한다. 실행에 Claude 에이전트는 쓰지 않는다. 데이터는 `data/`에 있다. "가온시"는 테스트용 가상 도시, "이천"은 실제 장소의 2026-12 조사값이다(출처·추정 여부는 `data/SOURCES_icheon.md`). 새 지역은 CSV 두 개와 `hours.json`, 출처 문서를 함께 추가한다. 최저 비용에 의존하는 테스트가 있으므로 가격을 바꾸면 테스트를 함께 확인한다.

## 기술 스택

- LLM: OpenAI API (API 키는 환경 변수 `OPENAI_API_KEY`로 읽고, 코드나 저장소에 넣지 않는다)
- 모델: **`gpt-6-luna`만 사용한다.** 다른 모델을 대체(fallback)로 쓰거나 환경 변수로 바꾸게 만들지 않는다. 임베딩 등 다른 모델이 필요해지면 먼저 사용자에게 확인한다.
- 호출 방식: Responses API (`ChatOpenAI(model="gpt-6-luna", use_responses_api=True)`)
- 프레임워크: LangChain, LangGraph
- 언어: Python (참고 설계 기준)

## 근거 자료

- 원문: https://www.langchain.com/blog/customers-docentpro (The LangChain Team, 2025-04-29, LangChain의 고객 사례 글)
- 참고 설계: `C:\Users\User\Downloads\Enterprise_Multi_Agent_Architecture_10_Cases.pdf` 9–11쪽

PDF 10–11쪽의 아키텍처는 DocentPro의 실제 내부 구조가 아니라 PDF 작성자의 학습용 재설계안이다. 문서나 주석에서 두 가지를 구분해서 적는다.

원문에 있는 것:
- 관광지·식당·숙소·액티비티 전문 에이전트를 여행 플래너와 채팅에서 재사용
- K-Means 지리 군집화, 경로 재정렬, 환각·폐업 장소 필터링 (결정론적 처리)
- LLM의 추천 이유 설명, LangSmith 추적
- 별도 흐름인 다국어 오디오 가이드 (map-reduce)

## 참고 설계의 구조

PDF가 제안한 LangGraph `StateGraph` 구성이다.

```
User → Constraints ⇄ Clarify (필수 조건 누락 시 질문. 구현은 ask_user(LLM 질문) → clarify(답변 대기))
  → (구현은 조건을 정리해 확인받는 summarize 추가)
  → Dispatcher → Attractions | Restaurants | Hotels | Activities (Send 병렬)
  → Join/Dedupe → (구현은 플래너 에이전트 plan_route 추가) → Route Optimizer → Constraints Check
  → Itinerary Writer → Final Itinerary

Constraints Check 실패 → Route Optimizer 재계획, 한도 초과 시 Infeasible
```

- State: `constraints`, `candidate_map`, `itinerary`, `cost_sum`, `violations`, `retry_count`
- Tools: `search_places(city, domain)`, `travel`, `group_poi`, `schedule`, `sum_cost`, `validate_plan`
- Data (가상 도시): `places.csv`, `hotels.csv`, `hours.json`, `user_preferences.json`

## 설계 원칙 (PDF 기준)

- 거리·시간·비용 계산과 제약 검사는 LLM이 아니라 코드로 한다.
- 도메인 에이전트는 데이터에 있는 장소만 ID·가격·시간·좌표와 함께 반환하고, 최종 일정에 근거 ID를 표기한다.
- 노드는 State의 변경 필드만 반환한다. 병렬 결과는 reducer로 합친다.
- 모든 재시도에는 한도와 실패 종료 경로를 둔다.
- 로컬 데이터 → 공공 API와 공공 파일 → 공식 홈페이지 순서로 쓴다. 카카오와 네이버의 검색 결과는 약관이 AI 입력을 금지하므로 쓰지 않는다(카카오맵 링크는 괜찮다). OpenAI 외 유료 API, 예약·결제·TTS는 범위 밖이다.
- 구현 대상은 V2(데이터 조회 + 최적화 + 검증)뿐이다. V1(LLM 단독)은 만들지 않는다. 지표: 예산·시간 제약 충족률, 폐업/휴관 포함률, 이동 거리, 호출 수.

## 프로젝트 문서

- `PRD.md`: 요구사항과 LangGraph 구현 (노드 이름과 분기는 여기를 따른다)
- `HARNESS_ARCHITECTURE.md` / `.png`: 노드·도구·데이터 구조
- `PLAN.md`: 구현 순서
- `docs/benchmark.md`: 벤치마크 결과 (`bench.py`가 쓴다)

## 미결정

- 채팅 범위: 일정 고치기는 구현했다(원문의 '채팅에서 에이전트 재사용', PDF 10쪽 설계에는 없음). 대화 중이나 일정이 나온 뒤에 장소를 추천받는 것(`suggest`)도 구현했다.
