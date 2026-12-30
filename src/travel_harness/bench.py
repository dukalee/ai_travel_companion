"""벤치마크. 정해 둔 사용자들과 실제 모델로 대화해 일정을 만들고, 결과를 코드로 채점한다.

python -m travel_harness.bench            # 전체 (OpenAI 비용이 든다)
python -m travel_harness.bench 이천       # 이름에 이 말이 든 시나리오만

같은 조건과 같은 후보로 (1) 플래너 에이전트가 짠 일정과 (2) 코드가 구조까지 정한 일정을 만들어 견준다.
채점은 validate_plan을 쓰지 않는다. 그래프가 통과할 때까지 돌리는 검사라서, 그것으로 채점하면 늘 만점이 된다.
"""
import json
import sys
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from itertools import groupby
from statistics import mean

from langchain_core.callbacks import get_usage_metadata_callback
from langgraph.types import Command

from . import tools
from .config import DATA_DIR, MAX_REPLAN, MODEL, load_env
from .graph import build_graph, run_config
from .nodes import GO, OPENING

ANY = "상관없어요"
OUT = DATA_DIR.parent / "docs"
# answers: 묻는 주제마다 할 답. expect: 대화가 끝났을 때 읽어 냈어야 하는 조건. inside: 이 이름의 장소 안에서 한 끼를 먹어야 한다
SCENARIOS = [
    {"name": "이천 온천과 좋은 호텔", "city": "이천", "opening": "이천 테르메덴 가려고요",
     "answers": {"origin": "신갈역이요", "start_date": "2027년 1월 8일 금요일부터 1박 2일", "party_size": "둘이요", "transport": "차로 가요",
                 "want_to_do": "온천에서 여유롭게 쉬고 싶어요", "want_to_eat": "한식이요. 첫날 점심은 테르메덴 안에서 먹을래요",
                 "want_to_stay": "좋은 호텔이면 좋겠어요", "budget_krw": "100만원"},
     "expect": {"days": 2, "party_size": 2, "transport": "car", "pace": "relaxed", "budget_krw": 1000000, "stay_kind": "hotel", "start_date": "2027-01-08"},
     "must": ["테르메덴"], "inside": "테르메덴"},
    {"name": "이천 아이와 당일", "city": "이천", "opening": "이천으로 당일치기요, 1월 16일 토요일",
     "answers": {"origin": "수원에서요", "start_date": "2027년 1월 16일 당일치기", "party_size": "어른 둘, 7살 아이 하나", "transport": "자가용",
                 "want_to_do": "아이랑 도자기 체험이나 박물관이요", "want_to_eat": ANY, "want_to_stay": ANY, "budget_krw": "30만원"},
     "expect": {"days": 1, "party_size": 3, "transport": "car", "budget_krw": 300000, "want_to_eat": [], "start_date": "2027-01-16"}},
    {"name": "이천 빠듯한 예산", "city": "이천", "opening": "이천 1박 2일, 1월 12일 출발",
     "answers": {"origin": "서울 강남이요", "start_date": "2027년 1월 12일, 1박 2일", "party_size": "혼자 가요", "transport": "버스요",
                 "want_to_do": "유명한 곳을 많이 둘러보고 싶어요", "want_to_eat": "한식", "want_to_stay": ANY, "budget_krw": "25만원"},
     "expect": {"days": 2, "party_size": 1, "transport": "transit", "pace": "packed", "budget_krw": 250000, "want_to_stay": [], "start_date": "2027-01-12"}},
    {"name": "강릉 바다와 카페", "city": "강릉", "opening": "강릉 가고 싶어요",
     "answers": {"origin": "서울역", "start_date": "2027년 1월 9일부터 1박 2일", "party_size": "2명", "transport": "기차랑 버스",
                 "want_to_do": "바다 보면서 여유롭게요. 커피 체험도 하고 싶어요", "want_to_eat": "초당순두부", "want_to_stay": "바다가 보이는 숙소", "budget_krw": "70만원"},
     "expect": {"days": 2, "party_size": 2, "transport": "transit", "pace": "relaxed", "budget_krw": 700000, "start_date": "2027-01-09"}},
    {"name": "강릉 해산물 못 먹음", "city": "강릉", "opening": "1월 19일에 강릉 2박 3일이요",
     "answers": {"origin": "대전에서 출발해요", "start_date": "2027년 1월 19일부터 2박 3일", "party_size": "부모님 모시고 셋이요", "transport": "자가용이요",
                 "want_to_do": "유명 관광지 위주로 보통 속도로요", "want_to_eat": "한식 좋아하고 해산물 알레르기가 있어요", "want_to_stay": "3성급 이상 호텔", "budget_krw": "200만원"},
     "expect": {"days": 3, "party_size": 3, "transport": "car", "pace": "normal", "budget_krw": 2000000, "stay_min_stars": 3, "start_date": "2027-01-19"},
     "avoid": ["해산물", "물회", "해물", "아구", "고등어", "횟집", "초밥", "대게", "생선", "seafood"]},
    {"name": "부산 맛집 맡김", "city": "부산", "opening": "부산 1박 2일 여행이요",
     "answers": {"origin": "동대구역이요", "start_date": "2027년 1월 15일 출발 1박 2일", "party_size": "친구랑 둘", "transport": "대중교통",
                 "want_to_do": "야경 보고 유명한 데 알차게 돌아볼래요", "want_to_eat": "상관없어요, 평점 높은 데로요", "want_to_stay": "해운대 쪽 호텔", "budget_krw": "80만원"},
     "expect": {"days": 2, "party_size": 2, "transport": "transit", "pace": "packed", "budget_krw": 800000, "want_to_eat": [], "stay_kind": "hotel", "start_date": "2027-01-15"}},
]


