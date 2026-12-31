from typing import Annotated, TypedDict


def merge_dict(a: dict, b: dict) -> dict:
    return {**a, **b}


class TravelState(TypedDict, total=False):
    request: str
    origin: dict | None  # 출발지 {lat, lon, name}. 브라우저가 준 내 위치는 name이 없고 LLM에 보내지 않는다
    constraints: dict
    missing: list[str]
    confirmed: bool  # 모은 조건을 요약해 보여 주고 이대로 짜도 된다는 답을 받았는가
    suggest: dict | None  # 추천해 달라고 한 것 {kind, wants}
    suggestions: list[dict]  # 이번에 보여 줄 추천 카드
    suggested: list[str]  # 이미 추천한 곳의 이름. 또 물으면 다른 곳을 보여 준다
    question: str  # 대화 에이전트가 쓴, 사용자에게 보낼 말
    clarify_count: int
    known: dict  # 내 장소 데이터에서 찾은 것 {have, named, stale, recheck}
    api_report: dict  # 무료 API 결과 {kept, dropped, note}
    research_jobs: list[dict]  # 웹 조사가 필요한 영역. 비어 있으면 조사하지 않는다
    research: Annotated[dict, merge_dict]  # 병렬 쓰기: {domain: {places, sources}}
    research_report: dict  # {kept, dropped}
    research_round: int
    shortage: dict  # 꼭 필요한데 모자란 영역: {domain: {need, have}}
    candidates: Annotated[dict, merge_dict]  # 병렬 쓰기: {domain: [place]}
    pool: list[dict]
    excluded_ids: list[str]
    route: dict | None  # 플래너가 정한 구조 {hotel, days, note}. None이면 코드가 구조까지 정한다
    plan_round: int
    draft: dict | None  # 제약은 지켰지만 아쉬운 점이 있는 플래너의 안. 다시 짠 안이 더 나쁘면 이것을 쓴다
    itinerary: list[dict]
    cost_sum: int
    transit: dict | None  # 구간마다 견준 지하철·버스·택시와 추천 {legs, note, cost, base, over}. 자가용이면 None
    unmet_wishes: list[str]  # 하고 싶은 것, 먹고 싶은 것 중 일정에 넣지 못한 것
    cautions: list[str]  # 고쳐 봤지만 남은 아쉬운 점(늦은 시작, 비슷한 끼니)
    alternatives: list[dict]  # 일정을 만들지 못했을 때, 바꾸면 되는 것 {text, say}
    violations: list[dict]
    retry_count: int
    response: str
    # 아래는 완성된 일정을 대화로 고칠 때 쓴다
    message: str | None  # 이번에 사용자가 한 말
    decision: str | None  # 수정안에 대한 결정: apply, reject, undo
    edit: dict  # 읽어 낸 변경 {action, title, changes, conditions, constraints, base}
    proposal: dict | None  # 승인을 기다리는 수정안. 승인하기 전에는 itinerary를 바꾸지 않는다
    passed: list[str]  # 제안했지만 사용자가 받지 않은 장소
    history: list[dict]  # 되돌릴 수 있는 이전 일정
    talk: list[dict]  # 일정을 고치며 나눈 최근 대화
