# PRD: AI Travel Companion Multi Agent Harness (V2)

## 1. 목표
자연어 여행 요청을 받아, 출처가 확인된 장소만으로 예산·운영시간·동선 제약을 지키는 일별 일정을 만든다. 제약을 만족할 수 없으면 이유를 알려주고 끝낸다.

근거: DocentPro 사례(LangChain Team, 2025, https://www.langchain.com/blog/customers-docentpro)를 바탕으로 한 학습용 재설계안이다. DocentPro의 실제 내부 구조가 아니다.

## 2. 범위
**포함:** 조건 추출과 되묻기, 데이터가 부족한 도시의 무료 API 조회, 웹 조사와 출처 검증, 4개 도메인 에이전트 병렬 검색, 경로 최적화, 제약 검사와 재계획, 일정 작성, 완성된 일정을 대화로 고치기, CLI와 웹 실행, 실행 기록, workflow 상세 화면
**제외:** V1(LLM 단독), 예약·결제, TTS·오디오 가이드, OpenAI 외 유료 API
**후속:** CLI에서 일정 고치기 (지금은 웹에서만)

## 3. 기능 요구사항
| ID | 요구사항 | 수용 기준 |
|---|---|---|
| F1 | 조건 추출 | 목적지, 출발지, 날짜, 인원과 동행, 이동 수단, 여행의 목적과 속도, 식사(취향, 못 먹는 것, 끼니 부탁), 숙소(종류, 성급, 지역, 바라는 점), 예산을 구조화한다 |
| F2 | 대화로 조건 모으기 | 채팅창 맨 위에 출발지와 도착지를 적어야 대화가 열린다(출발지는 '내 위치' 버튼도 된다). 시작한 뒤에는 "서울역 → 강릉" 한 줄로 남고, 일정이 나오기 전까지 바꿀 수 있다. '대화 시작하기'를 누르면 첫 말 "어디로 여행을 가실 예정이실까요?"가 나오고 적은 두 곳이 답으로 들어간다. 목적지, 출발지, 날짜(시작일과 일수), 인원과 동행, 이동 수단, 여행의 목적, 식사, 숙소(1박 이상일 때), 예산이 모두 찰 때까지 LLM이 묻는다. 한 번에 한 주제씩 묻고, 사용자가 여러 개를 한꺼번에 말하면 모두 받는다. 목적, 식사, 숙소는 "상관없다"도 답이며 추천에 맡긴 것으로 본다. 출발·귀가 시각은 묻지 않고 09:00, 21:00으로 두며, 정리해서 보여 줄 때 함께 알린다. 답변 20회를 안전 한도로 둔다 |
| F22 | 추천 답하기 | 언제든 액티비티, 관광지, 식당, 숙소를 추천해 달라고 하면 관광공사 API에서 찾아 최대 5곳을 카드로 답한다. 카드에는 장소, 무엇을 하는 곳, 위치(주소와 거리), 선호도(말한 취향과 맞는 정도와 이유), 시간, 요금, 사진이 있다. 모델은 고르기와 이유만 맡고 값은 코드가 옮긴다. 모르는 값은 '확인 필요'로 적고, 자료에 없는 평점과 인기는 말하지 않는다. 고른 곳은 일정에 넣고, 다시 물으면 다른 곳을 보여 준다. API에서 못 찾으면 저장된 장소를 쓴다 |
| F15 | 조건 확인 | 다 모으면 코드가 조건을 정리해 보여 주고, 사용자가 이대로 짜라고 해야 일정을 만든다. 바꾸는 말을 하면 다시 정리해 묻는다. 처음부터 바로 짜 달라고 하면 확인을 건너뛴다 |
| F16 | 숙소와 평점 | 숙소에 바라는 것(종류, 최소 성급, 지역 5km, 그 밖의 바람)이 가장 많이 확인된 곳을 먼저 두고, 맞는 곳이 저장돼 있지 않으면 그것부터 찾는다. 확인하지 못한 것은 "넣지 못한 것"으로 알린다. 음식을 맡기면 소개와 메뉴를 보고 고른다 |
| F17 | 플래너 에이전트 | 영역별 추천 에이전트가 고른 top X개를 받아 묵을 곳, 날마다 갈 곳과 순서, 끼니를 어디서 먹을지 정한다. 시각, 이동, 비용은 코드가 계산하고 검사한다. 제약을 어겼거나, 갈 수 없는 곳이 있거나, 바란 것이 빠졌거나, 점심이 너무 늦으면 까닭을 돌려주어 다시 짜게 한다(모두 3회). 그래도 안 되면 앞서 제약을 지킨 안을 쓰고, 없으면 코드가 순서까지 짠다. 사용자가 부탁한 끼니는 관광지나 체험 장소 안에서 먹을 수 있고, 밥값은 이 지역 식당의 중간 가격으로 어림한다 |
| F23 | 결과 화면 | 위에 모든 날을 한눈에 보는 타임라인(날마다 한 줄, 칸은 장소, 띠는 이동), 왼쪽에 그날의 시간표, 오른쪽에 큰 지도, 아래에 항목별 비용을 큰 글자로 둔다. 타임라인의 줄 이름을 누르면 그날로, '전체 보기'를 누르면 모든 날로 바뀐다. 칸을 누르면 장소가 펼쳐지고, 띠를 누르면 그 구간이 지도에 또렷해진다. 시간표에는 시각, 사진, 머무는 시간, 비용, 장소 사이의 이동을 적고, 사진은 관광공사 자료만 쓴다(모델 없음). 45분 이상 비면 '채울 곳 추천받기'로 추천(F22)을 부른다. 수정안을 볼 때는 달라진 곳에 '새로 넣음', '빠짐', '시간 바뀜'을 표시한다. 좁은 화면에서는 날짜 탭, 지도, 시간표 순서로 쌓고 타임라인은 전체를 볼 때만 보여 준다 |
| F20 | 추천 경로 | 지도에 실제 도로를 따라간 경로를 그리고 구간마다 시간과 비용을 적는다. 하루를 볼 때는 구간마다 색이 다르고(최대 8색), 시간표의 띠와 지도의 선, 이름표(1→2 14분)가 같은 색이다. 같은 길을 같은 방향으로 지나는 구간은 나란히 비켜 그린다. 전체를 볼 때는 날마다 한 색이다. 선 안의 화살표가 가는 방향을 나타내며, 구간을 고르면 나머지는 흐려진다. 출발지를 알면 가는 길과 오는 길을 시간표에 넣고, 누르면 지도에 그 길만 보여 준다. 구간마다 카카오맵 길찾기로 이어진다. 도로를 찾지 못하면 직선 점선과 어림값을 쓴다 |
| F21 | 장소 정보 | 시간표나 지도에서 장소를 누르면 지도 위로 팝업이 나온다(휴대폰에서는 아래에서 올라온다). 고른 이유, 주소, 소개, 사진, 메뉴(식당)나 객실, 요금 안내, 출처를 보여 준다. 관광공사 자료가 있으면 모델 없이 바로 보여 주고(약 0.5초), 없으면 저장된 출처 페이지를 `gpt-6-luna`가 읽는다. 영역별 기한(F29)까지 다시 쓴다. '다시 확인'을 누르면 기한과 상관없이 새로 확인하고, 바뀐 값을 알린다 |
| F25 | 교통편 비교 | 대중교통 여행이면 이동 구간마다(집에서 오가는 길 포함) 지하철, 버스, 택시의 길, 시간, 일행 전체 비용을 모두 보여 주고, 교통 에이전트(`transit_agent`)가 무엇이 나은지 정해 까닭을 쓴다. 갈 수 없는 방법은 까닭을 적는다. 지하철은 전국 역 위치 파일로 만든 노선망에서 노선, 타는 역, 갈아타는 역까지 찾는다. 버스 번호는 국토교통부(TAGO) API를 활용 신청한 키일 때만 나온다. 시간과 비용은 코드가 계산하고, 시간표에 늦는 방법과 예산을 넘는 선택은 코드가 막는다. 시간표에는 추천 한 줄만 두고 누르면 지도 위 팝업에 모두 나온다. 총비용은 대중교통 어림값 그대로이며, 추천대로 탈 때의 차이를 대화로 알린다. 일정을 고치면 다시 견준다 |
| F26 | 일정 품질 | 제약을 지켜도 첫 일정이 2시간 넘게 늦거나, 식사 말고 갈 곳이 없는 날이 있거나, 비슷한 음식이 이어지면(사용자가 원한 음식은 두 끼까지) 코드가 순서와 장소를 바꿔 고친다. 모델을 더 부르지 않는다. 못 고친 것은 알린다 |
| F27 | 이름 확인 | 말한 이름이 장소인지 동네인지, 어디인지를 관광공사 자료로 확인해 모델이 잘못 읽은 것을 바로잡는다 |
| F28 | 실패했을 때 | 예산, 꼭 갈 곳, 일수, 출발일, 귀가 시각을 바꿔 실제로 짜 본 뒤 되는 안을 최대 3개 버튼으로 보여 준다. 누르거나 다른 말을 하면 앞의 대화를 이어 다시 짠다 |
| F29 | 내 장소 데이터 | 찾아서 확인된 장소를 `data/researched/`에 계속 보관하고 장소마다 확인한 날(`checked_at`)을 적는다. 일정을 짤 때와 추천할 때 내 데이터를 먼저 쓰고, 모르는 것만 밖에서 찾는다. 확인한 지 오래된 곳(숙소 7일, 식당 30일, 관광지·체험 90일. `config.FRESH_DAYS`)만 `data_lookup`이 관광공사 번호, 저장된 출처 페이지, 식당 인허가로 그곳만 다시 확인한다(영역마다 최대 10곳, 꼭 갈 곳부터). 폐업하면 지우지 않고 표시해 쓰지 않는다. 확인하지 못하면 저장된 값을 쓰고 확인한 날짜를 일정에 알린다. 직접 넣은 CSV는 다시 확인하지 않는다 |
| F24 | 새로고침 | 앱을 새로고침해도 타이틀로 돌아가지 않고 하던 대화와 일정, 보던 날이 그대로 나온다. 답을 만드는 중이었으면 이어서 보여 준다. 대화는 서버 메모리에 최근 50건을 두고(`/api/chat/<thread_id>`), 브라우저 탭은 대화 번호와 화면 상태만 기억한다(`sessionStorage`). 새 탭을 열거나 서버를 다시 켜면 타이틀부터 시작한다 |
| F19 | 읽은 정보 | 입력칸 위에 한 줄로 지금 묻는 것과 모은 개수(막대 10칸)를 보여 준다. 누르면 읽은 조건이 여행과 취향으로 나뉘어 펼쳐지고, 방금 읽은 값은 파랗다. 말하지 않은 것은 "아직", 추천에 맡긴 것은 "맡김"으로 구분한다. 항목을 누르면 입력창에 그 이름이 들어가 바로 고쳐 적을 수 있다. 다 모이면 저절로 펼쳐지고 '이대로 일정 짜기' 버튼이 나온다. 이때 대화에는 같은 목록을 되풀이하지 않는다. 출발지와 도착지는 맨 위에 있으므로 모를 때만 목록에 적는다. 값은 LLM의 말이 아니라 State의 조건에서 코드가 만든다 |
| F18 | 피할 것 | 못 먹는 음식과 피하고 싶은 것에 걸리는 곳은 추천 에이전트가 골라내고, 코드가 재계획과 일정 고치기에서도 쓰지 않는다 |
| F3 | 도메인 검색 | 결과의 모든 ID가 데이터에 있고 폐업 장소가 없다 |
| F4 | 경로 최적화 | 같은 입력에는 같은 결과가 나온다 (seed 고정) |
| F5 | 제약 검사 | 예산 초과, 휴관, 시간 겹침, 끼니 누락(하루 2끼, 일정이 18:30 전에 끝나면 1끼), 숙소 누락, 지정 장소 누락을 코드로 검출한다 |
| F6 | 재계획 | 위반 장소를 제외하고 다시 계산하며 최대 2회다 |
| F7 | 일정 작성 | 일별 표, 추천 이유, 근거 ID를 포함하고 일정에 없는 장소를 넣지 않는다 |
| F12 | 취향 반영 | 하고 싶은 것, 먹고 싶은 것에 맞는 곳이 저장돼 있지 않으면 그것부터 찾고(관광공사 이름 검색), 하나마다 적어도 한 곳을 시간표에 먼저 넣는다. 추천 에이전트가 이름, 메뉴, 소개를 읽고 뜻이 맞는지 판단하고(해산물과 모둠회), 근거로 든 말이 자료에 없으면 코드가 버린다. 꼭 가겠다고 한 곳이 자료에 없으면 빼고 짠 뒤 알리고, 자료에는 있는데 시간·예산에 맞지 않으면 실패와 까닭을 알린다. 해운대처럼 동네 이름만 말해도(도착지에 적어도) 그 동네를 가고 싶은 곳(`areas`)으로 읽어, 그 안(3km)의 관광지나 체험을 찾고 동네마다 적어도 한 곳을 넣는다. 못 넣은 것은 결과에 "넣지 못한 것"으로 알린다 |
| F13 | 대화로 고치기 | 완성된 일정을 두고 말하면 무엇을 바꿀지 LLM이 읽고(빼기, 바꾸기, 넣기, 옮기기, 느긋하게, 더 싸게·덜 이동하게, 날짜·일수·예산·인원·시각), 코드가 시간표와 비용을 다시 계산한다. 말하지 않은 곳은 되도록 그대로 둔다. 지금과 바뀐 뒤를 나란히 보여 주고, 사용자가 승인해야 반영한다. 반영한 것은 하나씩 되돌릴 수 있다. 원하는 곳이 저장돼 있지 않으면 같은 조사 에이전트로 찾는다. 할 수 없으면 까닭을 알리고 일정을 그대로 둔다. 목적지를 바꾸면 새 여행으로 넘긴다 |
| F11 | 공공데이터로 장소 찾기 | 저장된 장소가 부족하면 한국관광공사에서 장소, 운영시간, 휴무, 요금, 소개를 찾는다. 식당 메뉴 가격과 호텔 성급은 저장소에 넣어 둔 공공 파일(`data/open`)로 채우고, 행정안전부 인허가로 폐업한 식당을 거른다. 빵집, 카페, 술집은 끼니로 쓰지 않는다. 키(`TOUR_API_KEY`)가 없으면 새 도시는 만들 수 없다고 알린다. 카카오 로컬은 약관이 AI와 다른 API 입력을 금지해 쓰지 않는다 |
| F9 | 홈페이지 확인 | 웹 검색은 끈다(`config.WEB_SEARCH_ON = False`). 공공데이터에 요금이나 시간이 빠진 곳은 거기 적힌 공식 홈페이지만 열어 `gpt-6-luna`가 읽고, 글에 그대로 적힌 금액만 쓴다. 식당 가격과, 요금이 적힌 숙소가 하나도 없을 때의 숙소 요금은 어림하고 "추정"으로 표시한다. 사용자가 원한 곳인데 요금만 모르면 "요금 확인 필요"로 넣고 합계에서 뺀다. 버린 이유를 남긴다 |
| F10 | 두 화면 | workflow는 '쉽게 보기'가 기본이다. 노드 하나가 역 하나인 노선도로, 이번에 지나간 길만 진하고 지금 하는 역이 노랗게 빛난다. 역을 누르면 누가(AI 에이전트, 프로그램, 나), 무엇을 읽고, 어떤 도구를 쓰고, 무엇을 남기는지 아래에 나온다. 끝난 실행은 다시 볼 수 있다. 좁은 화면에서는 같은 노선을 세로로 세운다. 아래의 그래프는 '자세히 보기'에 있다. 앱(`/`)은 요청과 결과를, workflow(`/workflow`)는 실행 중인 노드와 노드가 주고받은 값·LLM 메시지·출처를 보여 준다. 노드 박스는 진행률만큼 색이 차고(LLM 응답을 기다리는 동안은 평소 걸린 시간으로 추정), 담당 에이전트와 읽고 쓰는 파일을 적는다. 앱의 "workflow 보기"를 누르면 채팅을 가리지 않고 옆에서 열려, 대화하면서 함께 볼 수 있다. 일정이 없는 동안(대화 중, 계산 중, 실패)에는 오른쪽에 해당 지역 지도를 보여 준다 |
| F14 | 출발지와 왕복 이동 | 앱 이름은 ATC(AI Travel Companion)다. 첫 화면은 타이틀과 "시작하기" 버튼이고(뒤 지도에서 출발지와 목적지가 바뀌며 실제 도로가 그려진다. 길 모양은 `title.js`에 미리 받아 두었다), 누르면 바로 대화가 시작된다. 출발지도 대화에서 묻는다. 출발지의 위치는 LLM이 어림한다. "내 위치" 버튼을 누르면 브라우저 위치를 대신 쓰며, 그 좌표는 약 1km 단위로 줄여 앱 서버에만 보내고 LLM에는 보내지 않는다. 출발지에서 여행지까지의 시간과 비용을 이동 수단에 맞춰 코드가 직선거리로 어림해 첫날 도착, 마지막 날 출발, 예산에 넣고 "추정"으로 표시한다. 하루 시작 시각은 첫날 출발지에서 나서는 시각, 종료 시각은 마지막 날 출발지에 돌아오는 시각이다. 위치를 모르거나 600km보다 멀면 왕복 이동을 빼고 짜고, 뺐다고 알린다 |
| F8 | 기록 | 노드 이름, 소요 시간, 토큰 수, 오류, 재시도 횟수를 남긴다 |

## 4. LangGraph 구현

![HARNESS ARCHITECTURE](HARNESS_ARCHITECTURE.png)

### 4.1 파이프라인
1. `START → constraints`
2. `constraints` 뒤 조건부 분기
   - 누락 있음 → `ask_user`(LLM이 질문 작성) → `clarify`(답변 대기) → `constraints`
   - 누락 있고 답변 20회 소진 → `infeasible`
   - 추천을 물음 → `suggest`(내 장소 데이터에서, 모자라면 API로 찾아 카드로 답하고 다음 조건을 물음) → `clarify` → `constraints`
   - 모두 찼지만 확인 전 → `summarize`(코드가 조건을 정리) → `clarify`(답변 대기) → `constraints`
   - 사용자가 확인함 → `data_lookup`(내 장소 데이터에서 아는 곳을 찾고, 오래된 곳만 다시 확인) → `check_data`
   - `check_data`: 데이터 충분 → 도메인마다 `Send("domain_agent", ...)` (fan-out)
   - `check_data`: 데이터 부족 → `free_api` → 충분하면 `domain_agent`. 남은 것 중 읽을 홈페이지가 있으면 `research_agent`, 없으면 `verify_sources`. 재조사도 `free_api`에서 다음 후보를 본다 (웹 검색을 켰을 때만 바로 `research_agent`)
   - `free_api` 뒤에도 부족 → 남은 영역마다 `Send("research_agent", ...)` → `verify_sources` → `domain_agent` (확인된 장소가 없으면 `infeasible`, 끼니·숙소가 모자라면 `check_data`로 돌아가 최대 2회까지 조사)
3. `domain_agent → join`: 같은 superstep의 실행이 모두 끝난 뒤 `join`이 한 번 실행된다 (fan-in)
4. `join → plan_route`(플래너 에이전트) `→ optimize_route`(코드가 시각과 비용 계산) `→ validate`
5. `validate` 뒤 조건부 분기
   - 위반 없음 → `write_itinerary`와, 대중교통이면 `transit_agent`(구간마다 탈것 비교)를 동시에 → END
   - 플래너의 안에 위반이나 아쉬운 점이 있고 3회 미만 → `plan_route`
   - 플래너가 3회 안에 못 지킴 → `route`를 비우고 `optimize_route`(코드가 순서까지 짬). 위반이 남으면 재계획 2회까지 `optimize_route`
   - 한도 초과 → `infeasible` → END

6. 완성된 일정 고치기: 같은 `thread_id`에 사용자의 말(`message`)이나 되돌리기(`decision`)를 넣으면 `START`가 이 길로 보낸다
   - `edit_request`: 추천을 물으면 `suggest`로 답하고 END. 질문이면 답하고 END. 목적지를 바꾸는 말이면 새 여행 요청 문장을 만들고 END. 말로 승인·거절·되돌리기를 하면 `apply_edit`
   - 저장된 곳에 없는 것을 원함 → `free_api` → `research_agent` → `verify_sources` → `revise` (한 번만 조사)
   - 바꿀 수 있음 → `revise` → 되는 안이 있으면 `propose` → `confirm`(`interrupt`로 승인 대기) → `apply_edit` → 대중교통이고 일정이 바뀌었으면 `transit_agent` → END. 되는 안이 없으면 까닭을 알리고 END
   - 승인을 기다리는 동안 다른 말을 하면 그 수정안은 버리고(이어서 바꾸라는 말이면 그 위에서) 새로 만든다

PDF의 Dispatcher 상자는 별도 노드가 아니라 2번의 분기 함수로 구현한다.

### 4.2 그래프 코드 골격
아래는 대화(`ask_user`)와 조사(`check_data`, `free_api`, `research_agent`, `verify_sources`), 조건 확인(`summarize`), 플래너(`plan_route`)를 더하기 전의 골격이다. 전체는 `graph.py`를 본다.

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
- `constraints`: 요청에서 조건 추출. 목적지와 사용자가 적은 출발지의 대략적인 좌표도 어림한다. 누락 판정은 코드가 한다.
- `ask_user`: 지금까지의 대화와, 코드가 고른 다음 항목 하나를 받아 질문을 쓴다. 답을 받고 재개할 때 LLM을 다시 부르지 않도록 `interrupt`가 있는 `clarify`와 나눴다.
- 영역별 지시문은 `agents/<영역>.py`에 있고(식당, 관광지, 숙소, 액티비티, 지정 장소), 부르는 방법은 `agents/common.py`가 공통으로 맡는다.
- `research_agent`: 공공데이터에 적힌 공식 홈페이지를 열어 빠진 요금과 시간을 읽는다(`agents/homepage.py`). `WEB_SEARCH_ON`을 켜면 OpenAI `web_search`로 찾는다.
- 관광공사 API는 기능마다 하루 1,000번까지다(개발계정). 새 도시 하나에 130~180번을 부르고, 초당 제한에 걸리면 1초 뒤 다시 부른다.
- `domain_agent`: 코드로 검색한 후보 중 top X개의 ID와 이유, 피해야 할 곳의 ID를 고른다. X는 관광지 3×일수+2, 액티비티 2×일수+1, 식당 2×일수+3, 숙소 3이다. 나머지는 코드가 다시 짤 때 쓸 예비로 둔다. 검색 결과에 없는 ID는 코드가 버린다.
- `plan_route`: 추천받은 곳의 ID로 하루하루의 구조를 정한다. 쓸 수 있는 시간, 가까운 곳까지의 이동 시간, 쉬는 날은 코드가 미리 계산해 준다. 목록에 없거나 되풀이된 ID, 하루 한도를 넘은 곳은 코드가 뺀다.
- `suggest`: 찾은 곳 가운데 취향에 맞는 곳을 고르고, 무엇을 하는 곳인지와 이유를 쓴다. 목록에 없는 ID는 코드가 버리고, 위치·시간·요금은 쓰지 못한다.
- `edit_request`: 바꿀 것과, 후보 목록에서 말한 것에 맞는 곳의 ID를 고른다. 시간과 비용은 정하지 못하고, 목록에 없는 ID는 코드가 버린다.
- `propose`: 코드가 계산한 전후 값을 받아 설명과 새로 넣은 곳의 이유만 쓴다.
- `transit_agent`: 코드가 계산한 방법들 가운데 구간마다 하나와 까닭을 고른다. 없는 방법, 늦는 방법, 숫자가 든 까닭은 코드가 버린다. 출발지 이름, 역과 노선 이름, 좌표는 보내지 않는다. 모델이 답하지 못하면 코드가 시간과 비용(1인 1분을 150원)으로 고른다.
- `write_itinerary`: 추천 이유만 작성한다. 표는 항상 코드가 만들고, 일정에 없는 ID의 이유는 버린다.

### 4.5 결정론적 처리
- 하루에 가는 곳은 여유롭게 2곳, 보통 3곳, 알차게 4곳까지다.
- 코드가 순서까지 짤 때 군집 수는 여행 일수, 군집 안 순서는 최근접 이웃.
- 식당은 앞 장소에서 식당을 거쳐 다음 장소까지 걸리는 시간이 가장 짧은 곳을 고른다. LLM이 추천한 식당은 10분까지 더 돌아가도 고른다. 끼니가 모자라면 쓰지 않은 식당을 다른 날에 넣어 다시 짠다.
- 재계획 때 결과가 달라지도록 `validate`가 위반 원인 장소를 `excluded_ids`에 추가한다. 예산 초과면 비싼 항목부터 하나씩 빼고 다시 계산하며, 끼니나 숙박이 줄어드는 교체는 하지 않는다.
- 일정을 고칠 때는 날마다 가는 곳과 순서를 고정해 두고, 바꿀 자리마다 가능한 안을 모두 짜 본다. 위반이 적고, 빠지는 곳이 적고, 원하는 것을 덜 잃는 안을 먼저 고른다. "더 싸게"와 "덜 이동하게"는 한 번에 두 곳까지만 바꾸며, 이동 1분을 500원으로 쳐서 싸지만 너무 먼 곳과 가깝지만 비싼 곳을 피한다. 예산을 줄이면 새 예산에 가장 가까운 안을 고른다.
- 도로 거리와 시간은 FOSSGIS의 OSRM 서버에서 받는다(`roads.py`, 무료, 키 없음, 1초에 1번 이하). 시내는 자가용 5분 + 도로 시간, 도로 1km당 130원, 대중교통 10분 + 도로 1km당 2.2분, 1인 1,500원이다. 멀리서 오갈 때는 자가용 20분 + 도로 시간, 1km당 200원, 대중교통 60분 + 1km당 0.46분, 1인 1km당 130원으로 어림한다. 교통 체증과 배차 시간은 넣지 않는다. 첫날은 출발지에서 첫 장소로 바로 간다.
- 서버가 답하지 않으면 거리는 좌표로 계산한다 (1km 이하 도보, 그 밖에는 대중교통 1인 1,500원, 자가용은 5분 + 1km당 2.2분과 차 한 대에 1km당 180원). 차는 5명에 한 대로 센다. 주차비는 넣지 않는다.
- 이때 출발지에서 여행지까지는 20km 이하면 위와 같고, 더 멀면 편도 60분 + 1km당 0.6분, 1인 1km당 170원(대중교통), 편도 20분 + 1km당 1분, 한 대 1km당 260원(자가용)으로 어림한다. 실제 기차·버스·항공 시간표와 요금이 아니다. 오가는 동안 지나가는 끼니는 검사하지 않고, 당일 여행에서 현지에 2시간이 남지 않으면 실패로 안내한다. 가상 도시(가온시)는 계산하지 않는다.

- 교통편 비교(`transit.py`): 지하철은 역까지 직선 1.2km 안일 때만 견주고, 걷기 1km 15분, 기다림 5분, 갈아타기 5분, 역마다 1분에 거리만큼의 시간을 더한다. 수도권은 10km를 넘으면 5km마다 100원, 부산은 10km를 넘으면 200원을 더한다. 택시는 지역 기본요금에 1.6km부터 131m마다 100원(서울 기준), 부르고 타는 5분, 4명에 한 대, 다른 지역까지 가면 20%를 더한다. 버스 시간은 시간표에 넣은 어림값이다. 교통 체증, 심야 할증, 환승 할인은 넣지 않는다.

## 5. 파일 구조
```
src/travel_harness/  graph.py, nodes.py, tools.py(store, moves, wishes, research, timetable, checks, quality를 모은 이름표), polish.py(아쉬운 점 고치기), names.py(이름 확인), options.py(실패 때 대안), edit.py(일정 고치기), planner.py(플래너에게 줄 자료와 답 정리), bench.py(벤치마크), public_api.py(공공 API), open_data.py(공공 파일), webpage.py(웹페이지 읽기), roads.py(도로 길찾기), place_info.py(장소 정보와 시간표 사진), transit.py(지하철·버스·택시 비교), state.py, schemas.py, config.py, cli.py,
                     agents/(영역별 조사·추천 지시: restaurants, attractions, hotels, activities, must_visit, common. 플래너: planner. 교통: transit),
                     trace.py(LLM·도구 기록), spec.py(화면용 그래프 설명), web.py, page.html, workflow.html
data/                places.csv, hotels.csv, hours.json, user_preferences.json, open/(착한가격업소, 호텔 등급, 지하철역, 지역 요금), researched/(공공 API와 홈페이지에서 찾은 결과. places/는 장소 정보)
tests/               test_tools.py, test_graph.py, test_cli.py, test_public_api.py, test_wishes.py, test_edit.py, test_web.py 등, fakes.py
```

## 6. 평가 시나리오
| 시나리오 | 기대 결과 |
|---|---|
| 정상 1박 2일, 20만원 | 일정 생성, 위반 0건 |
| 당일 여행 | hotels 에이전트를 실행하지 않음 |
| 예산 누락 | 질문 후 재개하여 일정 생성 |
| 방문일이 휴관일 | 대체 장소로 재계획 |
| 부산에서 출발하는 이천 1박 2일 | 첫날 도착 뒤에 시작하고, 마지막 날 종료 시각 안에 돌아온다. 비용에 왕복 교통비가 들어간다 |
| 달성 불가능한 예산 | 재계획 2회 후 infeasible |
| 첫날 점심을 온천 안에서 먹겠다고 함 | 온천에 식사가 포함되고, 그날 식당은 저녁 한 곳 |
| 음식을 맡김 | 소개와 메뉴, 동선에 맞춰 고른다 (평점은 웹 검색을 켰을 때만 쓴다) |
| LLM이 없는 ID 반환 | 해당 ID 제거 |
| 완성된 일정에서 "둘째 날을 느긋하게" | 그날만 한 곳 줄고, 승인 전에는 일정이 그대로 |
| 바꿀 수 없는 요청 | 까닭을 알리고 일정이 그대로 |

### 벤치마크
`python -m travel_harness.bench`가 정해 둔 사용자 6명과 실제 모델로 대화해 일정을 만들고 `docs/benchmark.md`에 결과를 쓴다. 같은 조건과 같은 후보로 코드만 짠 일정을 함께 만들어 플래너가 나은지 견준다. 채점은 그래프의 검사(`validate_plan`)와 따로 짠 코드가 한다.

| 지표 | 배점 | 재는 법 |
|---|---|---|
| 제약을 모두 지킴 | 40 | 시간, 겹침, 끼니, 숙소, 영업시간, 브레이크타임, 예산 중 하나라도 어기면 0 |
| 바란 것이 들어간 비율 | 35 | 하고 싶은 것, 음식, 숙소, 꼭 갈 곳, 끼니 부탁, 못 먹는 음식, 제때 하는 식사 |
| 원한 속도 | 10 | 하루에 가는 곳 수가 속도에 맞는 날의 비율 |
| 하루 이동 시간 | 15 | 짧을수록 높고 150분이면 0 |

점수에 넣지 않고 함께 적는 것: 조건을 맞게 읽은 비율, 확인을 받았는지, 걸린 시간, 토큰, 평점.

## 7. 가정
- Python을 쓴다.
- "가온시"는 가상 도시, "이천"은 조사값이고 그 밖의 도시는 실행 중에 조사한다. CSV 컬럼은 HARNESS_ARCHITECTURE.md의 제안을 따른다.
- 4.2는 구조를 보여 주는 골격이다. 실제 코드는 `src/travel_harness/`를 따른다.
