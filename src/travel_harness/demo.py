"""API 키 없이 화면과 흐름을 확인하는 가짜 모델. 입력 문장은 읽지 않지만, 조건은 실제처럼 답할 때마다 한 주제씩 채운다."""
import json
import time

from langchain_core.messages import AIMessage

from .schemas import (Change, DayRoute, EditNote, ExtractedConstraints, FollowUp, LegChoice, NewConditions, Note, Pick, Picks, PlanEdit, Route,
                      TransitAdvice, Writeup)


# 답할 때마다 하나씩 채우는 주제와, 그 전에 묻는 말. nodes.REQUIRED의 순서와 같다
TOPICS = [("언제 떠나서 며칠 동안 여행하시나요?", {"start_date": "2027-01-09", "days": 2}),
          ("몇 분이 함께 가시나요?", {"party_size": 1}),
          ("자가용으로 가시나요, 대중교통으로 가시나요?", {"transport": "transit"}),
          ("어떤 여행을 원하세요? 하고 싶은 것이 있으면 알려 주세요.", {"want_to_do": [], "pace": "normal"}),
          ("좋아하는 음식이나 못 먹는 음식이 있나요?", {"want_to_eat": []}),
          ("숙소는 어떤 곳이 좋으세요?", {"want_to_stay": []}),
          ("일행 전체 예산은 얼마인가요?", {"budget_krw": 200000})]


def _answered(talk: str) -> int:
    """출발지와 도착지를 적은 첫 말 뒤로 답한 횟수."""
    return max(talk.count("사용자: ") - 1, 0)


class _Structured:
    def __init__(self, schema, delay):
        self.schema, self.delay = schema, delay

    def invoke(self, messages):
        time.sleep(self.delay)  # 화면에서 노드 진행이 보이도록
        return {"raw": AIMessage(content="데모"), "parsed": self.answer(messages), "parsing_error": None}

    def answer(self, messages):
        if self.schema is ExtractedConstraints:
            told = {k: v for _, values in TOPICS[:_answered(messages[-1][1])] for k, v in values.items()}
            return ExtractedConstraints(**{**dict.fromkeys(ExtractedConstraints.model_fields), "destination": "가온시", "origin": "데모 출발지",
                                           **{k: [] for k in ("preferences", "must_visit", "areas", "companions", "avoid", "meal_requests")},
                                           "confirmed": False, **told})
        data = json.loads(messages[-1][1])
        if self.schema is FollowUp:
            step = _answered(data["conversation"])
            return FollowUp(message=("데모라서 적으신 내용은 읽지 않고, 가상 도시 가온시의 정해진 값으로 채웁니다. " if not step else "")
                            + TOPICS[min(step, len(TOPICS) - 1)][0])
        if self.schema is PlanEdit:  # 무슨 말을 해도 하루를 느긋하게 바꾸자고 한다
            relax = Change(kind="relax", place_id=None, day=None, part=None, domain=None, goal=None, want=None,
                           want_is_name=False, options=[])
            return PlanEdit(action="change", message="", title="하루를 느긋하게", changes=[relax], on_pending=False,
                            conditions=NewConditions(**dict.fromkeys(NewConditions.model_fields)), new_request=None, suggest=None)
        if self.schema is TransitAdvice:  # 구간마다 가장 싼 것
            return TransitAdvice(summary="데모: 구간마다 가장 싼 방법을 골랐습니다.", legs=[
                LegChoice(leg=leg["leg"], way=min(leg["options"], key=lambda o: o["cost"])["way"], reason="데모: 가장 저렴합니다.") for leg in data["legs"]])
        if self.schema is EditNote:
            return EditNote(message="데모: 가장 바쁜 날에서 한 곳을 덜 가 봤어요.",
                            notes=[Note(place_id=i["place_id"], reason="데모") for i in data["added"]])
        if self.schema is Route:  # 추천 순서대로 하루에 두 곳씩
            kind = lambda *ds: [p["id"] for p in data["places"] if p["domain"] in ds]
            sights = kind("attractions", "activities")
            return Route(hotel=next(iter(kind("hotels")), None), note="데모: 추천 순서대로 하루에 두 곳씩 넣었습니다.",
                         days=[DayRoute(day=d["day"], sights=sights[2 * n: 2 * n + 2], lunch=None, dinner=None) for n, d in enumerate(data["days"])])
        if self.schema is Picks:
            return Picks(picks=[Pick(id=c["id"], reason="데모", matches=[]) for c in data["candidates"]], rejected=[])
        return Writeup(notes=[Note(place_id=i["place_id"], reason="데모") for i in data["itinerary"]])


class DemoLLM:
    def __init__(self, delay=0.0):
        self.delay = delay

    def with_structured_output(self, schema, **options):
        return _Structured(schema, self.delay)
