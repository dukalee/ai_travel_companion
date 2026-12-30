"""식당 선택이 동선을 얼마나 돌아가게 하는지."""
import pytest

from travel_harness import timetable, tools

TRIP = {"destination": "이천", "start_date": "2027-01-09", "days": 2, "budget_krw": 1000000,
        "party_size": 2, "start_time": "09:00", "end_time": "21:00", "preferences": [],
        "must_visit": ["테르메덴"]}
SIGHTS = ["ic13", "ic14", "ic12", "ic01", "ic03", "ich1"]


def icheon(*restaurants):
    places = {p["id"]: p for d in tools.DOMAINS for p in tools.search_places("이천", d)}
    return [places[i] for i in (*SIGHTS, *restaurants)]


def test_far_restaurant_is_not_chosen_just_because_it_ranks_first():
    # 마장면의 ic23, ic28이 추천 1, 2위여도 시내 일정 사이에 두 번 다녀오지 않는다
    items = tools.schedule(icheon("ic23", "ic28", "ic21", "ic22", "ic24", "ic25", "ic26", "ic27"), TRIP, [])
    assert not {"ic23", "ic28"} & {i["place_id"] for i in items}
    assert tools.validate_plan(items, TRIP) == []


@pytest.fixture
def town(monkeypatch):
    """관광지 A, B가 동서로 3km 떨어져 있고 식당은 테스트마다 놓는다. (경도 0.01도 = 약 0.88km)"""
    def make(*foods, end_time="21:00", duration=60, days=1, closed=()):
        def place(pid, domain, lon, lat=37.5):
            return {"id": pid, "domain": domain, "name": pid, "lat": lat, "lon": lon,
                    "price_krw": 0, "duration_min": 60, "tags": []}
        hours = {p: {"open": "09:00", "close": "21:00", "closed_weekdays": []} for p in ("A", "B")}
        pool = [place("A", "attractions", 127.0), {**place("B", "attractions", 127.034), "duration_min": duration}]
        for pid, lon, close in foods:
            pool.append(place(pid, "restaurants", lon))
            hours[pid] = {"open": "11:00", "close": close, "closed_weekdays": []}
        for pid, weekday in closed:
            hours[pid]["closed_weekdays"] = [weekday]
        monkeypatch.setattr(timetable, "opening_hours", lambda: hours)
        trip = {**TRIP, "days": days, "start_time": "10:30", "end_time": end_time, "must_visit": []}
        items = tools.schedule(pool, trip, [])
        return [i["place_id"] for i in items]
    return make


def test_lunch_counts_the_way_to_the_next_place(town):
    # behind가 A에서 더 가깝지만 B와 반대쪽이다. between은 가는 길에 있다
    order = town(("behind", 126.985, "15:00"), ("between", 127.018, "15:00"), end_time="17:00")
    assert order == ["A", "between", "B"]


def test_recommended_restaurant_still_wins_when_the_detour_is_small(town):
    # 추천 순위는 앞의 두 곳(하루 두 끼). plain이 조금 더 가까워도 추천을 따른다
    order = town(("pick", 127.022, "15:00"), ("other", 127.3, "15:00"), ("plain", 127.017, "15:00"),
                 end_time="17:00")
    assert order == ["A", "pick", "B"]


def test_far_lunch_only_place_is_skipped_when_dinner_places_are_plenty(town):
    order = town(("near1", 127.017, "21:00"), ("near2", 127.018, "21:00"), ("near3", 127.019, "21:00"),
                 ("far_lunch", 127.2, "15:00"))
    assert "far_lunch" not in order and len(order) == 4


def test_place_that_closes_early_does_not_count_as_a_spare_dinner(town):
    # early는 17:30에 바로 가야 저녁을 먹을 수 있는데, B에서 가면 늦는다
    order = town(("dinner", 127.017, "21:00"), ("early", 127.3, "18:30"), ("lunch", 127.06, "15:00"),
                 duration=300, end_time="22:00")
    assert order == ["A", "lunch", "B", "dinner"]


def test_place_closed_tomorrow_is_used_today_when_meals_would_run_out(town):
    # 네 끼에 식당 네 곳. far는 멀지만 일요일(둘째 날)에 쉬므로 첫날에 가야 끼니가 채워진다
    foods = [("p", 127.017, "21:00"), ("q", 127.018, "21:00"), ("s", 127.019, "21:00"), ("far", 127.2, "21:00")]
    order = town(*foods, days=2, closed=[("far", 6)])
    assert {"p", "q", "s", "far"} <= set(order)


def test_lunch_only_place_is_used_when_it_saves_the_only_dinner(town):
    order = town(("only_dinner", 127.017, "21:00"), ("lunch", 127.05, "15:00"))
    assert order == ["A", "lunch", "B", "only_dinner"]
