# HARNESS ARCHITECTURE

![HARNESS ARCHITECTURE](HARNESS_ARCHITECTURE.png)

그림의 원본은 [docs/harness_architecture.html](docs/harness_architecture.html)이다. 고친 뒤 첫 줄 주석의 명령으로 다시 뽑는다.

흐름과 코드는 [PRD.md](PRD.md) 4장에 있다. PDF 10–11쪽 재설계안을 따르며, 아래 컬럼·타입과 `pool`, `excluded_ids`, `clarify_count` 등은 이 프로젝트의 제안이다.

## 노드
| 노드 | 종류 | 입력 | 출력 | 담당 에이전트 | 읽는 파일 | 쓰는 파일 |
|---|---|---|---|---|---|---|
| constraints | LLM+코드 | request, origin(내 위치 좌표. LLM에는 안 보냄) | origin(사용자가 적은 출발지), constraints(transfer 포함), missing, confirmed | 조건 추출 에이전트 | user_preferences.json, places.csv, hotels.csv, researched/*.json | - |
| ask_user | LLM | request, constraints, missing | question | 대화 에이전트 | places.csv, hotels.csv, researched/*.json | - |
| suggest | LLM+코드 | constraints, missing, suggest, suggested, itinerary, talk | question 또는 response, suggestions(카드), suggested, talk | 추천 답변 에이전트 | places.csv, hotels.csv, hours.json, researched/*.json, open/*.csv | researched/<도시>.json (새로 찾은 곳) |
| summarize | 코드 | constraints | question(정리한 조건) | 없음 | - | - |
| clarify | 사람 | question | request, clarify_count | 사용자 | - | - |
| data_lookup | 코드 | constraints | known(아는 곳의 수, 이미 아는 꼭 갈 곳, 다시 확인한 결과) | 없음 | places.csv, hotels.csv, researched/*.json, open/*.csv (오래된 곳만 관광공사, 행정안전부 API, 출처 페이지) | researched/<도시>.json (다시 확인한 값과 날짜) |
| check_data | 코드 | constraints | research_jobs, constraints(바로잡은 areas, must_visit, stay_near) | 없음 | places.csv, hotels.csv, researched/*.json | - |
| free_api | 코드 | constraints, research_jobs | research_jobs(남은 것), api_report | 없음 | places.csv, hotels.csv, hours.json, researched/*.json, open/*.csv (관광공사, 행정안전부 API) | researched/<도시>.json (관광공사 장소만) |
| research_agent ×최대 5 | LLM | domain, check(요금이나 시간이 빠진 곳), constraints | research | 조사 에이전트 (agents/homepage.py) | - (공식 홈페이지) | - |
| verify_sources | 코드 | research, research_jobs, constraints | research_report, research_round, shortage (채택한 장소는 researched/에 저장) | 없음 | places.csv, hotels.csv, researched/*.json | researched/<도시>.json |
| domain_agent ×4 | LLM+코드 | domain, constraints | candidates (top X 표시, 피할 곳 표시) | 추천 에이전트 (agents/<영역>.py) | places.csv 또는 hotels.csv, researched/*.json | - |
| join | 코드 | candidates, constraints | pool, constraints.rejected(피할 곳), not_found(자료에 없어 뺀 꼭 갈 곳과 동네) | 없음 | - | - |
| plan_route | LLM+코드 | constraints, pool(top X), violations, route | route, plan_round, constraints.inside_meals | 플래너 에이전트 (agents/planner.py) | hours.json, researched/*.json | - |
| optimize_route | 코드 | pool, constraints, route, excluded_ids | itinerary, cost_sum(왕복 교통비 포함), route, cautions(남은 아쉬운 점) | 없음 | hours.json, researched/*.json | - |
| validate | 코드 | itinerary, cost_sum, route, plan_round, draft | violations, retry_count, excluded_ids, route, draft (앞서 짠 안으로 되돌리면 itinerary, cost_sum, constraints) | 없음 | hours.json, researched/*.json | - |
| write_itinerary | LLM+코드 | itinerary, constraints, pool | response, unmet_wishes | 일정 작성 에이전트 | - | - |
| transit_agent | LLM+코드 | itinerary, constraints, origin, cost_sum | transit(구간마다 방법, 추천, 까닭) | 교통 에이전트 (agents/transit.py) | open/fares.csv, open/subway.json (국토교통부 API) | - |
| infeasible | 코드 | missing, violations, pool, excluded_ids | response, alternatives(바꾸면 되는 것) | 없음 | places.csv, hotels.csv, researched/*.json | - |
| edit_request | LLM+코드 | message, itinerary, constraints, pool, proposal, history, talk | edit, research_jobs, decision, talk, response | 수정 에이전트 | places.csv, hotels.csv, hours.json, researched/*.json | - |
| revise | 코드 | edit, itinerary, constraints, pool, passed | proposal 또는 response(안 되는 까닭) | 없음 | places.csv, hotels.csv, hours.json, researched/*.json | - |
| propose | LLM+코드 | proposal, edit, itinerary, cost_sum | proposal(설명, 추천 이유), talk | 수정 설명 에이전트 | - | - |
| confirm | 사람 | proposal | decision | 사용자 | - | - |
| apply_edit | 코드 | decision, proposal, history | itinerary, cost_sum, constraints, unmet_wishes, history, passed | 없음 | - | - |

일정을 고치는 중에는 `free_api`와 `verify_sources`가 `constraints` 대신 `edit.constraints`(바뀐 뒤의 조건)를 읽는다.

## 단계마다 정보를 가져오는 곳

웹 검색은 모든 단계에서 하지 않는다(`config.WEB_SEARCH_ON = False`). researched는 `data/researched/*.json`(내 장소 데이터. 계속 보관하고, 오래된 곳만 다시 확인), open은 `data/open/`(착한가격업소, 호텔 등급, 지하철역, 지역 요금)이다.

| 단계 | 노드 | 웹 검색 | API 호출 | 파일 |
|---|---|---|---|---|
| 조건 추출 | constraints | 안 함 | OpenAI, 길찾기(OSRM) | places.csv, hotels.csv, user_preferences.json, researched |
| 대화로 묻기 | ask_user | 안 함 | OpenAI | places.csv, hotels.csv, researched |
| 추천 답하기 | suggest | 안 함 | 관광공사(locationBasedList2, searchKeyword2, detailCommon2, detailIntro2, detailInfo2), 행정안전부(식당 폐업), OpenAI | places.csv, hotels.csv, hours.json, researched(쓰기도 함), open |
| 조건 확인, 답변 받기 | summarize, clarify | 안 함 | - | - |
| 내 데이터 조회 | data_lookup | 안 함 | 오래된 곳만: 관광공사(detailCommon2, detailIntro2, detailInfo2), 행정안전부(식당 폐업). 저장된 출처 페이지도 직접 엶 | places.csv, hotels.csv, researched(쓰기도 함), open |
| 데이터 확인 | check_data | 안 함 | 관광공사(searchKeyword2. 말한 이름 확인) | places.csv, hotels.csv, hours.json, researched |
| 무료 API 조회 | free_api | 안 함 | 관광공사, 행정안전부 | places.csv, hotels.csv, hours.json, researched(쓰기도 함), open |
| 홈페이지 확인 | research_agent | 안 함 | OpenAI. 공식 홈페이지도 직접 엶 | - |
| 출처 검증 | verify_sources | 안 함 | 행정안전부 | places.csv, hotels.csv, hours.json, researched(쓰기도 함), open |
| 영역별 추천 | domain_agent | 안 함 | OpenAI | places.csv 또는 hotels.csv, researched |
| 후보 병합 | join | 안 함 | 길찾기(OSRM) | - |
| 일정 구성 | plan_route | 안 함 | OpenAI | hours.json, researched |
| 동선·시간표, 제약 검사 | optimize_route, validate | 안 함 | - | hours.json, researched |
| 일정 작성 | write_itinerary | 안 함 | OpenAI | - |
| 교통편 비교 (대중교통일 때) | transit_agent | 안 함 | 국토교통부 TAGO(BusSttnInfo, BusRouteInfo. 활용 신청한 키일 때), OpenAI | open/fares.csv, open/subway.json |
| 실패 안내 | infeasible | 안 함 | - | places.csv, hotels.csv, hours.json, researched |
| 수정 요청 읽기 | edit_request | 안 함 | OpenAI | places.csv, hotels.csv, hours.json, researched |
| 시간표 고치기 | revise | 안 함 | 길찾기(OSRM) | places.csv, hotels.csv, hours.json, researched |
| 수정안 설명 | propose | 안 함 | OpenAI | - |
| 승인 받기, 반영·되돌리기 | confirm, apply_edit | 안 함 | - | - |
| 결과 화면 | end | 안 함 | 길찾기(OSRM), 관광공사(장소 정보, 시간표 사진), OpenFreeMap(지도). 관광공사에 없는 곳만 출처 페이지를 열어 OpenAI가 읽음 | researched/places(쓰기도 함) |

## 도구
| 함수 | 반환 | 사용 노드 |
|---|---|---|
| city_center(city) | lat, lon | constraints |
| transfer(city, origin, center, transport) | 출발지 이름, 편도 minutes, fare(대중교통 1인, 차 한 대), km, road(도로 km, 분) | constraints |
| roads.learn(points) | 곳곳을 잇는 도로 거리와 시간. OSRM에서 받아 메모리에 둔다. 실패하면 직선거리로 어림 | constraints, join, revise |
| roads.paths(points) | 구간마다 도로 모양과 km | 앱의 `/api/roads` (지도) |
| names.settle_names(constraints) | 말한 이름이 장소인지 동네인지와 위치를 자료로 바로잡은 것 | check_data |
| polish.polish(items, pool, constraints) | 늦은 시작, 갈 곳 없는 날, 비슷한 끼니를 고친 itinerary | optimize_route |
| quality.weak_points(items, pool, constraints) | 고칠 만한 아쉬운 점 | optimize_route |
| options.ways_out(pool, constraints, excluded) | 실제로 짜 보고 확인한 대안 | infeasible |
| my_data.known(constraints) | 영역마다 아는 곳의 수, 이미 아는 꼭 갈 곳, 다시 확인할 곳 | data_lookup |
| my_data.recheck(city, ids) | 확인됨, 폐업, 확인 못 함, 바뀐 값. 확인한 값과 날짜를 저장 | data_lookup, 장소 정보의 '다시 확인' |
| research_plan(constraints, again) | 조사 작업 목록 | check_data |
| suggest.look_up(c, asked, shown) | 추천할 곳 찾기. 내 장소 데이터 먼저, 모자라면 관광공사에서 찾아 저장. 이미 보여 준 곳은 뺀다 | suggest |
| tour_places(city, center, jobs) | 관광공사 장소, 운영시간, 휴무, 요금 | free_api, suggest |
| drop_closed(city, report) | 행정안전부 인허가로 폐업한 식당을 뺀 결과 | free_api, verify_sources |
| open_data.menu, meal_price, stars | 착한가격업소의 메뉴와 가격, 식당 가격 어림값, 호텔 성급 | free_api, verify_sources, 장소 정보 |
| read_pages(places) | 공식 홈페이지와 요금 안내 페이지의 글 | research_agent |
| guess_prices(hotels) | 요금이 적힌 숙소가 없을 때의 어림값 | verify_sources |
| web_search (OpenAI 내장) | 꺼 둠(`WEB_SEARCH_ON`). 켜면 조사 에이전트가 쓴다 | research_agent |
| shortage(constraints) | 필수 장소가 모자란 영역 {need, have} | check_data, verify_sources, infeasible |
| verify_research(city, research) | kept, dropped | verify_sources |
| search_places(city, domain, preferences) | list[Place] | domain_agent |
| stay_unmet(place, constraints) | 숙소에 바란 것 중 이 숙소에서 확인되지 않은 것 | check_data, domain_agent, summarize |
| unmet_wishes(places, constraints) | 하고 싶은 것·먹고 싶은 것·숙소에 바란 것 중 맞는 곳이 없는 것 | check_data, optimize_route, write_itinerary |
| travel(a, b, car) | 분, 비용(대중교통 1인, 차 한 대) | plan_route, optimize_route |
| transit.compare(itinerary, constraints, origin) | 구간마다 지하철·버스·택시의 길, 시간, 비용. 갈 수 없으면 까닭 | transit_agent |
| transit.settle(legs, picks, ...) | 에이전트의 선택을 확인한 결과(늦음, 예산) | transit_agent |
| planner.brief(pool, constraints) | 플래너가 읽을 자료 | plan_route |
| planner.accept(route, pool, constraints) | 쓸 수 있는 것만 남긴 구조 | plan_route |
| planner.lay_out(route, pool, constraints) | 플래너의 순서대로 계산한 itinerary | optimize_route |
| planner.gaps(route, items, pool, constraints) | 플래너의 뜻대로 되지 않은 것 | validate |
| group_poi(places, days) | 일자별 묶음 | optimize_route |
| schedule(pool, constraints, excluded) | itinerary. 식당은 앞뒤 장소에서 덜 돌아가는 곳 | optimize_route |
| sum_cost(itinerary) | 여행지에서 쓰는 돈(원) | trip_cost |
| trip_cost(itinerary, constraints) | 왕복 교통비를 더한 총비용(원) | optimize_route, validate, revise |
| day_window, meal_slots(constraints, day) | 그날 여행지에서 쓸 수 있는 시간과 먹을 끼니 | optimize_route, validate |
| validate_plan(itinerary, constraints) | violations | validate |
| exclusions(violations, ...) | excluded_ids | validate |
| edit.research_jobs(edit, places, items) | 새로 원하는 곳의 조사 작업 | edit_request, free_api |
| edit.revise(items, places, constraints, edit, passed) | 바뀐 itinerary, constraints, 못 한 일, violations | revise |

### 장소 정보 (따로 도는 그래프)
시간표 사진은 `/api/photos`가 저장된 장소 정보와 관광공사 자료에서만 찾는다(모델 없음). 앱에서 장소를 누르면 `/api/place`가 노드 하나짜리 그래프 `place_info`를 부른다. 여행 그래프의 State를 바꾸지 않으므로 수정안을 기다리는 중에도 쓸 수 있다.
`public_api.about(관광공사: 소개, 메뉴, 객실, 사진)` → 없으면 `저장된 출처 페이지를 읽는 장소 정보 에이전트(agents/details.py) → verified(연 페이지가 근거인 항목만) → photos` → `researched/places/<해시>.json(영역별 기한까지. 지나서 새로 찾지 못하면 앞의 것을 그대로)`

## 주요 타입
| 타입 | 필드 |
|---|---|
| Constraints | destination, origin, start_date, days, party_size, companions, transport(car, transit), purpose, pace(relaxed, normal, packed), budget_krw, start_time, end_time, preferences, avoid, meal_requests, want_to_stay, stay_kind, stay_min_stars, stay_near, inside_meals, rejected, want_to_do·want_to_eat(null은 아직 안 물음, 빈 목록은 없음·추천에 맡김), must_visit, areas(가고 싶은 동네의 이름과 위치), center(지도 중심: 저장된 장소의 중앙값, 없으면 LLM 추정), transfer(출발지 이름과 편도 시간·요금·거리. 모르면 null) |
| ItineraryItem | day, place_id, start, end, cost, meals_inside(안에서 먹는 끼니 수), rating·rating_url, stars |
| Route | hotel, days[{day, sights(순서대로), lunch, dinner}], note |
| Change | kind(remove, replace, add, move, relax, improve), place_id, day, part, domain, goal(near, cheap), want, want_is_name, options |
| Proposal | title, message, itinerary, cost_sum, constraints, unmet_wishes, trip, problems |
| Violation | type(budget, hours, overlap, time, meal, lodging, must, empty, transfer), place_id, detail |

## 데이터 테이블
| 파일 | 컬럼 |
|---|---|
| places.csv | id, city, domain, name, lat, lon, price_krw, duration_min, tags, status, source_url |
| hotels.csv | id, city, name, lat, lon, price_per_night_krw, tags, status, weekend_price_krw, capacity, source_url, stay_kind, stars(모르면 비움) |
| hours.json | place_id → 요일별 open/close, 휴무일 |
| researched/*.json | city, researched_at, asked(이만큼 찾아봤다는 기록, 30일), places(계속 보관. 장소마다 checked_at, 폐업하면 closed) |
| user_preferences.json | preferences, avoid, transport |
