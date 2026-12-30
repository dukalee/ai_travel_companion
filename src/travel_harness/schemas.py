"""LLM 구조화 출력. OpenAI strict 스키마에 맞춰 모든 필드를 필수로 둔다."""
from typing import Literal

from pydantic import BaseModel, Field


class SuggestAsk(BaseModel):
    kind: Literal["activities", "attractions", "restaurants", "hotels"] = Field(description="activities: 액티비티, 체험, 레저, 할 거리. attractions: 관광지, 볼거리, 가 볼 만한 곳. restaurants: 식당, 맛집. hotels: 숙소")
    wants: list[str] = Field(description="추천받고 싶은 것의 종류나 특징을 짧은 한국어 낱말로(예: 서핑, 실내, 바다). '액티비티', '추천'처럼 종류 자체는 적지 않는다. 없으면 빈 목록")


class Suggestion(BaseModel):
    id: str = Field(description="places에 있는 id 그대로")
    what: str = Field(description="무엇을 하는 곳인지 40자 안의 한 구절(예: 바다 위를 나는 집라인 체험). name, summary, menu, tags에서 알 수 있는 것만")
    fit: Literal["high", "medium", "low"] = Field(description="taste와 wants에 맞는 정도. 뚜렷이 맞으면 high, 일부만 맞으면 medium, 관련이 적으면 low")
    reason: str = Field(description="왜 이 사람에게 맞는지, 또는 어떤 점이 안 맞을 수 있는지 존댓말 한 문장. 사용자가 말한 취향을 근거로 든다. 시간, 요금, 거리 숫자는 쓰지 않는다")


class Suggestions(BaseModel):
    message: str = Field(description="추천 목록 앞에 놓을 말. 한국어 존댓말 한 문장. 장소를 나열하지 않는다")
    picks: list[Suggestion]
    question: str = Field(description="목록 뒤에 놓을 말. ask에 적힌 것 하나만 묻는 존댓말 한 문장. ask가 비어 있으면 빈 문자열")


class Area(BaseModel):
    name: str = Field(description="동네나 지역 이름만 짧게(예: 해운대, 강남, 성산). '쪽', '근처'는 뺀다")
    lat: float | None = Field(description="그 동네 중심의 대략적인 위도. 모르면 null")
    lon: float | None = Field(description="그 동네 중심의 대략적인 경도. 모르면 null")


