"""LLM 구조화 출력. OpenAI strict 스키마에 맞춰 모든 필드를 필수로 둔다."""
from typing import Literal

from pydantic import BaseModel, Field


class ExtractedConstraints(BaseModel):
    destination: str | None = Field(description="시·군 이름만 짧게(예: 이천, 강릉). 말하지 않았으면 null")
    destination_lat: float | None = Field(description="destination 중심의 대략적인 위도. 지도 표시용. 모르면 null")
    destination_lon: float | None = Field(description="destination 중심의 대략적인 경도. 모르면 null")
    start_date: str | None = Field(description="YYYY-MM-DD. 말하지 않았으면 null")
    days: int | None = Field(description="여행 일수. 1박 2일이면 2")
    budget_krw: int | None = Field(description="전체 예산(원)")
    party_size: int | None
    start_time: str | None = Field(description="하루 시작 시각 HH:MM")
    end_time: str | None = Field(description="하루 종료 시각 HH:MM")
    preferences: list[str] = Field(
        description="선호를 영어 태그로: museum, history, art, view, walk, nature, market, food, "
                    "korean, western, cafe, craft, boat, budget, station")
    want_to_do: list[str] | None = Field(
        description="여행에서 하고 싶은 것을 짧은 한국어 낱말로(예: 서핑, 야경, 온천). '타기', '보기' 같은 말은 뺀다. "
                    "이름을 말한 장소는 must_visit에만 넣고 여기에 되풀이하지 않는다. "
                    "없다, 아무거나, 추천해 달라고 답했으면 빈 목록. 하고 싶은 것을 아직 말하지도 답하지도 않았으면 null")
    want_to_eat: list[str] | None = Field(
        description="먹고 싶은 음식을 짧은 한국어 낱말로(예: 돼지국밥, 해산물). 없다, 아무거나, 추천해 달라고 답했으면 "
                    "빈 목록. 먹고 싶은 것을 아직 말하지도 답하지도 않았으면 null")
    must_visit: list[str] = Field(description="사용자가 꼭 가겠다고 이름을 말한 장소. 해운대, 강남처럼 동네나 지역 이름만 말한 것은 넣지 않는다. 없으면 빈 목록")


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


class Research(BaseModel):
    places: list[ResearchedPlace]


class Pick(BaseModel):
    id: str
    reason: str


class Picks(BaseModel):
    picks: list[Pick]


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


class PlanEdit(BaseModel):
    action: Literal["change", "reply", "accept", "reject", "undo", "new_trip"]
    message: str = Field(description="reply일 때 사용자에게 보낼 말. 한국어 존댓말 1~3문장. 그 밖에는 빈 문자열")
    title: str = Field(description="change일 때 수정안 제목. 한국어 15자 이내(예: 시내에서 가까운 식당으로)")
    changes: list[Change]
    conditions: NewConditions
    on_pending: bool = Field(description="pending에 더해서 바꾸라는 말이면 true. pending 대신 다른 것을 원하거나 pending이 없으면 false")
    new_request: str | None = Field(description="new_trip일 때 새 여행 요청 한 문장. 사용자가 그대로 두겠다고 한 조건은 trip에서 옮겨 적는다")


class Note(BaseModel):
    place_id: str
    reason: str


class Writeup(BaseModel):
    notes: list[Note]


class EditNote(BaseModel):
    message: str = Field(description="무엇이 어떻게 달라지는지 한국어 존댓말 1~2문장")
    notes: list[Note] = Field(description="added의 장소마다 추천 이유 한 문장")