def talk(graph, config, case):
    """정해 둔 답으로 대화한다. (마지막 State, 물어본 주제들, 확인을 받았는가)"""
    result, asked, summary = graph.invoke({"request": f"안내원: {OPENING}\n사용자: {case['opening']}"}, config), [], False
    for _ in range(14):
        if "__interrupt__" not in result:
            break
        ask = result["__interrupt__"][0].value
        topic = "확인" if ask["ready"] else ask["missing"][0]
        asked.append(topic)
        summary |= ask["ready"]
        result = graph.invoke(Command(resume=GO if ask["ready"] else case["answers"].get({"days": "start_date"}.get(topic, topic), ANY)), config)
    return result, asked, summary


def code_plan(pool, c):
    """비교 기준: 같은 후보로 코드가 구조까지 정한 일정. 그래프의 재계획 규칙을 그대로 쓴다."""
    excluded = []
    for _ in range(MAX_REPLAN + 1):
        items = tools.schedule(pool, c, excluded)
        if not (violations := tools.validate_plan(items, c)):
            break
        excluded = tools.exclusions(violations, items, pool, c, excluded)
    return items


def broken(items, c):
    """어긴 제약. 시간표와 원본 데이터만 보고 다시 확인한다."""
    out, hours = [], tools.opening_hours()
    minute = lambda t: int(t[:2]) * 60 + int(t[3:])
    for n in range(1, c["days"] + 1):
        day = [i for i in items if i["day"] == n]
        begin, leave = tools.day_window(c, n)
        if not day or minute(day[0]["start"]) - day[0]["travel_min"] < begin or max(minute(i["end"]) for i in day if i["domain"] != "hotels" or i is day[0]) > leave:
            out.append(f"{n}일차 시간")
        if any(minute(b["start"]) < minute(a["end"]) + b["travel_min"] for a, b in zip(day, day[1:])):
            out.append(f"{n}일차 겹침")
        if sum(i["domain"] == "restaurants" or i.get("meals_inside", 0) for i in day) < len(tools.meal_slots(c, n)):
            out.append(f"{n}일차 끼니")
        if n < c["days"] and not any(i["domain"] == "hotels" for i in day):
            out.append(f"{n}일차 숙소")
    for i in items:
        rule = hours.get(i["place_id"])
        if rule and i["domain"] != "hotels":
            if date.fromisoformat(i["date"]).weekday() in rule["closed_weekdays"] or i["start"] < rule["open"] or i["end"] > rule["close"]:
                out.append(f"{i['name']} 영업시간")
            if any(i["start"] < b and i["end"] > a for a, b in rule.get("breaks", [])):
                out.append(f"{i['name']} 브레이크타임")
    way = c.get("transfer")
    total = sum(i["cost"] + i["travel_cost"] for i in items) + (way["fare"] * 2 * (-(-c["party_size"] // 5) if c["transport"] == "car" else c["party_size"]) if way else 0)
    if total > c["budget_krw"]:
        out.append("예산")
    return out


def grade(items, pool, c, case):
    """일정 하나의 점수. 제약 40, 바란 것 35, 속도 10, 이동 15점."""
    places = {p["id"]: p for p in pool}
    used = [places[i["place_id"]] for i in items]
    wants = [w for d in ("activities", "restaurants", *(["hotels"] if c["days"] > 1 else [])) for w in tools.wishes_for(d, c)]
    checks = {w: w not in tools.unmet_wishes(used, c) for w in dict.fromkeys(wants)}
    for name in case.get("must", []):
        checks[f"{name} 방문"] = any(name in i["name"] for i in items if i["domain"] in tools.SIGHTS)
    if case.get("inside"):
        checks[f"{case['inside']} 안에서 식사"] = any(i.get("meals_inside") and case["inside"] in i["name"] for i in items)
    if case.get("avoid"):
        food = [p for p in used if p["domain"] == "restaurants"]
        checks["못 먹는 음식 피하기"] = not any(a in p["name"] or a in p["tags"] or a in p.get("matches", []) for p in food for a in case["avoid"])
    checks["긴 빈 시간 없음"] = not tools.idle_times(items)
    checks["제때 하는 식사"] = not tools.odd_meals(items)
    limit = tools.sights_per_day(c)
    counts = [sum(i["domain"] in tools.SIGHTS and i["day"] == n for i in items) for n in range(1, c["days"] + 1)]
    faults, move = broken(items, c), sum(i["travel_min"] for i in items) / c["days"]
    pace = mean(1 if limit - 1 <= n <= limit else 0 for n in counts)
    wishes = mean(checks.values()) if checks else 1
    rated = [i["rating"] for i in items if i["domain"] == "restaurants" and i.get("rating")]
    return {"score": round(40 * (not faults) + 35 * wishes + 10 * pace + 15 * max(0, 1 - move / 150)), "faults": faults,
            "wishes": round(wishes * 100), "missed": [k for k, ok in checks.items() if not ok], "pace": round(pace * 100),
            "move_per_day": round(move), "cost": tools.trip_cost(items, c), "sights": counts,
            "rating": round(mean(rated), 2) if rated else None, "meals_rated": len(rated)}


def run_case(llm, case):
    log, started = [], time.perf_counter()
    graph, config = build_graph(llm, log=log), run_config(uuid.uuid4().hex)
    row = {"name": case["name"]}
    try:
        with get_usage_metadata_callback() as usage:
            result, asked, summary = talk(graph, config, case)
        c = result["constraints"]
        wrong = {k: c.get(k) for k, v in case["expect"].items() if c.get(k) != v}
        row.update(asked=asked, confirmed=summary, read=round(100 * (1 - len(wrong) / len(case["expect"]))), wrong=wrong,
                   made=bool(result.get("itinerary")) and not result["violations"], rounds=result.get("plan_round", 0),
                   by_planner=bool(result.get("route")), response=result.get("response", ""),
                   tokens=sum(u["total_tokens"] for u in usage.usage_metadata.values()),
                   llm_calls=sum(e["node"] in ("constraints", "ask_user", "research_agent", "domain_agent", "plan_route", "write_itinerary") for e in log))
        # 플래너가 돌려받은 까닭과 조사에서 버린 장소. 점수가 낮을 때 원인을 찾는 데 쓴다
        seen = [v["detail"] for s in graph.get_state_history(config) for v in s.values.get("violations") or []]
        row.update(problems=list(dict.fromkeys(seen)), dropped=(result.get("research_report") or {}).get("dropped", []))
        if result.get("itinerary") and result.get("pool"):
            row["planner"] = grade(result["itinerary"], result["pool"], c, case)
            plain = {**c, "inside_meals": []}
            row["code"] = grade(code_plan(result["pool"], plain), result["pool"], plain, case)
            row["plan"] = [f"{i['day']}일차 {i['start']} {i['name']}" for i in result["itinerary"]]
            if not row["made"]:
                row["planner"]["score"] = 0
    except Exception as error:  # 한 시나리오가 멈춰도 나머지 결과는 남긴다
        row["error"] = f"{type(error).__name__}: {error}"[:300]
    row["seconds"] = round(time.perf_counter() - started)
    return row


def report(rows):
    done = [r for r in rows if r.get("planner")]
    avg = lambda arm, key: round(mean(r[arm][key] for r in done), 1) if done else 0
    kept = lambda arm: sum(not r[arm]["faults"] for r in done)
    lines = [f"# 벤치마크 ({date.today().isoformat()}, `{MODEL}`)", "",
             "`python -m travel_harness.bench`가 만든 파일이다. 사용자 역할은 정해 둔 답을 쓰고, 나머지는 실제 모델과 실제 웹 조사로 돌렸다. 시나리오마다 한 번씩 돌린 값이라 다시 돌리면 달라질 수 있다.", "",
             "점수(100점): 제약을 모두 지킴 40, 바란 것이 들어간 비율 35, 원한 속도 10, 하루 이동 시간이 짧을수록 15. 같은 조건과 후보로 짠 두 일정을 견준다.", "",
             "| | 플래너 에이전트 | 코드만 |", "|---|---|---|",
             f"| 평균 점수 | {avg('planner', 'score')} | {avg('code', 'score')} |",
             f"| 제약을 모두 지킨 일정 | {kept('planner')}/{len(done)} | {kept('code')}/{len(done)} |",
             f"| 바란 것이 들어간 비율 | {avg('planner', 'wishes')}% | {avg('code', 'wishes')}% |",
             f"| 원한 속도에 맞은 날 | {avg('planner', 'pace')}% | {avg('code', 'pace')}% |",
             f"| 하루 이동 시간 | {avg('planner', 'move_per_day')}분 | {avg('code', 'move_per_day')}분 |", "",
             f"일정 완성 {sum(bool(r.get('made')) for r in rows)}/{len(rows)}, 조건을 정리해 확인받음 {sum(bool(r.get('confirmed')) for r in rows)}/{len(rows)}, "
             f"조건을 맞게 읽은 비율 {round(mean(r.get('read', 0) for r in rows))}%, 평균 {round(mean(r['seconds'] for r in rows))}초, "
             f"평균 토큰 {round(mean(r.get('tokens', 0) for r in rows)):,}", "",
             "| 시나리오 | 플래너 | 코드만 | 짠 횟수 | 못 넣은 것(플래너) | 못 넣은 것(코드만) | 잘못 읽은 조건 | 걸린 시간 |", "|---|---|---|---|---|---|---|---|"]
    for r in rows:
        p, k = r.get("planner"), r.get("code")
        lines.append(f"| {r['name']} | {p['score'] if p else '실패'} | {k['score'] if k else '-'} | {r.get('rounds', 0)}{'' if r.get('by_planner') else ' → 코드'} | "
                     f"{', '.join([*p['faults'], *p['missed']]) or '없음' if p else r.get('error') or r.get('response', '')[:80]} | "
                     f"{', '.join([*k['faults'], *k['missed']]) or '없음' if k else '-'} | {', '.join(f'{a}={b}' for a, b in r.get('wrong', {}).items()) or '없음'} | {r['seconds']}초 |")
    return "\n".join(lines) + "\n"


def main(argv=None, llm=None, out=OUT):
    argv = sys.argv[1:] if argv is None else argv
    cases = [s for s in SCENARIOS if not argv or any(a in s["name"] for a in argv)]
    if llm is None:
        from .cli import make_llm
        llm = make_llm()
    # 같은 도시는 조사 결과 파일을 함께 쓰므로 차례로, 다른 도시는 동시에 돌린다
    groups = [list(g) for _, g in groupby(sorted(cases, key=lambda s: s["city"]), key=lambda s: s["city"])]
    with ThreadPoolExecutor(len(groups)) as pool:
        rows = [r for g in pool.map(lambda g: [run_case(llm, s) for s in g], groups) for r in g]
    if not argv:
        (out / "benchmark.md").write_text(report(rows), encoding="utf-8")
        (out / "benchmark.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    return rows


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    load_env()
    found = main()
    print(report(found))