class ExtractedConstraints(BaseModel):
    destination: str | None = Field(description="시·군 이름만 짧게(예: 이천, 강릉). 해운대처럼 시·군 안의 동네를 말했으면 그곳이 있는 시·군(부산)을 적고 동네는 areas에 적는다. 말하지 않았으면 null")
    destination_lat: float | None = Field(description="destination 중심의 대략적인 위도. 지도 표시용. 모르면 null")
    destination_lon: float | None = Field(description="destination 중심의 대략적인 경도. 모르면 null")
    origin: str | None = Field(description="여행을 떠나는 곳(예: 서울역, 부산). '부산에서 강릉 여행'이면 부산. 말하지 않았으면 null")
    origin_lat: float | None = Field(description="origin의 대략적인 위도. origin이 없거나 어디인지 모르면 null")
    origin_lon: float | None = Field(description="origin의 대략적인 경도. origin이 없거나 모르면 null")
    start_date: str | None = Field(description="YYYY-MM-DD. 말하지 않았으면 null")
    days: int | None = Field(description="여행 일수. 1박 2일이면 2")
    budget_krw: int | None = Field(description="전체 예산(원)")
    party_size: int | None = Field(description="함께 가는 사람 수(본인 포함). 혼자면 1. 말하지 않았으면 추측하지 말고 null")
    companions: list[str] = Field(description="일행의 특징(예: 6살 아이, 부모님, 반려견, 휠체어). 없거나 말하지 않았으면 빈 목록")
    transport: Literal["car", "transit"] | None = Field(description="여행지에서 이동 수단. 자가용·렌터카·택시는 car, 버스·기차·도보는 transit. 상관없다고 하면 transit. 말하지 않았으면 null")
    start_time: str | None = Field(description="하루 시작 시각 HH:MM")
    end_time: str | None = Field(description="하루 종료 시각 HH:MM")
    purpose: str | None = Field(description="여행의 목적을 짧게(예: 온천에서 쉬기, 유명 관광지 둘러보기). 말하지 않았으면 null")
    pace: Literal["relaxed", "normal", "packed"] | None = Field(description="여유롭게·쉬는 여행이면 relaxed, 많이 둘러보기·알차게면 packed. 상관없다고 하면 normal. 말하지 않았으면 null")
    avoid: list[str] = Field(description="피하고 싶은 것과 못 먹는 음식(예: 해산물 알레르기, 등산). 없으면 빈 목록")
    preferences: list[str] = Field(
        description="선호를 영어 태그로: museum, history, art, view, walk, nature, market, food, "
                    "korean, western, cafe, craft, boat, budget, station")
    want_to_do: list[str] | None = Field(
        description="여행에서 하고 싶은 것을 짧은 한국어 낱말로(예: 서핑, 야경, 온천). '타기', '보기' 같은 말은 뺀다. "
                    "이름을 말한 장소는 must_visit에만, 숙소에 관한 말은 want_to_stay에만, '유명 관광지'나 '휴식'처럼 특정하지 않은 말은 purpose에만 넣고 여기에 되풀이하지 않는다. "
                    "없다, 아무거나, 추천해 달라고 답했으면 빈 목록. 하고 싶은 것을 아직 말하지도 답하지도 않았으면 null")
    want_to_eat: list[str] | None = Field(
        description="먹고 싶은 음식이나 종류를 짧은 한국어 낱말로(예: 돼지국밥, 해산물, 한식, 양식). 없다, 아무거나, 추천해 달라고 답했으면 "
                    "빈 목록. 먹고 싶은 것을 아직 말하지도 답하지도 않았으면 null")
    meal_requests: list[str] = Field(description="특정한 끼니를 어디서 먹을지에 대한 말을 그대로(예: 첫날 점심은 온천 안에서, 저녁은 호텔 가는 길에). 없으면 빈 목록")
    want_to_stay: list[str] | None = Field(
        description="숙소에 바라는 것을 짧은 낱말로(예: 수영장, 오션뷰, 조식). 종류, 성급, 지역은 아래 칸에만 적는다. "
                    "상관없다고 했거나 바라는 것이 더 없으면 빈 목록. 숙소 이야기를 아직 하지 않았으면 null")
    stay_kind: Literal["hotel", "resort", "pension", "guesthouse", "hanok", "camping"] | None = Field(description="원하는 숙소 종류. '좋은 호텔'이면 hotel. 말하지 않았으면 null")
    stay_min_stars: int | None = Field(description="원하는 최소 성급 1~5. '좋은 호텔', '고급'처럼 숫자를 말하지 않았으면 4. 등급 이야기가 없으면 null")
    stay_area: str | None = Field(description="숙소가 있었으면 하는 동네나 장소. 말하지 않았으면 null")
    stay_area_lat: float | None = Field(description="stay_area의 대략적인 위도. 모르면 null")
    stay_area_lon: float | None = Field(description="stay_area의 대략적인 경도. 모르면 null")
    must_visit: list[str] = Field(description="사용자가 꼭 가겠다고 이름을 말한 장소. 해운대, 강남처럼 동네나 지역 이름만 말한 것은 여기가 아니라 areas에 넣는다. 없으면 빈 목록")
    areas: list[Area] = Field(description="사용자가 가고 싶다고 한, destination 안의 동네나 지역(예: '해운대 구경', '강남 쪽으로', 도착지가 해운대). 시·군 이름 자체, 가게나 시설 이름, 숙소 위치로만 말한 동네, 가기 싫다고 한 곳은 넣지 않는다. 없으면 빈 목록")
    confirmed: bool = Field(description="안내원이 조건을 정리해 보여 준 뒤 사용자가 이대로 짜 달라고 동의했거나, 처음부터 묻지 말고 바로 짜 달라고 했으면 true. "
                                        "조건을 바꾸거나 더하는 말을 했으면 false")
    suggest: SuggestAsk | None = Field(description="사용자가 액티비티, 관광지, 식당, 숙소를 추천하거나 알려 달라고 했고(예: 액티비티 추천해 줘, 할 만한 거 뭐 있어?, 다른 것도 보여 줘) "
                                                   "그 뒤로 안내원이 아직 추천 목록을 보여 주지 않았으면 그 종류. 안내원의 질문에 '상관없어요', '알아서 해 줘'라고 맡긴 것이나 일정을 짜 달라는 말이면 null. 그 밖에는 null")


