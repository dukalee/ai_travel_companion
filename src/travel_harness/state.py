from typing import Annotated, TypedDict


def merge_dict(a: dict, b: dict) -> dict:
    return {**a, **b}


class TravelState(TypedDict, total=False):
    request: str
    constraints: dict
    missing: list[str]
    question: str  # 대화 에이전트가 쓴, 사용자에게 보낼 말
    clarify_count: int
    api_report: dict  # 무료 API 결과 {kept, dropped, note}
    research_jobs: list[dict]  # 웹 조사가 필요한 영역. 비어 있으면 조사하지 않는다
    research: Annotated[dict, merge_dict]  # 병렬 쓰기: {domain: {places, sources}}
    research_report: dict  # {kept, dropped}
    research_round: int
    shortage: dict  # 꼭 필요한데 모자란 영역: {domain: {need, have}}
    candidates: Annotated[dict, merge_dict]  # 병렬 쓰기: {domain: [place]}
    pool: list[dict]
    excluded_ids: list[str]
    itinerary: list[dict]
    cost_sum: int
    unmet_wishes: list[str]  # 하고 싶은 것, 먹고 싶은 것 중 일정에 넣지 못한 것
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
