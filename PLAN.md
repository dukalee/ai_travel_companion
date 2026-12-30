# 구현 순서 (V2)

요구사항과 설계는 [PRD.md](PRD.md), 구조는 [HARNESS_ARCHITECTURE.md](HARNESS_ARCHITECTURE.md)를 따른다.

- [x] M1 뼈대: 가상환경, langgraph·langchain·langchain-openai·pytest 설치, Python 버전 호환 확인 (이 PC는 3.14)
- [x] M2 데이터와 도구: 샘플 데이터, 도구 함수. 완료 기준: 도구 테스트 통과
- [x] M3 그래프: State, 분기 함수, 가짜 LLM 노드. 완료 기준: PRD 6장의 모든 경로가 API 호출 없이 실행됨
- [x] M4 LLM 연결 (`gpt-6-luna`만 사용): 실제 호출로 구조화 출력 동작 확인
- [x] M5 CLI와 기록: interrupt 재개, 노드별 로그
- [x] 웹 UI: 요청·되묻기·결과, 실행 중인 노드를 보여 주는 그래프 화면
- [x] 웹 조사: 데이터가 없는 도시를 `gpt-6-luna` 웹 검색으로 조사하고 출처를 코드로 검증 (강릉 실제 실행 확인)
- [x] 화면 분리: 앱 `/`, 주고받는 값을 보여 주는 workflow `/workflow`
- [x] 조건 대화와 플래너: 동행, 이동 수단, 목적, 식사, 숙소까지 모으고 확인받은 뒤, 추천 top X개를 플래너 에이전트가 엮음
- [x] M6 평가: 시나리오 테스트는 가짜 LLM으로, 지표는 실제 모델 벤치마크(`python -m travel_harness.bench`, [결과](docs/benchmark.md))로 잰다
