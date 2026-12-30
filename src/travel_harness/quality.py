"""제약은 지켰지만 아쉬운 점을 찾는다. 모두 결정론적 코드다."""
import re

from .store import SIGHTS
from .timetable import _minutes, day_window
from .wishes import fulfils, wishes_for

LATE_LUNCH = 15 * 60
LATE_START = 120  # 나설 수 있는 때부터 첫 일정까지 이보다 오래 비면 늦은 시작이다
ENOUGH_DAY = 300  # 쓸 수 있는 시간이 이만큼인데 관광지나 체험이 하나도 없으면 아쉽다
LONG_IDLE = 180  # 갈 곳 없이 이만큼 비면 아쉬운 일정으로 본다


def odd_meals(items: list[dict]) -> list[dict]:
    """영업시간에는 맞지만 먹기 이상한 끼니: 오후 3시가 넘은 점심, 앞 끼니와 두 시간 반도 떨어지지 않은 저녁."""
    found = []
    for day in sorted({i["day"] for i in items}):
        meals = [i for i in items if i["day"] == day and i["domain"] == "restaurants"]
        if len(meals) > 1 and _minutes(meals[0]["start"]) > LATE_LUNCH:
            found.append({**meals[0], "why": f'{day}일차 점심이 {meals[0]["start"]}로 너무 늦습니다'})
        elif len(meals) > 1 and _minutes(meals[1]["start"]) - _minutes(meals[0]["end"]) < 150:
            found.append({**meals[1], "why": f"{day}일차 점심과 저녁이 너무 붙어 있습니다"})
    return found


def idle_times(items: list[dict]) -> list[dict]:
    """아무 데도 가지 않고 오래 비는 시간."""
    found = []
    for a, b in zip(items, items[1:]):
        if a["day"] == b["day"] and _minutes(b["start"]) - b["travel_min"] - _minutes(a["end"]) > LONG_IDLE:
            found.append({**b, "why": f'{a["day"]}일차 {a["end"]}부터 {b["start"]}까지 할 일 없이 비어 있습니다'})
    return found


# 이름과 메뉴에서 알아보는 음식 갈래. 비슷한 끼니가 이어지는지 볼 때만 쓴다
FOODS = {"회": r"횟집|활어|생선회|모둠회|모둠생선회|물회|회정식|회덮밥|회코스|스시|초밥|사시미", "해물탕·찜": r"해물|해신탕|아귀|조개|꽃게|대게",
         "고기구이": r"갈비(?!탕)|삼겹|한우|구이|불고기|곱창|막창", "국밥·탕": r"국밥|설렁탕|곰탕|갈비탕|해장국|순대국", "면": r"칼국수|밀면|냉면|국수|라멘|우동|막국수",
         "중식": r"짜장|짬뽕|탕수육|만두", "피자·파스타": r"피자|파스타|스파게티"}


def food_of(place: dict) -> str | None:
    """이름으로 먼저 알고, 이름에 없으면 메뉴에 가장 많이 나오는 갈래로 본다."""
    if found := next((food for food, words in FOODS.items() if re.search(words, place["name"])), None):
        return found
    counts = {food: len(re.findall(words, place.get("menu") or "")) for food, words in FOODS.items()}
    best = max(counts, key=counts.get)
    return best if counts[best] else None


def same_foods(items: list[dict], pool: list[dict], constraints: dict) -> list[dict]:
    """비슷한 음식이 이어지는 끼니. 사용자가 원한 음식이면 두 끼까지는 괜찮다."""
    by_id, found, run = {p["id"]: p for p in pool}, [], []
    for i in [i for i in items if i["domain"] == "restaurants" and i["place_id"] in by_id]:
        place = by_id[i["place_id"]]
        food = food_of(place)
        run = [*run, place] if run and food and food == food_of(run[-1]) else [place]
        wanted = any(fulfils(p, w) for p in run for w in wishes_for("restaurants", constraints))
        if len(run) > (2 if wanted else 1):
            found.append({**i, "kind": "food", "why": f'{i["day"]}일차 {i["name"]}까지 비슷한 음식({food})이 {len(run)}끼 이어집니다'})
    return found


def late_starts(items: list[dict], constraints: dict) -> list[dict]:
    """나설 수 있는데도 첫 일정이 늦은 날과, 식사 말고는 갈 곳이 없는 날."""
    found = []
    for day in range(1, constraints["days"] + 1):
        first, (begin, leave) = next((i for i in items if i["day"] == day), None), day_window(constraints, day)
        if first and leave - begin >= ENOUGH_DAY and not any(i["day"] == day and i["domain"] in SIGHTS for i in items):
            found.append({**first, "kind": "late", "why": f"{day}일차에는 식사 말고 갈 곳이 없습니다"})
        elif first and first["domain"] != "hotels" and _minutes(first["start"]) - first["travel_min"] - begin > LATE_START:
            found.append({**first, "kind": "late", "why": f'{day}일차는 첫 일정이 {first["start"]}에 시작합니다'})
    return found


def weak_points(items: list[dict], pool: list[dict], constraints: dict) -> list[dict]:
    """코드가 스스로 고쳐 볼 아쉬운 점."""
    return [*late_starts(items, constraints), *same_foods(items, pool, constraints)]
