"""OpenAI 호출만 대신한다. 그래프, 노드, 도구는 실제 코드를 쓴다."""
import json

from langchain_core.messages import AIMessage

from travel_harness.schemas import (Change, EditNote, ExtractedConstraints, FollowUp, NewConditions, Note, Pick, Picks,
                                    PlanEdit, Research, ResearchedPlace, Writeup)

FULL = dict(destination="가온시", start_date="2027-01-09", days=2, budget_krw=200000,
            party_size=1, start_time=None, end_time=None, preferences=[], must_visit=[], want_to_do=[], want_to_eat=[],
            destination_lat=None, destination_lon=None)
SOURCE = "https://example.org/places"


def place(name, domain, n=0, **changes):
    return {"name": name, "domain": domain, "lat": 37.75 + n * 0.004, "lon": 128.87 + n * 0.004,
            "price_krw": 60000 if domain == "hotels" else 10000, "weekend_price_krw": None,
            "capacity": 2, "duration_min": 60, "open": "09:00", "close": "21:00", "breaks": [],
            "closed_weekdays": [], "tags": ["walk"], "permanently_closed": False, "location_estimated": False,
            "source_url": SOURCE, "matches": [], **changes}


def change(kind, **values):
    return Change(**{"kind": kind, "place_id": None, "day": None, "part": None, "domain": None, "goal": None,
                     "want": None, "want_is_name": False, "options": [], **values})


def edit(*changes, action="change", conditions=None, **values):
    empty = dict.fromkeys(NewConditions.model_fields)
    return PlanEdit(**{"action": action, "message": "답", "title": "바꾸기", "changes": list(changes), "on_pending": False,
                       "conditions": NewConditions(**{**empty, **(conditions or {})}), "new_request": None, **values})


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
        if self.schema is EditNote:
            self.llm.notes_for.append(data)
            return EditNote(message="이렇게 바꿔 봤어요", notes=[
                Note(place_id=i, reason=f"새 설명-{i}") for i in [*(p["place_id"] for p in data["added"]), "zz99"]])
        if self.schema is FollowUp:
            self.llm.asked.append(data)
            return FollowUp(message=f'좋아요! {data["ask"]}은 어떻게 할까요?')
        if self.schema is Research:
            return Research(places=[ResearchedPlace(**p) for p in self.llm.research(data)])
        if self.schema is Picks:
            ids = [c["id"] for c in data["candidates"]]
            return Picks(picks=[Pick(id=i, reason=f"추천-{i}") for i in ["zz99", *ids[:2]]])
        notes = [Note(place_id=i["place_id"], reason=f'설명-{i["place_id"]}') for i in data["itinerary"]]
        return Writeup(notes=[*notes, Note(place_id="zz99", reason="지어낸 장소")])


class FakeLLM:
    def __init__(self, *extractions, research=lambda job: [], edits=()):
        self.extractions = list(extractions) or [FULL]
        self.research = research
        self.edits, self.edit_inputs, self.notes_for = list(edits), [], []
        self.calls, self.options, self.asked = [], [], []

    def with_structured_output(self, schema, **options):
        return _Structured(self, schema, options)
