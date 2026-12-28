# HARNESS ARCHITECTURE

![HARNESS ARCHITECTURE](HARNESS_ARCHITECTURE.png)

흐름과 코드는 [PRD.md](PRD.md) 4장에 있다. PDF 10–11쪽 재설계안을 따르며, 아래 컬럼·타입과 `pool`, `excluded_ids`, `clarify_count` 등은 이 프로젝트의 제안이다.

## 노드
| 노드 | 종류 | 입력 | 출력 | 담당 에이전트 | 읽는 파일 | 쓰는 파일 |
|---|---|---|---|---|---|---|
| constraints | LLM+코드 | request | constraints, missing | 조건 추출 에이전트 | user_preferences.json, places.csv, hotels.csv, researched/*.json | - |
| ask_user | LLM | request, constraints, missing | question | 대화 에이전트 | places.csv, hotels.csv, researched/*.json | - |
| clarify | 사람 | question | request, clarify_count | 사용자 | - | - |
| check_data | 코드 | constraints | research_jobs | 없음 | places.csv, hotels.csv, researched/*.json | - |
| free_api | 코드 | constraints, research_jobs | research_jobs(남은 것), api_report | 없음 | places.csv, hotels.csv, hours.json, researched/*.json (무료 API) | researched/<도시>.json (관광공사 장소만) |
| research_agent ×최대 5 | LLM+웹 검색 | domain, count, names, constraints | research | 조사 에이전트 (agents/<영역>.py) | - (웹페이지) | - |
| verify_sources | 코드 | research, research_jobs, constraints | research_report, research_round, shortage (채택한 장소는 researched/에 저장) | 없음 | places.csv, hotels.csv, researched/*.json | researched/<도시>.json |
| domain_agent ×4 | LLM+코드 | domain, constraints | candidates | 추천 에이전트 (agents/<영역>.py) | places.csv 또는 hotels.csv, researched/*.json | - |
| join | 코드 | candidates, constraints | pool (추정 위치는 카카오 로컬로 교정, 저장 안 함) | 없음 | - | - |
| optimize_route | 코드 | pool, excluded_ids | itinerary, cost_sum | 없음 | hours.json, researched/*.json | - |
| validate | 코드 | itinerary, cost_sum | violations, retry_count, excluded_ids | 없음 | hours.json, researched/*.json | - |
| write_itinerary | LLM+코드 | itinerary, constraints, pool | response, unmet_wishes | 일정 작성 에이전트 | - | - |
| infeasible | 코드 | missing, violations | response | 없음 | places.csv, hotels.csv, researched/*.json | - |
| edit_request | LLM+코드 | message, itinerary, constraints, pool, proposal, history, talk | edit, research_jobs, decision, talk, response | 수정 에이전트 | places.csv, hotels.csv, hours.json, researched/*.json | - |
| revise | 코드 | edit, itinerary, constraints, pool, passed | proposal 또는 response(안 되는 까닭) | 없음 | places.csv, hotels.csv, hours.json, researched/*.json | - |
| propose | LLM+코드 | proposal, edit, itinerary, cost_sum | proposal(설명, 추천 이유), talk | 수정 설명 에이전트 | - | - |
| confirm | 사람 | proposal | decision | 사용자 | - | - |
| apply_edit | 코드 | decision, proposal, history | itinerary, cost_sum, constraints, unmet_wishes, history, passed | 없음 | - | - |

일정을 고치는 중에는 `free_api`와 `verify_sources`가 `constraints` 대신 `edit.constraints`(바뀐 뒤의 조건)를 읽는다.

## 도구
| 함수 | 반환 | 사용 노드 |
|---|---|---|
| city_center(city) | lat, lon | constraints |
| research_plan(constraints, again) | 조사 작업 목록 | check_data |
| tour_places(city, center, jobs) | 관광공사 장소, 운영시간, 휴무, 요금 | free_api |
| drop_closed(city, report) | 행정안전부 인허가로 폐업한 식당을 뺀 결과 | free_api, verify_sources |
| exact_locations(city, places) | 카카오 로컬의 실제 위치 | join |
| web_search (OpenAI 내장) | 페이지 내용, 조회한 URL | research_agent |
| shortage(constraints) | 필수 장소가 모자란 영역 {need, have} | check_data, verify_sources, infeasible |
| verify_research(city, research) | kept, dropped | verify_sources |
| search_places(city, domain, preferences) | list[Place] | domain_agent |
| unmet_wishes(places, constraints) | 하고 싶은 것·먹고 싶은 것 중 맞는 곳이 없는 것 | check_data, optimize_route, write_itinerary |
| travel(a, b) | 분, 1인 비용 | optimize_route |
| group_poi(places, days) | 일자별 묶음 | optimize_route |
| schedule(pool, constraints, excluded) | itinerary. 식당은 앞뒤 장소에서 덜 돌아가는 곳 | optimize_route |
| sum_cost(itinerary) | int (원) | optimize_route |
| validate_plan(itinerary, constraints) | violations | validate |
| exclusions(violations, ...) | excluded_ids | validate |
| edit.research_jobs(edit, places, items) | 새로 원하는 곳의 조사 작업 | edit_request, free_api |
| edit.revise(items, places, constraints, edit, passed) | 바뀐 itinerary, constraints, 못 한 일, violations | revise |

## 주요 타입
| 타입 | 필드 |
|---|---|
| Constraints | destination, start_date, days, budget_krw, party_size, start_time, end_time, preferences, want_to_do·want_to_eat(null은 아직 안 물음, 빈 목록은 없음·추천에 맡김), must_visit, center(지도 중심: 저장된 장소의 중앙값, 없으면 LLM 추정) |
| ItineraryItem | day, place_id, start, end, cost |
| Change | kind(remove, replace, add, move, relax, improve), place_id, day, part, domain, goal(near, cheap), want, want_is_name, options |
| Proposal | title, message, itinerary, cost_sum, constraints, unmet_wishes, trip, problems |
| Violation | type(budget, hours, overlap, time, meal, lodging, must, empty), place_id, detail |

## 데이터 테이블
| 파일 | 컬럼 |
|---|---|
| places.csv | id, city, domain, name, lat, lon, price_krw, duration_min, tags, status, source_url |
| hotels.csv | id, city, name, lat, lon, price_per_night_krw, tags, status, weekend_price_krw, capacity, source_url |
| hours.json | place_id → 요일별 open/close, 휴무일 |
| researched/*.json | city, researched_at, asked, places (30일간 유효) |
| user_preferences.json | preferences, avoid, transport |
