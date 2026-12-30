"""일정을 만들지 못했을 때, 무엇을 얼마나 바꾸면 되는지 실제로 짜 보고 알려 준다."""
from datetime import date, timedelta

from . import tools
from .config import MAX_REPLAN

STEP = 10_000  # 예산은 만 원 단위로 올려 말한다
MAX_OPTIONS = 3
LATEST = "23:00"


def _solve(pool: list[dict], constraints: dict) -> list[dict] | None:
    """코드가 짠 시간표. 제약을 지키는 것이 없으면 None."""
    out = []
    for _ in range(MAX_REPLAN + 1):
        items = tools.schedule(pool, constraints, out)
        if not (broken := tools.validate_plan(items, constraints)):
            return items
        out = tools.exclusions(broken, items, pool, constraints, out)
    return None


def ways_out(pool: list[dict], constraints: dict, excluded=()) -> list[dict]:
    """[{text: 보여 줄 말, say: 고르면 보낼 말}]. 모두 그대로 하면 일정이 나오는 것을 확인한 안이다."""
    c, found = constraints, []

    def add(text, say):
        found.append({"text": text, "say": say})
    rich = {**c, "budget_krw": 10 ** 12}
    plans = [p for out in ([], list(excluded)) if (p := tools.schedule(pool, rich, out)) and not tools.validate_plan(p, rich)]
    if plans:
        need = -(-min(tools.trip_cost(p, c) for p in plans) // STEP) * STEP
        if need > c["budget_krw"]:
            add(f"예산을 {need - c['budget_krw']:,}원 늘려 전체 {need:,}원으로", f"전체 예산을 {need:,}원으로 바꿔 주세요")
    for name in c.get("must_visit", []):
        if _solve(pool, {**c, "must_visit": [w for w in c["must_visit"] if w != name]}):
            add(f"'{name}' 빼기", f"{name}은(는) 빼 주세요")
    if c["days"] > 1 and _solve(pool, {**c, "days": c["days"] - 1}):
        days = c["days"] - 1
        add(f"{days}일로 줄이기" if days > 1 else "당일로 줄이기", f"{f'{days - 1}박 {days}일' if days > 1 else '당일 여행'}로 바꿔 주세요")
    first = date.fromisoformat(c["start_date"])
    for shift in (1, -1, 2, -2):
        day = first + timedelta(days=shift)
        if len(found) < MAX_OPTIONS and day > date.today() and _solve(pool, {**c, "start_date": day.isoformat()}):
            add(f"출발일을 {day.month}월 {day.day}일({'월화수목금토일'[day.weekday()]})로", f"출발일을 {day.isoformat()}로 바꿔 주세요")
            break
    if len(found) < MAX_OPTIONS and c["end_time"] < LATEST and _solve(pool, {**c, "end_time": LATEST}):
        add("마지막 날 23시까지 돌아오기", f"마지막 날 {LATEST}까지 돌아오면 돼요")
    return found[:MAX_OPTIONS]