class FollowUp(BaseModel):
    message: str = Field(description="사용자에게 보낼 말. 한국어 존댓말 1~3문장")


class ResearchedPlace(BaseModel):
    name: str
    domain: Literal["attractions", "restaurants", "hotels", "activities"]
    lat: float | None = Field(description="위도. 페이지에서 찾지 못하면 확인한 주소로 추정한다. 주소도 모르면 null")
    lon: float | None
    location_estimated: bool = Field(description="좌표를 페이지에서 보지 않고 주소로 추정했으면 true")
    price_krw: int | None = Field(description="1인 요금(원). 무료면 0. 식당은 대표 식사, 숙소는 평일 1박 1실. 모르면 null")
    weekend_price_krw: int | None = Field(description="숙소의 금·토 1박 요금. 숙소가 아니거나 모르면 null")
    capacity: int | None = Field(description="숙소 1실 정원. 숙소가 아니면 null")
    stay_kind: Literal["hotel", "resort", "pension", "guesthouse", "hanok", "camping"] | None = Field(description="숙소 종류. 카라반·글램핑은 camping. 숙소가 아니면 null")
    stars: int | None = Field(description="페이지에서 확인한 숙소 성급 1~5. 숙소가 아니거나 확인하지 못했으면 null")
    rating: float | None = Field(description="페이지에 적힌 이용자 평점을 5점 만점으로 바꾼 값. 보지 못했으면 추측하지 말고 null")
    rating_count: int | None = Field(description="그 평점의 리뷰 수. 모르면 null")
    rating_url: str | None = Field(description="평점을 본 페이지의 URL. 검색에서 실제로 본 것만. 없으면 null")
    duration_min: int = Field(description="보통 머무는 시간(분). 숙소는 0")
    open: str | None = Field(description="여는 시각 HH:MM. 상시 개방이면 00:00. 숙소는 체크인 시각")
    close: str | None = Field(description="닫는 시각 HH:MM. 상시 개방이면 23:59")
    breaks: list[str] = Field(description="브레이크타임 'HH:MM-HH:MM'. 없으면 빈 목록")
    closed_weekdays: list[int] = Field(description="정기 휴무 요일. 0=월요일, 6=일요일")
    tags: list[str] = Field(description="영어 태그: museum, history, art, view, walk, nature, market, food, "
                                        "korean, western, cafe, craft, boat, spa, budget, station")
    matches: list[str] = Field(description="wishes 중 이 장소에서 실제로 할 수 있거나 먹을 수 있다고 확인한 것. 글자 그대로 옮긴다. 없으면 빈 목록")
    permanently_closed: bool
    source_url: str = Field(description="요금·시간을 확인한 페이지의 URL. 검색에서 실제로 본 것만")


