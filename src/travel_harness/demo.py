"""API 키 없이 화면과 흐름을 확인하는 가짜 모델. 입력 문장은 읽지 않는다."""
import json
import time

from langchain_core.messages import AIMessage

from .schemas import (Change, DayRoute, EditNote, ExtractedConstraints, LegChoice, NewConditions, Note, Pick, Picks, PlanEdit, Route,
                      TransitAdvice, Writeup)


class _Structured:
    def __init__(self, schema, delay):
        self.schema, self.delay = schema, delay

    def invoke(self, messages):
        time.sleep(self.delay)  # 화면에서 노드 진행이 보이도록
        return {"raw": AIMessage(content="데모"), "parsed": self.answer(messages), "parsing_error": None}

    def answer(self, messages):
        if self.schema is ExtractedConstraints:
            return ExtractedConstraints(
                destination="가온시", start_date="2027-01-09", days=2, budget_krw=200000,
                party_size=1, start_time=None, end_time=None, preferences=[],
                must_visit=[], areas=[], want_to_do=[], want_to_eat=[], destination_lat=None, destination_lon=None,
                origin="데모 출발지", origin_lat=None, origin_lon=None, companions=[], transport="transit", purpose=None,
                pace="normal", avoid=[], meal_requests=[], want_to_stay=[], stay_kind=None, stay_min_stars=None, stay_area=None,
                stay_area_lat=None, stay_area_lon=None, confirmed=False, suggest=None)
        data = json.loads(messages[-1][1])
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
