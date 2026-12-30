# 공공 파일 출처

2026-12-30에 공공데이터포털에서 받았다. 착한가격업소와 호텔 등급은 모두 무료이고 이용허락범위 제한이 없다.

| 파일 | 원본 | 쓰는 곳 |
|---|---|---|
| `goodprice.csv` | [행정안전부_착한가격업소 현황](https://www.data.go.kr/data/3045247/fileData.do) (2026-09-30 기준, 분기마다 갱신) | 식당 메뉴와 가격, 가격을 모르는 식당의 어림값 |
| `hotel_ratings.csv` | [문화체육관광부_전국호텔현황](https://www.data.go.kr/data/15118900/fileData.do) (수정일 2026-09-21) | 호텔 성급 |
| `fares.csv` | [행정안전부_지방공공요금 현황](https://www.data.go.kr/data/3045228/fileData.do) (2026-11-30 기준) | 지역별 지하철, 시내버스, 택시 기본요금(어른 카드, 중형) |
| `subway.json` | [국가철도공단_도시광역철도_역사정보](https://www.data.go.kr/data/15013205/standard.do) (2026-06-30, [레일포털](https://data.kric.go.kr/rips/M_01_01/detail.do?id=32)에서 받음) | 가까운 역 찾기와 지하철 길 찾기 |
| `local_codes.csv` | [행정안전부_식품_일반음식점 조회서비스](https://www.data.go.kr/data/15154916/openapi.do)의 응답 (2026-12-30) | 폐업한 식당을 물을 때 필수인 지자체 코드 |

- `goodprice.csv`는 음식 업종(한식, 중식, 일식, 양식, 기타요식업)만 남기고 UTF-8로 바꿨다. 값은 고치지 않았다.
- `hotel_ratings.csv`는 쓰는 열만 남겼다.
- `fares.csv`는 요금 열 셋만 남겼다. 값은 고치지 않았다. 부산 2구간(+200원)과 수도권 거리 추가 요금([서울시](https://news.seoul.go.kr/traffic/archives/32754)), 택시 거리 요금([서울시](https://news.seoul.go.kr/traffic/archives/1659))은 `transit.py`에 적었다.
- `subway.json`은 노선 이름을 흔히 쓰는 이름으로 바꾸고(경부선·경인선·경원선·장항선 → 1호선 등) 역 1,089개를 이웃한 역끼리 이었다. 원본에는 역의 순서가 없어 가까운 역끼리 잇고, 틀린 곳(순환선, 갈래, 경의중앙선 용산~회기)은 손으로 고쳤다. GTX-A와 자기부상철도는 없다.
- 착한가격업소는 가격이 싼 곳을 지정한 자료다. 그 지역의 보통 가격보다 낮다.