class PageFact(BaseModel):
    name: str = Field(description="places의 name 그대로")
    price_krw: int | None = Field(description="글에 적힌 요금(원). 무료라고 적혀 있으면 0. 없으면 null")
    weekend_price_krw: int | None = Field(description="숙소의 금·토 1박 요금. 숙소가 아니거나 없으면 null")
    open: str | None = Field(description="여는 시각 HH:MM. 없으면 null")
    close: str | None = Field(description="닫는 시각 HH:MM. 없으면 null")
    url: str = Field(description="값을 본 페이지의 url 그대로. 아무것도 찾지 못했으면 첫 페이지의 url")


class PageFacts(BaseModel):
    places: list[PageFact]


class Research(BaseModel):
    places: list[ResearchedPlace]


class Match(BaseModel):
    wish: str = Field(description="wishes에 있는 말 그대로")
    evidence: str = Field(description="그렇게 판단한 근거. 그 장소의 name, menu, summary, tags, matches에 적힌 말을 글자 그대로 짧게 옮긴다")


class Pick(BaseModel):
    id: str
    reason: str
    matches: list[Match] = Field(description="wishes 중 이곳에서 분명히 되는 것. 이름, 메뉴, 소개, 태그로 판단한다. 같은 말이 없어도 뜻이 맞으면 된다(해산물을 원하고 메뉴에 모둠회가 있으면 맞다). 근거가 없으면 적지 않는다")


class Picks(BaseModel):
    picks: list[Pick]
    rejected: list[str] = Field(description="constraints의 avoid에 걸려 가면 안 되는 곳의 id. avoid가 없거나 걸리는 곳이 없으면 빈 목록")


class DayRoute(BaseModel):
    day: int
    sights: list[str] = Field(description="그날 갈 관광지와 체험의 id. 가는 순서대로")
    lunch: str | None = Field(description="점심을 먹을 식당 id. 사용자가 관광지나 체험 장소 안에서 먹겠다고 했을 때만 그곳의 id. 그날 meals에 점심이 없으면 null")
    dinner: str | None = Field(description="저녁을 먹을 식당 id. 규칙은 lunch와 같다")


class Route(BaseModel):
    hotel: str | None = Field(description="묵을 숙소 id. 당일 여행이면 null")
    days: list[DayRoute]
    note: str = Field(description="왜 이렇게 짰는지 사용자에게 하는 설명. 한국어 존댓말 1~2문장. 시각, 비용, 이동 시간 숫자는 쓰지 않는다")


class Change(BaseModel):
    kind: Literal["remove", "replace", "add", "move", "relax", "improve"] = Field(
        description="remove: 빼기. replace: place_id를 다른 곳으로 바꾸기. add: 새로 넣기. move: 다른 날이나 시간대로 옮기기. "
                    "relax: 그날을 느긋하게(한 곳 덜 가기). improve: 특정 장소를 말하지 않고 전체나 하루를 더 싸게, 덜 이동하게")
    place_id: str | None = Field(description="remove, replace, move에서 바꿀 곳. itinerary에 있는 place_id 그대로. 아니면 null")
    day: int | None = Field(description="몇 일차에 관한 말인지. move와 add에서는 갈 날. 말하지 않았으면 null")
    part: Literal["morning", "afternoon", "evening"] | None = Field(description="add, move에서 원하는 시간대. 말하지 않았으면 null")
    domain: Literal["sight", "meal", "hotel"] | None = Field(description="add, replace에서 새로 넣을 곳의 종류. meal은 점심·저녁 끼니만. "
                                                                     "sight는 관광, 체험, 끼니가 아닌 카페와 디저트")
    goal: Literal["near", "cheap"] | None = Field(description="더 가까운 곳, 이동 줄이기는 near. 더 저렴하게는 cheap. 말하지 않았으면 null")
    want: str | None = Field(description="새로 원하는 것을 짧은 한국어 낱말이나 장소 이름으로(예: 돼지국밥, 서핑, 감천문화마을). '저렴한 숙소', '다른 식당'처럼 종류나 정도만 말했으면 null")
    want_is_name: bool = Field(description="want가 특정한 장소의 이름이면 true. 음식이나 활동의 종류면 false")
    options: list[str] = Field(description="alternatives 중 원하는 것에 확실히 맞는 곳의 id를 좋은 순서로 최대 5개. "
                                           "맞는 곳이 없거나, 거리와 가격만 따지는 요청이면 빈 목록")


