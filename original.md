# Original Workflow 구조

2026-12-28 기준으로 구현되어 동작하는 workflow의 기록이다. 이후 구조를 바꿀 때 비교하는 기준으로 쓰며, 이 문서는 갱신하지 않는다.

![Original workflow](original.png)

## 1. 출처와 구분

| 구분 | 내용 |
|---|---|
| DocentPro 원문 | 도메인 에이전트 4개, K-Means 군집, 경로 재정렬, 환각·폐업 장소 필터링, 추천 이유 설명. [LangChain 고객 사례, 2025-04-29](https://www.langchain.com/blog/customers-docentpro) |
| PDF 재설계안 | Enterprise_Multi_Agent_Architecture_10_Cases.pdf 9–11쪽. PDF 작성자의 학습용 설계이며 DocentPro의 실제 내부 구조가 아니다 |
| 이 프로젝트 | PDF 설계를 구현하고 웹 조사와 출처 검증을 더한 것. 이 문서가 설명하는 대상 |

PDF 재설계안의 흐름:

```
User → Constraints ⇄ Clarify → Dispatcher
  → Attractions | Restaurants | Hotels | Activities (병렬)
  → Join/Dedupe → Route Optimizer → Constraints Check
  → Itinerary Writer → Final Itinerary
Constraints Check 실패 → Route Optimizer 재계획, 한도 초과 → Infeasible
```

PDF와 다른 점:

- Dispatcher는 별도 노드가 아니라 분기 함수(LangGraph `Send`)로 구현했다.
- `check_data`, `research_agent`, `verify_sources`를 추가했다. 저장된 장소가 부족한 도시를 웹에서 조사하기 위해서다.

## 2. 전체 흐름

```
start → constraints ⇄ clarify
constraints → check_data
check_data → (데이터 충분) domain_agent × 최대 4
check_data → (데이터 부족) research_agent × 최대 5 → verify_sources → domain_agent
domain_agent → join → optimize_route → validate
validate → (위반 없음) write_itinerary → end
validate → (위반 있음) optimize_route
constraints | verify_sources | validate → (실패) infeasible → end
```

모델은 `gpt-6-luna` 하나만 쓴다. 거리·시간·비용 계산과 검증은 모두 코드가 한다.

## 3. 노드

| 노드 | 종류 | 하는 일 | 읽는 값 | 쓰는 값 | 도구 | 한도 |
|---|---|---|---|---|---|---|
| `start`<br>사용자 요청 | 입출력 | 앱에서 보낸 문장 | - | `request` | - | - |
| `constraints`<br>조건 추출 | LLM | 문장에서 여행 조건을 뽑고, 빠진 필수 조건을 코드로 확인한다 | `request` | `constraints`, `missing` | - | - |
| `clarify`<br>되묻기 | 사람 | 그래프를 멈추고 사용자의 답을 기다린다 | `request`, `missing`, `clarify_count` | `request`, `clarify_count` | - | 최대 3회 |
| `check_data`<br>데이터 확인 | 코드 | 저장된 장소가 일정에 충분한지 세고 조사 작업을 만든다 | `constraints` | `research_jobs` | `research_plan` | - |
| `research_agent`<br>웹 조사 | LLM + 웹 검색 | 웹을 검색해 실제 장소의 좌표·요금·시간·출처를 모은다 | `constraints` | `research` | `web_search` | 영역별 병렬, 검색 최대 6회 |
| `verify_sources`<br>출처 검증 | 코드 | 실제로 조회한 URL이 근거인 장소만 남겨 저장한다 | `constraints`, `research`, `research_jobs` | `research_report` | `verify_research`, `save_research` | 30일간 재사용 |
| `domain_agent`<br>영역별 추천 | LLM | 저장된 장소를 조회해 조건에 맞는 순서와 이유를 정한다 | `constraints` | `candidates` | `search_places` | 영역별 병렬 |
| `join`<br>후보 병합 | 코드 | 영역별 후보를 ID로 합친다 | `candidates` | `pool` | - | - |
| `optimize_route`<br>동선·시간표 | 코드 | 가까운 곳끼리 묶어 날짜별 순서와 시간을 정한다 | `pool`, `constraints`, `excluded_ids` | `itinerary`, `cost_sum` | `schedule`, `sum_cost` | - |
| `validate`<br>제약 검사 | 코드 | 휴무·운영시간·끼니·숙소·예산을 검사하고 뺄 장소를 고른다 | `itinerary`, `constraints`, `pool`, `excluded_ids`, `retry_count` | `violations`, `retry_count`, `excluded_ids` | `validate_plan`, `exclusions` | 재계획 최대 2회 |
| `write_itinerary`<br>일정 작성 | LLM | 확정된 일정에 추천 이유를 쓴다. 장소·시간·비용은 바꾸지 못한다 | `itinerary`, `constraints`, `pool`, `cost_sum` | `itinerary`, `response` | - | - |
| `infeasible`<br>실패 안내 | 코드 | 왜 일정을 만들지 못했는지 알린다 | `missing`, `violations`, `constraints` | `response` | - | - |
| `end`<br>앱에 결과 표시 | 입출력 | 지도와 표로 보여 준다 | `response`, `itinerary`, `cost_sum` | - | - | - |

## 4. 간선

| 출발 | 도착 | 조건 | 전달되는 값 |
|---|---|---|---|
| `start` | `constraints` | 항상 | `request` |
| `constraints` | `clarify` | 빠진 조건이 있음 | `missing` |
| `clarify` | `constraints` | 답변 받음 | `request` |
| `constraints` | `infeasible` | 3번 물어도 부족 | `missing` |
| `constraints` | `check_data` | 조건이 모두 있음 | `constraints` |
| `check_data` | `research_agent` | 데이터 부족 | `research_jobs` |
| `check_data` | `domain_agent` | 데이터 충분 | `constraints` |
| `research_agent` | `verify_sources` | 모두 끝나면 | `research` |
| `verify_sources` | `domain_agent` | 확인된 장소 있음 | `research_report` |
| `verify_sources` | `infeasible` | 확인된 장소 없음 | `research_report` |
| `domain_agent` | `join` | 모두 끝나면 | `candidates` |
| `join` | `optimize_route` | 항상 | `pool` |
| `optimize_route` | `validate` | 항상 | `itinerary`, `cost_sum` |
| `validate` | `write_itinerary` | 위반 없음 | `itinerary`, `violations` |
| `validate` | `optimize_route` | 위반 있음 → 재계획 | `violations`, `excluded_ids` |
| `validate` | `infeasible` | 재계획 한도 초과 | `violations` |
| `write_itinerary` | `end` | 항상 | `response`, `itinerary` |
| `infeasible` | `end` | 항상 | `response` |

## 5. State

노드는 바뀐 필드만 반환한다. 병렬 노드가 쓰는 `research`와 `candidates`는 reducer로 합친다.

| 필드 | 내용 |
|---|---|
| `request` | 사용자 문장. 되묻기 답변이 뒤에 붙는다 |
| `constraints` | 목적지, 날짜, 일수, 예산, 인원, 시간, 선호, 꼭 갈 곳 |
| `missing` | 빠진 필수 조건 |
| `clarify_count` | 되묻은 횟수 |
| `research_jobs` | 웹 조사가 필요한 영역과 개수 |
| `research` | 영역별 조사 결과와 조회한 URL (병렬 병합) |
| `research_report` | 채택한 장소와 버린 이유 |
| `candidates` | 영역별 추천 순위 (병렬 병합) |
| `pool` | 중복을 없앤 전체 후보 |
| `excluded_ids` | 재계획에서 뺄 장소 |
| `itinerary` | 일자별 시간표 |
| `cost_sum` | 총비용(원) |
| `violations` | 제약 위반 목록 |
| `retry_count` | 검증 실패 횟수 |
| `response` | 사용자에게 보낼 최종 글 |

## 6. LLM 호출

| 노드 | 출력 형식 | 출력 필드 |
|---|---|---|
| `constraints` | `ExtractedConstraints` | `destination`, `start_date`, `days`, `budget_krw`, `party_size`, `start_time`, `end_time`, `preferences`, `must_visit` |
| `research_agent` | `Research` | `places` |
| `domain_agent` | `Picks` | `picks` |
| `write_itinerary` | `Writeup` | `notes` |

## 7. 검증 규칙

**출처 검증(`verify_sources`)에서 버리는 장소**

- 폐업했거나, 출처 URL이 실제로 조회한 목록에 없는 곳
- 좌표, 요금, 운영시간이 없거나 체류 시간이 비정상인 곳
- 이미 저장된 곳, 다른 장소들의 중심에서 40km 넘게 떨어진 곳

**제약 검사(`validate`) 항목**

- 휴무일, 운영시간, 브레이크타임, 시간 겹침, 종료 시각
- 방문할 곳 유무, 끼니 수, 숙소, 꼭 갈 곳, 예산

## 8. 한도

| 항목 | 값 |
|---|---|
| 되묻기 | 최대 3회 |
| 재계획 | 최대 2회 |
| LLM 노드 오류 시 | 처음 실행을 포함해 최대 3회 시도 |
| 웹 검색 도구 | 조사 노드 하나당 최대 6회 |
| 조사 결과 재사용 | 30일 |

## 9. 알려진 한계

- 식당 선택이 동선을 충분히 고려하지 않아, 같은 지역을 하루에 두 번 오가는 일정이 나올 수 있다.
- 이동 시간은 직선거리로 추정한다. 실제 도로와 교통은 반영하지 않는다.
- 조사한 요금과 시간이 출처 페이지의 내용과 같은지는 대조하지 않는다.
- 완성된 일정을 대화로 고치는 기능은 없다.

구현: `src/travel_harness/graph.py`, `nodes.py`, `tools.py`, `spec.py`
