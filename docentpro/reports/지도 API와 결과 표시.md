# 지도 API와 결과 표시 (2026-12-28 조사)

## DocentPro가 쓰는 것
| 항목 | 확인된 내용 | 근거 |
|---|---|---|
| 지도 | Google Maps Platform과 Mapbox를 모두 적어 둠. 어느 화면에 무엇을 쓰는지는 공개되지 않음 | [개인정보처리방침](https://docentpro.com/privacy) |
| 장소 데이터 | 사진 주소에 Google Place ID(`ChIJ…`)가 있음 → Google Places를 쓰는 것으로 추정 | [공개 투어 페이지](https://docentpro.com/docent-groups/new-york-city-a-full-day-of-iconic-landmarks-1_Mzc) |
| 길찾기 | 앱 안에서 안내하지 않고 Google 지도·카카오맵으로 넘김 | [App Store 개발자 답변](https://apps.apple.com/us/app/docentpro/id6474295519) |

docentpro.com은 브라우저에서 접속이 막혀 실제 네트워크 요청은 보지 못했다. 위 내용은 공개 문서와 페이지 소스에서 나온 것이다.

### 결과의 모양
- **데이터(공개 투어 페이지의 JSON):** 투어(이름, 도시, `distance`, `durationMin`, `bounds`, `overviewPath` 경로선) → 장소(위도, 경도, 사진과 저작권) → 언어별 해설(제목, 본문, 음성 주소, 길이)
- **화면([LangChain 글의 일정 화면](https://www.langchain.com/blog/customers-docentpro)):** 위는 지도, 아래는 시트. 번호 핀을 도로가 아닌 직선으로 잇고, 선택한 날만 진한 초록, 나머지는 회색. 날짜 칩, 번호 목록(사진, 이름, 종류)

## 우리가 고를 수 있는 지도 API
| API | 요청 | 돌아오는 값 | 무료 범위와 요금 |
|---|---|---|---|
| OpenFreeMap + MapLibre (시안에 사용) | 스타일 주소 하나 | 지도 배경 | 키·횟수 제한 없음, 상업 이용 가능, 출처 표시 필수, 가동 보장 없음 |
| Kakao 지도 Web SDK | JavaScript 키 | 지도 배경 | 하루 300,000건, 초과 0.1원/건 |
| Kakao 장소 검색 | `GET dapi.kakao.com/v2/local/search/keyword.json` | `place_name, x, y, phone, road_address_name, place_url` (문서에 사진·평점·영업시간 없음) | 하루 100,000건, 초과 2원/건 |
| Kakao 모빌리티 길찾기 | `GET apis-navi.kakaomobility.com/v1/directions` | `routes[].summary.distance/duration`, `sections[].roads[].vertexes`(도로 모양) | 하루 10,000건, 초과 8원/건. 경유지 최대 5곳 |
| Google 지도 | JavaScript 키 | 지도 배경 | 월 10,000건, 초과 1,000건당 $7 |
| Google Places 검색 | `POST places.googleapis.com/v1/places:searchText` + `X-Goog-FieldMask` | `displayName, location, photos, rating, regularOpeningHours` | 평점·영업시간 포함 시 월 1,000건, 초과 1,000건당 $35 |
| Google Routes | `POST routes.googleapis.com/directions/v2:computeRoutes` | `distanceMeters, duration, polyline.encodedPolyline` | 월 10,000건(Essentials), 초과 1,000건당 $5 |
| Mapbox GL JS / Directions | 토큰 / `GET api.mapbox.com/directions/v5/{profile}/{coords}` | 지도 / `routes[].geometry, legs` | 월 50,000회 / 100,000건 |

- 카카오 무료 쿼터는 2026-07-21 이후 활성화한 앱의 경우 개발자 계정의 첫 앱에만 준다.
- Google Places 내용(사진, 평점)은 다른 회사 지도 위에 함께 쓸 수 없다([서비스 약관](https://cloud.google.com/maps-platform/terms/maps-service-terms) 15.2절). 사진을 넣으려면 지도도 Google로 써야 한다.
- 확인하지 못한 것: 한국에서 Google Routes의 자동차·도보 지원 여부, 네이버 지도 요금.

출처: [OpenFreeMap](https://openfreemap.org/), [카카오 쿼터](https://developers.kakao.com/docs/ko/getting-started/quota), [카카오 공지](https://devtalk.kakao.com/t/api-notice-on-new-kakao-map-api-features-and-free-quota-policy/150222), [카카오 로컬](https://developers.kakao.com/docs/ko/local/dev-guide), [카카오모빌리티 문서](https://developers.kakaomobility.com/guide/navi-api/directions.html)와 [요금](https://developers.kakaomobility.com/price/), [Google 요금](https://developers.google.com/maps/billing-and-pricing/pricing), [Places](https://developers.google.com/maps/documentation/places/web-service/text-search), [Routes](https://developers.google.com/maps/documentation/routes/compute_route_directions), [Mapbox 요금](https://www.mapbox.com/pricing)
