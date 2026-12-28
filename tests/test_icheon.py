import pytest

from travel_harness import tools

from .fakes import FULL, FakeLLM
from .test_graph import meals_per_day, run

TRIP = {**FULL, "destination": "이천 테르메덴", "budget_krw": 1000000, "must_visit": ["테르메덴"]}


@pytest.mark.parametrize("day", range(11, 18))  # 2027-01-11(월) ~ 17(일)
@pytest.mark.parametrize("party", [1, 2, 4])
def test_two_day_termeden_trip_works_any_weekday(day, party):
    _, result = run(FakeLLM({**TRIP, "start_date": f"2027-01-{day}", "party_size": party}))
    assert result["violations"] == [], result["response"]
    assert "ic01" in {i["place_id"] for i in result["itinerary"]}
    assert result["cost_sum"] <= 1000000 and meals_per_day(result) == {1: 2, 2: 2}


def plan(**kw):
    c = {"destination": "이천", "start_date": "2027-01-09", "days": 2, "budget_krw": 1000000,
         "party_size": 1, "start_time": "09:00", "end_time": "21:00", "preferences": [],
         "must_visit": ["테르메덴"], **kw}
    pool = [p for d in tools.DOMAINS for p in tools.search_places("이천", d)]
    return tools.schedule(pool, c, excluded=[])


def stay_cost(**kw):
    return next(i["cost"] for i in plan(**kw) if i["domain"] == "hotels")


def test_caravan_uses_weekend_price_and_fits_four_people():
    assert stay_cost(start_date="2027-01-09") == 320000  # 토요일
    assert stay_cost(start_date="2027-01-11") == 200000  # 월요일
    assert stay_cost(start_date="2027-01-11", party_size=4) == 200000


def test_meals_avoid_break_time():
    for day in range(9, 16):
        for item in plan(start_date=f"2027-01-{day:02d}"):
            if item["place_id"] == "ic22":
                assert item["end"] <= "14:30" or item["start"] >= "16:00"


def test_validate_flags_break_time():
    item = {"day": 1, "date": "2027-01-09", "place_id": "ic22", "domain": "restaurants",
            "start": "14:05", "end": "15:05", "cost": 0, "travel_cost": 0}
    assert [v["type"] for v in tools.validate_hours([item])] == ["hours"]


def test_two_person_minimum_restaurant_is_skipped_when_alone():
    for day in range(9, 16):
        assert "ic23" not in {i["place_id"] for i in plan(start_date=f"2027-01-{day:02d}")}
