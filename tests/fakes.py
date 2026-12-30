"""OpenAI 호출만 대신한다. 그래프, 노드, 도구는 실제 코드를 쓴다."""
import json
from itertools import zip_longest

from langchain_core.messages import AIMessage

from travel_harness.schemas import (Change, DayRoute, EditNote, ExtractedConstraints, FollowUp, NewConditions, Note, Match, Pick, Picks,
                                    LegChoice, PageFacts, PlaceDetail, PlanEdit, Research, ResearchedPlace, Route, Suggestion, Suggestions,
                                    TransitAdvice, Writeup)

FULL = dict(destination="가온시", start_date="2027-01-09", days=2, budget_krw=200000,
            party_size=1, start_time=None, end_time=None, preferences=[], must_visit=[], areas=[], want_to_do=[], want_to_eat=[],
            destination_lat=None, destination_lon=None, origin="어딘가", origin_lat=None, origin_lon=None,
            companions=[], transport="transit", purpose=None, pace="normal", avoid=[], meal_requests=[], want_to_stay=[], stay_kind=None,
            stay_min_stars=None, stay_area=None, stay_area_lat=None, stay_area_lon=None, confirmed=True, suggest=None)
SOURCE = "https://example.org/places"


def place(name, domain, n=0, **changes):
    return {"name": name, "domain": domain, "lat": 37.75 + n * 0.004, "lon": 128.87 + n * 0.004,
            "price_krw": 60000 if domain == "hotels" else 10000, "weekend_price_krw": None,
            "capacity": 2, "duration_min": 60, "open": "09:00", "close": "21:00", "breaks": [],
            "closed_weekdays": [], "tags": ["walk"], "permanently_closed": False, "location_estimated": False,
            "source_url": SOURCE, "matches": [], "stay_kind": "hotel" if domain == "hotels" else None, "stars": None,
            "rating": None, "rating_count": None, "rating_url": None, **changes}


def change(kind, **values):
    return Change(**{"kind": kind, "place_id": None, "day": None, "part": None, "domain": None, "goal": None,
                     "want": None, "want_is_name": False, "options": [], **values})


def edit(*changes, action="change", conditions=None, **values):
    empty = dict.fromkeys(NewConditions.model_fields)
    return PlanEdit(**{"action": action, "message": "답", "title": "바꾸기", "changes": list(changes), "on_pending": False,
                       "conditions": NewConditions(**{**empty, **(conditions or {})}), "new_request": None, "suggest": None, **values})


def good_research(job):
    if job["domain"] == "must_visit":
        return [place(name, "activities", 9) for name in job["names"]]
    return [place(f'{job["domain"]}-{n}', job["domain"], n) for n in range(job["count"])]


class _Structured:
    def __init__(self, llm, schema, options):
        self.llm, self.schema, self.options = llm, schema, options

    def invoke(self, messages):
        self.llm.calls.append(self.schema.__name__)
        self.llm.options.append(self.options)
        content = [{"type": "web_search_call", "action": {
            "type": "search", "queries": ["검색어"], "sources": [{"type": "url", "url": SOURCE + "/"}]}}
        ] if self.options.get("tools") else "ok"
        usage = {"input_tokens": 7, "output_tokens": 3, "total_tokens": 10}
        return {"raw": AIMessage(content=content, usage_metadata=usage),
                "parsed": self.answer(messages[-1][1]), "parsing_error": None}

    def answer(self, payload):
        if self.schema is ExtractedConstraints:
            answers = self.llm.extractions
            return ExtractedConstraints(**(answers.pop(0) if len(answers) > 1 else answers[0]))
        data = json.loads(payload)
        if self.schema is PlanEdit:
            self.llm.edit_inputs.append(data)
            return self.llm.edits.pop(0)
        if self.schema is TransitAdvice:
            self.llm.rides.append(data)
            return self.llm.ride(data)
        if self.schema is EditNote:
            self.llm.notes_for.append(data)
            return EditNote(message="이렇게 바꿔 봤어요", notes=[
                Note(place_id=i, reason=f"새 설명-{i}") for i in [*(p["place_id"] for p in data["added"]), "zz99"]])
        if self.schema is FollowUp:
            self.llm.asked.append(data)
            return FollowUp(message=f'좋아요! {data["ask"]}은 어떻게 할까요?')
        if self.schema is Research:
            self.llm.jobs.append(data)
            return Research(places=[ResearchedPlace(**p) for p in self.llm.research(data)])
        if self.schema is PageFacts:
            self.llm.pages.append(data)
            return PageFacts(places=self.llm.facts(data))
        if self.schema is Suggestions:
            self.llm.suggest_inputs.append(data)
            fits = ["low", "high"]
            return Suggestions(message="이런 곳은 어떠세요?", question=f'{data["ask"]}은요?' if data["ask"] else "", picks=[
                Suggestion(id=i, what="해 보는 곳", fit=fits[n % 2], reason="취향에 맞아요") for n, i in enumerate(["zz99", *[p["id"] for p in data["places"]][:3]])])
        if self.schema is Route:
            self.llm.briefs.append(data)
            return self.llm.route(data)
        if self.schema is PlaceDetail:
            self.llm.looked.append(data)
            return PlaceDetail(**self.llm.detail)
        if self.schema is Picks:
            ids = [c["id"] for c in data["candidates"]]
            return Picks(picks=[Pick(id=i, reason=f"추천-{i}", matches=[Match(wish=w, evidence=e) for w, e in self.llm.judged.get(i, [])]) for i in ["zz99", *ids[:2]]], rejected=self.llm.rejected)
        notes = [Note(place_id=i["place_id"], reason=f'설명-{i["place_id"]}') for i in data["itinerary"]]
        return Writeup(notes=[*notes, Note(place_id="zz99", reason="지어낸 장소")])


def fastest(data):
    """구간마다 가장 빠른 것을 고르는 교통 에이전트."""
    return TransitAdvice(summary="빠른 쪽을 골랐어요", legs=[
        LegChoice(leg=leg["leg"], way=min(leg["options"], key=lambda o: o["minutes"])["way"], reason="가장 빨라요") for leg in data["legs"]])


def simple_route(data, **changes):
    """추천 순서대로 하루에 두 곳씩 넣는 플래너."""
    kinds = [[p["id"] for p in data["places"] if p["domain"] == d] for d in ("attractions", "activities")]
    sights = [i for pair in zip_longest(*kinds) for i in pair if i]
    hotel = next((p["id"] for p in data["places"] if p["domain"] == "hotels"), None)
    return Route(**{"hotel": hotel, "note": "이렇게 짰어요", "days": [
        DayRoute(day=d["day"], sights=sights[2 * n: 2 * n + 2], lunch=None, dinner=None) for n, d in enumerate(data["days"])], **changes})


class FakeLLM:
    def __init__(self, *extractions, research=lambda job: [], edits=(), route=simple_route):
        self.route, self.briefs, self.jobs, self.rejected = route, [], [], []
        self.judged = {}
        self.rides, self.ride = [], fastest
        self.looked, self.detail, self.suggest_inputs = [], None, []
        self.pages, self.facts = [], lambda data: []
        self.extractions = list(extractions) or [FULL]
        self.research = research
        self.edits, self.edit_inputs, self.notes_for = list(edits), [], []
        self.calls, self.options, self.asked = [], [], []

    def with_structured_output(self, schema, **options):
        return _Structured(self, schema, options)
