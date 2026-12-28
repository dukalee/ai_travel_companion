from travel_harness import tools

SAT, MON = "2027-01-09", "2027-01-11"


def cons(**kw):
    base = {"destination": "가온시", "start_date": SAT, "days": 2, "budget_krw": 200000,
            "party_size": 1, "start_time": "09:00", "end_time": "21:00", "preferences": []}
    return {**base, **kw}


def pool():
    return [p for d in tools.DOMAINS for p in tools.search_places("가온시", d)]


def test_search_excludes_closed_places_and_other_cities():
    ids = {p["id"] for p in pool()}
    assert not ids & {"a06", "r06", "h04"}
    assert tools.search_places("없는시", "attractions") == []


def test_search_ranks_preferred_tags_first():
    first = tools.search_places("가온시", "attractions", ["museum"])[:2]
    assert {p["id"] for p in first} == {"a01", "a04"}


def test_group_poi_separates_two_areas_deterministically():
    sights = [p for p in pool() if p["id"] in ("a01", "a02", "a03", "a04")]
    groups = tools.group_poi(sights, 2)
    assert sorted(sorted(p["id"] for p in g) for g in groups) == [["a01", "a02"], ["a03", "a04"]]
    assert groups == tools.group_poi(sights, 2)


def test_schedule_has_no_overlap_and_no_hotel_on_day_trip():
    items = tools.schedule(pool(), cons(days=1), excluded=[])
    assert items and not [i for i in items if i["domain"] == "hotels"]
    assert all(a["end"] <= b["start"] for a, b in zip(items, items[1:]))


def test_schedule_books_one_night_for_two_days_and_skips_excluded():
    items = tools.schedule(pool(), cons(), excluded=["a01"])
    assert len([i for i in items if i["domain"] == "hotels"]) == 1
    assert "a01" not in {i["place_id"] for i in items}


def test_validate_flags_closed_weekday():
    items = [{"day": 1, "date": MON, "place_id": "a01", "domain": "attractions",
              "start": "10:00", "end": "11:30", "cost": 8000, "travel_cost": 0}]
    violations = tools.validate_plan(items, cons(start_date=MON, days=1))
    assert [(v["type"], v["place_id"]) for v in violations if v["type"] != "meal"] == [("hours", "a01")]


def test_validate_flags_budget_and_replan_exclusions_cover_excess():
    c = cons(budget_krw=150000)
    ranked = sorted(pool(), key=lambda p: (p["domain"] != "hotels", -p["price_krw"]))
    items = tools.schedule(ranked, c, excluded=[])
    violations = tools.validate_plan(items, c)
    assert "budget" in {v["type"] for v in violations}
    excluded = tools.exclusions(violations, items, ranked, c, excluded=[])
    assert "h03" in excluded


def test_dinner_is_only_at_a_restaurant_open_then():
    items = tools.schedule(pool(), cons(), excluded=["r03", "r04"])
    assert tools.validate_hours(items) == []


def test_missing_meal_is_a_violation_unless_the_day_ends_before_dinner():
    no_food = [p for p in pool() if p["domain"] != "restaurants"]
    items = tools.schedule(no_food, cons(days=1), excluded=[])
    assert "meal" in {v["type"] for v in tools.validate_plan(items, cons(days=1))}
    early = cons(days=1, end_time="17:00")
    lunch_only = tools.schedule(pool(), early, excluded=[])
    assert [i["domain"] for i in lunch_only].count("restaurants") == 1
    assert "meal" not in {v["type"] for v in tools.validate_plan(lunch_only, early)}