class NewConditions(BaseModel):
    """사용자가 바꿔 달라고 한 조건만. 나머지는 null."""
    start_date: str | None = Field(description="YYYY-MM-DD")
    days: int | None = Field(description="바뀐 뒤의 전체 여행 일수")
    budget_krw: int | None = Field(description="바뀐 뒤의 전체 예산(원)")
    party_size: int | None
    start_time: str | None = Field(description="하루 시작 시각 HH:MM")
    end_time: str | None = Field(description="하루 종료 시각 HH:MM")
    transport: Literal["car", "transit"] | None = Field(description="바뀐 이동 수단")


class PlanEdit(BaseModel):
    action: Literal["change", "suggest", "reply", "accept", "reject", "undo", "new_trip"]
    message: str = Field(description="reply일 때 사용자에게 보낼 말. 한국어 존댓말 1~3문장. 그 밖에는 빈 문자열")
    title: str = Field(description="change일 때 수정안 제목. 한국어 15자 이내(예: 시내에서 가까운 식당으로)")
    changes: list[Change]
    conditions: NewConditions
    on_pending: bool = Field(description="pending에 더해서 바꾸라는 말이면 true. pending 대신 다른 것을 원하거나 pending이 없으면 false")
    suggest: SuggestAsk | None = Field(description="suggest일 때 추천할 종류. 그 밖에는 null")
    new_request: str | None = Field(description="new_trip일 때 새 여행 요청 한 문장. 사용자가 그대로 두겠다고 한 조건은 trip에서 옮겨 적는다")


class Note(BaseModel):
    place_id: str
    reason: str


class Writeup(BaseModel):
    notes: list[Note]


class EditNote(BaseModel):
    message: str = Field(description="무엇이 어떻게 달라지는지 한국어 존댓말 1~2문장")
    notes: list[Note] = Field(description="added의 장소마다 추천 이유 한 문장")


class DetailItem(BaseModel):
    name: str = Field(description="메뉴, 체험, 볼거리, 객실이나 시설의 이름")
    price_krw: int | None = Field(description="페이지에서 확인한 가격(원). 무료면 0, 모르면 null")


class DetailPage(BaseModel):
    title: str = Field(description="사이트나 페이지 이름을 짧게")
    url: str = Field(description="검색에서 실제로 본 페이지의 URL")
    about: list[Literal["address", "summary", "items", "price", "reviews"]] = Field(description="이 페이지에서 확인한 항목")


class PlaceDetail(BaseModel):
    address: str | None = Field(description="도로명 주소. 확인하지 못했으면 null")
    summary: str | None = Field(description="어떤 곳인지 2~3문장")
    items: list[DetailItem]
    price_note: str | None = Field(description="요금 안내를 60자 안의 한 문장으로(예: 어른 1만원, 어린이 7천원, 주차 무료). 모르면 null")
    review_summary: str | None = Field(description="이용자 후기 요약 2~3문장. 후기를 찾지 못했으면 null")
    pages: list[DetailPage]


class LegChoice(BaseModel):
    leg: str = Field(description="legs의 leg 그대로")
    way: Literal["subway", "bus", "taxi", "rail"] = Field(description="그 구간의 options에 있는 way 하나")
    reason: str = Field(description="다른 방법보다 나은 까닭. 한국어 존댓말 한 문장. 숫자는 쓰지 않는다")


class TransitAdvice(BaseModel):
    legs: list[LegChoice]
    summary: str = Field(description="이번 여행의 이동을 어떻게 하면 좋은지. 한국어 존댓말 1~2문장. 숫자는 쓰지 않는다")
