# DocentPro, 오디오 가이드에서 여행 컨시어지로

DocentPro는 2026년 12월 현재 **SNS 게시물을 저장하면 장소가 지도에 모이고, 채팅으로 일정을 짜서, 숙소까지 예약하는 무료 모바일 앱**이며 처음의 오디오 가이드는 보조 기능이 됐다 ([Google Play](https://play.google.com/store/apps/details?id=com.docentpro.mobile&hl=en_US), [Mobile app 페이지](https://docentpro.com/mobile-app)). 핵심 동작은 "저장 → 계획 → 예약"이고, 채팅이 일정을 바꿀 때는 카드를 제시해 사용자의 승인을 받는다 ([Google Play](https://play.google.com/store/apps/details?id=com.docentpro.mobile&hl=en_US)). 공개된 기술 자료는 **2025년 4월 LangChain 사례 글** 하나를 찾았고, LangGraph 위의 4개 도메인 에이전트와 코드 기반 검증, 오디오 가이드 map-reduce를 설명한다 ([LangChain](https://www.langchain.com/blog/customers-docentpro)). 그 글은 지금의 컨시어지 기능보다 앞서 나왔으며, 현재 내부 구조·API·LLM 모델은 공개 자료에서 확인하지 못했다. 구축 쪽에서 급한 것은 OpenAI 종료 일정이다. **TTS 모델은 2027-01-06, `gpt-4o`·`gpt-4.1` 계열 주요 채팅 모델은 2027-01-14에 종료**된다 ([OpenAI deprecations](https://developers.openai.com/api/docs/deprecations)). Google Places·Routes 데이터는 **Google이 아닌 지도에 함께 쓸 수 없다** ([서비스 약관](https://cloud.google.com/maps-platform/terms/maps-service-terms)).

## 읽는 법: 세 가지 표시

| 표시 | 뜻 |
|---|---|
| **[확인]** | 공개 자료에 적혀 있거나 공개 스크린샷·영상에서 본 것. 앱을 설치해 시험하지는 않았으므로 회사 설명은 "회사 주장"이다 |
| **[추론]** | 증거에서 끌어낸 해석. DocentPro가 밝힌 적 없다 |
| **[제안]** | 우리 하네스를 위한 설계안. **DocentPro의 내부 구조가 아니다** |
| **[미확인]** | 찾거나 보지 못한 것 |

조사는 공개 페이지만 사용했다. DocentPro API를 호출하거나 계정을 만들지 않았다.

## 저장, 계획, 예약으로 이어지는 사용자 여정

**[확인]** 저장 단계는 Instagram·TikTok·YouTube·Facebook 게시물, Google Maps 목록과 장소 링크, 웹페이지, 스크린샷·사진, 붙여넣은 텍스트를 받는다. 캡션, 화면 속 글자, 위치 태그, 영상 음성을 읽어 보통 몇 분 안에 장소를 뽑는다 ([Share to Save](https://docentpro.com/spotfetch)). 축제·전시 같은 이벤트는 따로 세어 Event 탭에 날짜와 함께 보여 준다 ([회사 블로그](https://docentpro.com/blog/best-apps-to-turn-travel-videos-into-a-trip-plan)).

```text
[A. 저장]                                                         표시
게시물 보기 → 공유 버튼 → DocentPro 선택                          [확인]
  (스크린샷·텍스트는 앱 안에서 추가)                              [확인]
→ 컬렉션 선택/생성 → 백그라운드 분석("analyzing…")                [확인]
→ "found N places!" → 지도 핀 + 목록                              [확인]
→ 틀린 장소는 수정·삭제                                           [확인]
   내부: 수집 → OCR/음성 인식 → LLM 추출 → 지도 DB 대조           [추론]

[B. 계획]
채팅에 목적지·기간·동행 입력, 컬렉션 연결                         [확인]
→ 저장한 장소를 먼저 쓰고 부족하면 검색해 일별 초안 카드          [확인]
→ 승인 ── 예 → 일정 반영(일행 전체에 보임)                        [확인]
        └ 아니오 → 바꿀 점을 말함 → 새 카드                       [확인]
→ 수동 편집("edit trip"), 다른 날로 이동은 별도 화면              [확인: 사용자 후기]

[C. 예약]
숙소 없는 밤 표시 → 자연어로 숙소 검색 → 앱 안 결제 → 일정에 추가 [확인]
투어·티켓 → Viator 사이트에서 완료 / eSIM 구매·충전               [확인]

[D. 여행 중]
주변 질문(메시지에 위치 첨부 가능) / Tour Mode 알림               [확인]
걸으며 장소 이야기 재생                                           [확인]
컨시어지 경고: 휴무일, 비, 숙소 없는 밤, 항공편 변경              [확인]
```

출처는 [Google Play](https://play.google.com/store/apps/details?id=com.docentpro.mobile&hl=en_US), [회사 비교 글](https://docentpro.com/blog/best-ai-trip-planner-apps), [회사 블로그](https://docentpro.com/blog/best-apps-to-turn-travel-videos-into-a-trip-plan), [개인정보처리방침](https://docentpro.com/privacy), [App Store 후기](https://apps.apple.com/us/app/id6474295519?see-all=reviews&platform=iphone)다.

협업 방식은 **여행자마다 개인 채팅이 있고 그 결과는 모두의 일정에 반영되며, 그룹 채팅에서는 `@DocentPro`로 시작하는 메시지에만 AI가 답하는** 구조다 ([Google Play](https://play.google.com/store/apps/details?id=com.docentpro.mobile&hl=en_US), [회사 블로그](https://docentpro.com/blog/best-apps-to-turn-travel-videos-into-a-trip-plan)). 링크·이메일·QR로 초대하고, 앱이 없는 친구는 웹에서 먼저 여행을 본다 ([App Store](https://apps.apple.com/us/app/docentpro-ai-trip-planner/id6474295519), [회사 블로그](https://docentpro.com/blog/best-apps-to-turn-travel-videos-into-a-trip-plan)).

약점도 분명하다. 2026년 Play 후기에는 **영상 하나에서 뽑은 7곳이 모두 틀렸다**는 사례, 같은 장소의 중복 저장, 느림과 멈춤, 여행 공유 실패가 올라와 있다 ([Google Play](https://play.google.com/store/apps/details?id=com.docentpro.mobile&hl=en_US)). 게시물은 한 번에 하나씩 공유해야 하고 ([회사 블로그](https://docentpro.com/blog/best-apps-to-turn-travel-videos-into-a-trip-plan)), 장소 이름이 없는 몽타주 영상에서는 아무것도 뽑지 못하며, 하루 분석 횟수에 제한이 있다(수치 비공개) ([회사 비교 글](https://docentpro.com/blog/best-ai-trip-planner-apps)). 평점은 US App Store **4.69(86건)**, Google Play **4.6(110건), 10K+ 다운로드**다 ([lookup](https://itunes.apple.com/lookup?id=6474295519&country=us), [Google Play](https://play.google.com/store/apps/details?id=com.docentpro.mobile&hl=en_US)).

## 기능 목록: 컨시어지가 중심, 오디오는 보조

| # | 기능 | 내용 | 표시 | 출처 |
|---|---|---|---|---|
| 1 | SNS·링크·이미지·텍스트 저장 | 장소와 이벤트 추출, 수정·삭제 | [확인] | [Share to Save](https://docentpro.com/spotfetch) |
| 2 | 컬렉션 | 지도+목록, 비공개/링크/공개, 친구 초대 | [확인] | [Google Play](https://play.google.com/store/apps/details?id=com.docentpro.mobile&hl=en_US) |
| 3 | 채팅 일정 생성·수정 | 다도시 일별 일정, 승인 카드 | [확인] | [Google Play](https://play.google.com/store/apps/details?id=com.docentpro.mobile&hl=en_US) |
| 4 | 선호 기억 | 식단, 예산, 여행 스타일 | [확인] | [Google Play](https://play.google.com/store/apps/details?id=com.docentpro.mobile&hl=en_US) |
| 5 | 컨시어지 경고 | 휴무, 비, 숙소 공백, 항공편 | [확인] | [Google Play](https://play.google.com/store/apps/details?id=com.docentpro.mobile&hl=en_US) |
| 6 | 지도·길찾기 | 일자별 동선, Google Maps 기본·KakaoMap 선택 | [확인] | [App Store 후기](https://apps.apple.com/us/app/id6474295519?see-all=reviews&platform=iphone) |
| 7 | 협업 | 개인·그룹 채팅, 초대, 노트·사진·항공·기차·체크리스트 | [확인] | [App Store](https://apps.apple.com/us/app/docentpro-ai-trip-planner/id6474295519) |
| 8 | 숙소 예약 | 자연어 검색, 앱 안 결제(Stripe) | [확인] | [App Store](https://apps.apple.com/us/app/docentpro-ai-trip-planner/id6474295519), [방침](https://docentpro.com/privacy) |
| 9 | 투어·eSIM | Viator 연결, eSIM 구매·충전 | [확인] | [Google Play](https://play.google.com/store/apps/details?id=com.docentpro.mobile&hl=en_US) |
| 10 | 오디오 가이드 / Tour Mode | 도보 중 주변 이야기, 알림 | [확인] | [Mobile app](https://docentpro.com/mobile-app), [방침](https://docentpro.com/privacy) |
| 11 | 비회원 사용 | 1.6.3부터 가입 없이 시작 | [확인: 자료 상충] | [App Store](https://apps.apple.com/us/app/docentpro-ai-trip-planner/id6474295519), [Share to Save](https://docentpro.com/spotfetch) |
| 12 | 요금 | 다운로드 무료, 구독은 찾지 못함 | [확인] | [Google Play](https://play.google.com/store/apps/details?id=com.docentpro.mobile&hl=en_US) |
| 13 | 수익원은 예약·제휴 | 앱이 무료라서 | [추론] | |
| 14 | 없는 기능 | 항공권 예약, 투표, 비용 분할 | [확인: 회사 주장] | [비교 글](https://docentpro.com/blog/best-ai-trip-planner-apps), [블로그](https://docentpro.com/blog/best-apps-to-turn-travel-videos-into-a-trip-plan) |

앱 표시 언어는 영어만 적혀 있다 ([App Store](https://apps.apple.com/us/app/docentpro-ai-trip-planner/id6474295519)). 오디오의 "12개 언어"는 2025년 설명이고 ([LangChain](https://www.langchain.com/blog/customers-docentpro)) 지금 제공 언어는 **[미확인]**이다. 11번은 Share to Save FAQ가 여전히 무료 계정을 요구한다고 적어 서로 어긋난다. 오프라인은 투어 웹페이지의 "offline maps" 문구만 확인했다 ([투어 예시](https://docentpro.com/docent-groups/barcelonas-architectural-marvels-a-visual-symphony-of-gaudis_Ng)).

## 2025년에 공개한 구조와 2026년 12월 제품은 따로 봐야 한다

### 2025-04-29 공개 구조

**[확인]** DocentPro는 LangGraph로 관광지·식당·숙소·액티비티 에이전트를 나누고 플래너와 채팅에서 재사용했다. LLM 출력에 **K-Means 지리 군집화, 경로 재정렬, 환각·폐업 장소 필터링**을 더하고, LLM은 추천 이유를 설명하며, LangSmith로 모든 실행을 추적했다. 오디오 가이드는 장소를 역사·건축·재미있는 사실 같은 주제로 나눠 조사 → 대본(RAG) → 번역 → TTS를 거쳐 언어별 재생목록으로 합쳤고, 자체 파이프라인을 LangGraph로 옮기는 데 이틀이 걸렸다 ([LangChain](https://www.langchain.com/blog/customers-docentpro)).

```text
(상자 안의 요소는 [확인], 화살표의 순서·연결은 [추론]. 글은 그래프 구조를 공개하지 않았다)

여행 요청 ─┬─ 관광지 에이전트 ─┐
           ├─ 식당 에이전트 ───┤→ 폐업·환각 필터 → K-Means → 경로 재정렬 → 추천 이유
           ├─ 숙소 에이전트 ───┤
           └─ 액티비티 에이전트┘
채팅 ───────→ 같은 에이전트 재사용

장소 → 주제별 분기 → 조사 → 대본(RAG) → 번역 → TTS → 언어별 재생목록
```

LLM 모델, 벡터 저장소, 상태 스키마, supervisor 사용 여부, 폐업 판별 방법은 **[미확인]**이다. 저장소의 `CLAUDE.md`가 적은 대로, 참고 PDF 10–11쪽의 아키텍처는 PDF 작성자의 학습용 재설계안이며 DocentPro 구조가 아니다.

### 2026년 12월 제품에서 보이는 것

제품은 2024년 "AI 오디오 투어 가이드"로 출시됐고, SNS 저장 기능(SpotFetch)은 2026-05-15에 출시됐다 ([Product Hunt](https://www.producthunt.com/products/docentpro)). 그룹 채팅·이벤트는 1.6.5(12월 13일), 최신 버전은 1.6.8(12월 24일)이다 ([App Store](https://apps.apple.com/us/app/docentpro-ai-trip-planner/id6474295519)). **[추론]** 2025년 구조가 지금도 그대로 돈다고 가정하면 안 된다.

| 영역 | 현재 보이는 서비스 | 표시 | 출처 |
|---|---|---|---|
| 지도 | Google Maps Platform, Mapbox | [확인] | [방침](https://docentpro.com/privacy) |
| 인증·푸시·분석 | Firebase, Google 로그인, Mixpanel, Sentry, Branch, Meta | [확인] | [방침](https://docentpro.com/privacy) |
| 결제·투어 | Stripe, Viator | [확인] | [방침](https://docentpro.com/privacy), [Google Play](https://play.google.com/store/apps/details?id=com.docentpro.mobile&hl=en_US) |
| 저장소·웹 | AWS S3, CloudFront, Next.js | [확인] | [투어 페이지](https://docentpro.com/docent-groups/new-york-city-a-full-day-of-iconic-landmarks-1_Mzc), [llms.txt](https://docentpro.com/llms.txt) |
| 샘플 오디오 | 주제별 MP3 사전 저장, 음성명 `en-US-Studio-Q` | [확인] | [투어 페이지](https://docentpro.com/docent-groups/new-york-city-a-full-day-of-iconic-landmarks-1_Mzc) |
| TTS 엔진 | 샘플은 Google Cloud TTS | [추론: 음성명] | [Google 음성 목록](https://docs.cloud.google.com/text-to-speech/docs/list-voices-and-types) |
| LLM·번역·OCR·STT·숙소 공급사·날씨·항공 | 이름을 찾지 못함 | [미확인] | |

공개 투어 페이지의 데이터는 **투어 그룹(거리, 시간, 경로선) → 장소(좌표, 사진) → 언어별 목록 → 이야기(제목, 본문, 음성 URL, 길이, 순서)** 계층이다 ([투어 페이지](https://docentpro.com/docent-groups/new-york-city-a-full-day-of-iconic-landmarks-1_Mzc)) **[확인]**. 오디오 기능을 만든다면 참고할 만한 가장 구체적인 데이터 모델이다. 개인정보처리방침은 위치를 주변 장소와 Tour Mode에 쓰고, **Tour Mode 밖에서는 백그라운드 수집을 하지 않는다**고 밝힌다 ([방침](https://docentpro.com/privacy)).

## 도구와 요청: 실제 API는 비공개이므로 아래는 설계안이다

DocentPro의 엔드포인트와 payload는 공개 자료에서 찾지 못했다. **아래 두 표는 전부 [제안]**이며, "근거 기능" 열은 그 도구가 필요해지는 확인된 사용자 기능을 가리킨다.

### 기능별 도구

| 근거 기능 | 도구·외부 API | 저장 데이터 | 표시 |
|---|---|---|---|
| 로그인·선호 | Firebase Auth 등 | user, preferences | [제안] |
| 저장 | 공유 확장, `fetch_post`(허용된 공식 API만), `ocr_image`, `transcribe_audio`, `extract_places`, `resolve_place` | source, job, place_id, collection_item(중복 제거) | [제안] |
| 일정 생성 | `search_places`, `place_status`, `cluster_by_day`, `order_stops`, `explain_stop` | trip, day, stop, leg | [제안] |
| 채팅 수정 | 도메인 에이전트, `propose_change` → `interrupt` → 승인 시 적용 | thread, checkpoint, change_card | [제안] |
| 경고 | 예약 작업, 영업시간·날씨·항공 API, 숙소 공백 규칙 | alert, push token | [제안] |
| 숙소 | 제휴 예약 API(미정), Stripe | stay_offer, booking | [제안] |
| 투어·eSIM | Viator Partner API, eSIM 재판매 API | product ref, order | [제안] |
| 오디오 가이드 | `research_poi`, RAG, `translate`, `tts`, 객체 저장소+CDN | tour, poi, narrative | [제안] |
| Tour Mode | 백그라운드 위치, 지오펜스, 로컬 알림 | 방문 기록(기기) | [제안] |
| 운영 | LangSmith, Sentry | trace, event | [제안] |

도구 설계에 영향을 주는 외부 제약은 확인돼 있다. Google Routes의 경유지 최적화는 교통 최적 모드(`TRAFFIC_AWARE_OPTIMAL`)나 via 지점과 함께 쓸 수 없고 상위 요금(Pro SKU)이 붙는다 ([문서](https://developers.google.com/maps/documentation/routes/opt-way)). Places의 `businessStatus`로 임시·영구 폐업을 구분할 수 있다 ([문서](https://developers.google.com/maps/documentation/places/web-service/reference/rest/v1/places)). 지오펜스는 **iOS 20개, Android 100개**까지라 가까운 지점만 교체해 등록해야 한다 ([Expo](https://docs.expo.dev/versions/latest/sdk/location/)). Viator의 실시간 재고 조회는 기본보다 높은 접근 등급이 필요하다 ([Viator 문서](https://docs.viator.com/partner-api/technical/)).

### 클라이언트–서버 요청

| 요청 | 입력 | 응답 | 표시 |
|---|---|---|---|
| `POST /captures` | url \| image_id \| text, collection_id | 202 {job_id} | [제안] |
| `GET /captures/{job_id}` | job_id | status, places[{place_id, confidence, source}], events[] | [제안] |
| `GET/POST/PATCH /collections` | 이름, 공개 범위, 멤버, 장소 | collection | [제안] |
| `POST /trips` | 목적지, 날짜, 인원, 선호, collection_ids | trip_id, run_id | [제안] |
| `GET /trips/{id}/runs/{run_id}/events` (SSE) | run_id | 진행 상태, 부분 일정, 완성본 | [제안] |
| `GET /trips/{id}` | id | days[{stops[{place_id, order, time, explanation}]}] | [제안] |
| `POST /trips/{id}/chat` (SSE) | message, location(선택) | 텍스트, change_cards[{card_id, diff, reason}] | [제안] |
| `POST /change-cards/{id}/decision` | approve \| reject | 새 일정 버전 | [제안] |
| `POST /trips/{id}/members` | email 또는 링크 권한 | invite | [제안] |
| `GET /trips/{id}/alerts` | id | [{type, stop_ref, card_id}] | [제안] |
| `POST /stays/search` | trip_id, 날짜, 질의, 인원 | offers[{price, currency, cancel_policy}] | [제안] |
| `POST /stays/book` | offer_id, 투숙객, idempotency_key | booking_id, status | [제안] |
| `GET /activities` | trip_id, 날짜 | 상품과 예약 링크 | [제안] |
| `GET /tours/{id}?lang=` | id, 언어 | 장소, 이야기, 음성 URL, 길이 | [제안] |
| `POST /tours/generate` | poi_ids, languages, topics | job_id | [제안] |
| `POST /devices` | push token, locale | ok | [제안] |

**[제안]** 그래프는 두 개면 시작할 수 있다. 계획 그래프는 조건 파싱 → 도메인 에이전트 fan-out → 장소 대조·폐업 제거 → 일자별 군집 → 순서 정렬 → 설명 → 승인이고, 오디오 그래프는 LangGraph의 `Send`로 주제와 언어를 병렬 처리한다 ([LangGraph 문서](https://docs.langchain.com/oss/python/langgraph/workflows-agents)). 단순 K-Means는 하루 방문 수를 균등하게 맞추거나 영업시간을 지키지 않으므로 용량·시간 제약 단계를 덧붙여야 한다 **[추론]**.

## UI/GUI: 지도 위 바텀 시트와 AI 버튼

화면 근거는 App Store 스크린샷 7장, 2025년 LangChain 글의 앱 화면 2장, 공식 YouTube Short 1편이다. 홍보용 합성 이미지가 섞여 있고 눌러 보지는 못했다. 웹사이트의 레이아웃·색상과 Google Play 스크린샷은 보지 못해 **[미확인]**이다.

### 화면 목록

| # | 화면 | 주요 구성과 이동 | 표시 | 출처 |
|---|---|---|---|---|
| 1 | 공유 진입·분석 | 게시물 공유 → 분석 오버레이 → 초록 완료 화면 → 컬렉션 | [확인: 화면] | [Short](https://www.youtube.com/shorts/wdAbSkL5yBk) |
| 2 | 컬렉션 지도 | 카테고리 핀, 공개 범위·개수, 평점, 출처 계정, 북마크, + | [확인: 화면] | [App Store](https://apps.apple.com/us/app/docentpro-ai-trip-planner/id6474295519) |
| 3 | 컬렉션 선택 시트 | 저장 대상 선택 | [확인: 문서] | [Share to Save](https://docentpro.com/spotfetch) |
| 4 | 여행 일정 | 번호 핀 지도, 날짜 칩, "Ask AI", 정류지 목록, 헤드폰 배지 | [확인: 화면] | [App Store](https://apps.apple.com/us/app/docentpro-ai-trip-planner/id6474295519) |
| 5 | 다도시 일정 | 도시 핀 A–F, Routes 바, 일자 카드, 숙소 행, 거리 | [확인: 화면] | [App Store](https://apps.apple.com/us/app/docentpro-ai-trip-planner/id6474295519) |
| 6 | 탐색·투어 지도 | 도보 경로, Destinations 카드, 헤드폰 버튼 | [확인: 화면] | [App Store](https://apps.apple.com/us/app/docentpro-ai-trip-planner/id6474295519) |
| 7 | 오디오 플레이어 | 속도, 탐색 바, ±5초, Stories 목록 | [확인: 화면, 2025] | [LangChain](https://www.langchain.com/blog/customers-docentpro) |
| 8 | 숙소 검색 | Discover/Stays/Activities, 자연어 입력, 필터 칩, Map 버튼 | [확인: 화면] | [App Store](https://apps.apple.com/us/app/docentpro-ai-trip-planner/id6474295519) |
| 9 | 여행 채팅 | 빈 상태의 추천 칩, 대화 속 가로 카드 | [확인: 화면] | [App Store](https://apps.apple.com/us/app/docentpro-ai-trip-planner/id6474295519) |
| 10 | 승인 카드 | 모든 변경은 카드 승인 | [확인: 문서, 모양 미확인] | [App Store](https://apps.apple.com/us/app/docentpro-ai-trip-planner/id6474295519) |
| 11 | 장소 상세 | "Open in Google Maps", 지도 앱 선택 | [추론: 후기] | [App Store](https://apps.apple.com/us/app/docentpro-ai-trip-planner/id6474295519) |
| 12 | 홈 피드 "Meet For You" | 1.6.3/1.6.4에서 개편 | [확인: 문서, 화면 미확인] | [App Store](https://apps.apple.com/us/app/docentpro-ai-trip-planner/id6474295519) |
| 13 | 프로필, 로그인, 결제, eSIM, 체크리스트, QR 초대 | 화면을 보지 못함 | [미확인] | |

하단에는 **라벨 없는 아이콘 탭 4개**(지도형, 돋보기, 반짝임, 여행 가방)가 있다 ([App Store](https://apps.apple.com/us/app/docentpro-ai-trip-planner/id6474295519)) **[확인]**. 이 탭이 각각 저장, 탐색, AI 채팅, 내 여행이라는 대응은 **[추론]**이다. 릴리스 노트는 채팅을 가운데 둔 탭 바 개편을 언급하므로 ([App Store](https://apps.apple.com/us/app/docentpro-ai-trip-planner/id6474295519)), 스크린샷의 4탭은 최신 앱과 다를 수 있다 **[추론]**. 별도의 여행 설정 마법사는 보이지 않으며 채팅이 설정 창 역할을 하는 것으로 보인다 **[추론]**.

시각 스타일은 밝은 지도 중심 화면, 흰색 둥근 시트, 알약형 칩, **브랜드 초록 약 #48AF7E**(눈대중)다 ([Short](https://www.youtube.com/shorts/wdAbSkL5yBk), [App Store](https://apps.apple.com/us/app/docentpro-ai-trip-planner/id6474295519)) **[확인: 색값은 추정]**. 글꼴은 Poppins류로 보인다 **[추론]**. 우리 앱은 이 구성을 참고하되 이름·로고·색은 자체로 정하는 것이 좋다 **[제안]**.

### 텍스트 와이어프레임

아래 그림은 공개 화면을 보고 조사자가 다시 그린 것이다. 배치는 **[확인]**, 아이콘의 기능 해석은 **[추론]**이다.

**W1. 여행 일정** ([App Store](https://apps.apple.com/us/app/docentpro-ai-trip-planner/id6474295519), "All Days"는 [2025 화면](https://www.langchain.com/blog/customers-docentpro))
```text
┌──────────────────────────────┐
│ [≡]              [↻][↗][Edit]│
│        ②──③                  │
│   ①───╱    ④     지도        │
│                  [All Days]* │
├────────────▁▁▁▁──────────────┤
│ San Francisco   Detail view○ │
│ [Sep20][Sep21][Sep22] [✦Ask AI]
│ September 20 · Saturday      │
│ ① [img🎧] Golden Gate Bridge │
│ ② [img🎧] Dolores Park       │
│ ③ [img ]  Restaurant         │
├──────────────────────────────┤
│  [▣]    [🔍]    [✦]    [🧳]  │
└──────────────────────────────┘
```

**W2. 다도시 일정** ([App Store](https://apps.apple.com/us/app/docentpro-ai-trip-planner/id6474295519))
```text
┌──────────────────────────────┐
│ [≡]               [↗][◎][⋯] │
│  Ⓐ──Ⓑ──Ⓒ──Ⓓ──Ⓔ──Ⓕ   지도  │
│ Routes|ⒶLondon Mar21-22|Ⓑ…  │
├────────────▁▁▁▁──────────────┤
│ Ⓐ London · Mar 21–22       ⋮ │
│ Day 1 · Mar 21          ⋯  ^ │
│ 🛏 Stay at <hotel>           │
│ ① [img🎧] Tower of London    │
│    ⇅ 1.9 mi            (✦)   │
│ ② [img ]  London Eye   (+)   │
└──────────────────────────────┘
```

**W3. 저장 흐름과 컬렉션** ([Short](https://www.youtube.com/shorts/wdAbSkL5yBk))
```text
[게시물 ➤공유] → [로고 · 📍장소명… · "analyzing…"] → ["found 44 places!"] → 아래 화면
┌──────────────────────────────┐
│ [<]               [↗][◎][⋯] │
│   ☕ ☕ (선택 핀=주황)  지도  │
├────────────▁▁▁▁──────────────┤
│ Tokyo cafes                  │
│ 🔒 Private · 10 items        │
│ [img] 이름              🔖   │
│       ★4.4 (355) · Cafe  +   │
│       ◉ source_handle        │
│                        (+)   │
└──────────────────────────────┘
```

**W4. 숙소 검색** ([App Store](https://apps.apple.com/us/app/docentpro-ai-trip-planner/id6474295519))
```text
┌──────────────────────────────┐
│  Find Your Perfect Stays     │
│ Discover  [Stays]  Activities│
│ 📍장소    날짜     👤1       │
│ ✦ "Close to station, walkable"
│ [⇅][⚙] (4,5★ ✕)(Breakfast)   │
│ ┌ 사진           [+][🔖] ┐   │
│ │ 4★ · ✦Walkable          │  │
│ │ 호텔명          $/night │  │
│ └─────────────────────────┘  │
│           (Map)              │
└──────────────────────────────┘
```

**W5. 여행 채팅** ([App Store](https://apps.apple.com/us/app/docentpro-ai-trip-planner/id6474295519))
```text
빈 상태                           대화
┌───────────────────────────┐     ┌───────────────────────────┐
│ [img] Business trip to P… │     │      [파리에서 4시간 동안 │
│          (사진)           │     │       할 것 추천해 줘]    │
│ Adventure awaits—         │     │ [추천 활동 설명]          │
│ ask away!                 │     │ [카드 +🔖][카드 +🔖] →    │
│ [추천 칩][추천 칩] →      │     │                           │
│ [Ask Docent agent any…]   │     │                           │
└───────────────────────────┘     └───────────────────────────┘
```

**W6. 오디오 플레이어** ([LangChain, 2025 화면](https://www.langchain.com/blog/customers-docentpro))
```text
┌──────────────────────────────┐
│ ⓘ   1.0x   🗎             ✕ │
│        [ 장소 사진 ]         │
│ Golden Gate Bridge           │
│ Symbol of San Francisco      │
│ ━●──────────────  00:06/01:11│
│  |◀   (5)   ❚❚   (5)   ▶|    │
│ Stories                      │
│ [img] Introduction       ▷   │
│ [img] Symbol of SF       ❚❚  │
└──────────────────────────────┘
```

## 하네스를 만들 때 바로 걸리는 것

### OpenAI 모델 종료 (2026-12-28에 재확인)

| 대상 | 종료일 | 남은 기간 | 대체 |
|---|---|---|---|
| `tts-1`, `tts-1-hd`, `gpt-4o-mini-tts`(스냅샷 포함) | 2027-01-06 | 9일 | `gpt-realtime-2.1-mini` |
| `gpt-4o`, `gpt-4o-mini`, `gpt-4.1`, `gpt-4.1-mini` | 2027-01-14 | 17일 | `gpt-6-luna` |
| `whisper-1`, `gpt-4o-transcribe`·`gpt-4o-mini-transcribe` 계열 | 2027-02-26 | 60일 | `gpt-transcribe` 또는 `gpt-live-transcribe` |

출처는 [OpenAI deprecations](https://developers.openai.com/api/docs/deprecations)다. TTS 대체 모델은 **`/v1/audio/speech`에서 실행되지 않고 Realtime API를 써야 하며, 음성이 원문과 한 글자씩 일치하지 않을 수 있다**고 OpenAI가 밝힌다. 대본을 그대로 읽어야 하는 오디오 가이드에는 큰 차이이므로 TTS는 인터페이스 뒤에 두는 것이 좋다 **[제안]**. 합성 음성임을 사용자에게 알려야 한다는 조건도 있다 ([TTS 가이드](https://developers.openai.com/api/docs/guides/text-to-speech)). 채팅 모델은 현재 `PRD.md`처럼 `OPENAI_MODEL` 환경 변수로 받되 종료 대상 이름을 값으로 넣지 않아야 한다.

### Google Maps 약관 (2026-12-16 개정본 확인)

| 규칙 | 내용 | 출처 |
|---|---|---|
| 지도 | Places API(§15.2)·Routes API(§20.2)의 Google 콘텐츠를 비 Google 지도와 함께 사용 금지 | [약관](https://cloud.google.com/maps-platform/terms/maps-service-terms) |
| 좌표 캐시 | 위도·경도는 연속 30일까지, 이후 삭제 | [약관 §15.3, §20.3](https://cloud.google.com/maps-platform/terms/maps-service-terms) |
| Place ID | 캐시 제한 예외, 계속 저장 가능 | [정책](https://developers.google.com/maps/documentation/places/web-service/policies) |
| 그 밖의 콘텐츠 | 약관이 명시적으로 허용한 경우에만 저장 | [정책](https://developers.google.com/maps/documentation/places/web-service/policies) |
| 표시 | Google Maps 출처 표시 유지, 사진은 작성자 표시와 사진 이름 캐시 금지 | [정책](https://developers.google.com/maps/documentation/places/web-service/policies), [Place Photos](https://developers.google.com/maps/documentation/places/web-service/place-photos) |

위 약관은 결제 주소가 유럽경제지역(EEA) 밖인 고객에게 적용되며, EEA는 [별도 약관](https://cloud.google.com/terms/maps-platform/eea/maps-service-terms)을 봐야 한다(이번에 읽지 않았다). 설계 결론은 **Google 장소 데이터를 쓰면 지도도 Google로, DB에는 place_id를 남기고 이름·영업시간은 필요할 때 다시 조회**하는 것이다 **[제안]**. DocentPro가 Google Maps와 Mapbox를 어떻게 나눠 쓰는지는 **[미확인]**이므로 따라 하지 않는다.

### 현재 PRD와의 차이

저장소의 `PRD.md`는 로컬 샘플 데이터, CLI, 4개 도메인 에이전트, 코드 검증을 범위로 잡고 있어 위의 지도 약관과 TTS 문제는 지금 당장 걸리지 않는다. 채팅 모델 종료만 M4(LLM 연결)에 바로 영향을 준다.

| DocentPro 기능 | 현재 PRD | 권장 순서 [제안] |
|---|---|---|
| 도메인 에이전트·군집화·경로·폐업 필터 | 포함 | 지금 구현 |
| 채팅 수정 + 승인 카드 | 채팅은 후속 | 다음 단계 1순위. 기존 `interrupt` 구조를 확장 |
| 중복 장소 제거, 추출 신뢰도 표시 | 없음 | 저장 기능을 넣을 때 함께 |
| SNS 저장 | 없음 | 텍스트·스크린샷 입력부터. 플랫폼 약관은 검토하지 않았다 |
| 경고, 실시간 지도 | 실시간 API 제외 | 실데이터 전환 뒤 |
| 예약·결제, TTS·오디오 | 제외 | 유지 |

## Conclusion

DocentPro에서 가져올 가치가 큰 것은 화면 모양보다 **두 가지 통제 장치**다. LLM이 고른 장소를 코드로 다시 거르는 것과, 일정 변경을 사용자가 승인하기 전에는 적용하지 않는 것이다. 후기의 불만이 장소 추출 정확도와 중복에 닿아 있으므로, 저장 기능을 넣는 순간 평가 지표에 **추출 정확률과 중복률**을 추가해야 한다 **[제안]**.

남은 빈칸은 앱을 직접 써야 채워진다. 승인 카드의 모양, 온보딩, 오류·빈 화면, 오프라인 동작, 예약 취소·환불 흐름, 현재 오디오 언어는 공개 자료로 확인하지 못했다. 이 항목들이 설계에 필요하다면 테스트 계정으로 앱을 사용해 보는 것이 다음 조사다.
