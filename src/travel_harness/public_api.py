"""무료 공공 API.

TOUR_API_KEY  공공데이터포털 일반 인증키. 관광공사(장소)와 행정안전부(식당 폐업 여부)에 함께 쓴다.
              두 API를 포털에서 각각 활용 신청해야 한다

키를 넣은 뒤 확인: python -m travel_harness.public_api 부산
"""
import json
import os
import re
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from statistics import median
from urllib.parse import unquote, urlencode

from . import open_data, tools

TOUR = "https://apis.data.go.kr/B551011/KorService2"
TOUR_PAGE = "https://www.data.go.kr/data/15101578/openapi.do"  # 장소의 출처로 남긴다
LICENCE = "https://apis.data.go.kr/1741000/general_restaurants_v2/info_v2"
TYPES = {"attractions": (12, 14, 38), "restaurants": (39,), "hotels": (32,), "activities": (28,)}
DOMAIN_OF = {str(t): d for d, types in TYPES.items() for t in types}
SHOPS, MARKET = 38, "SH06"  # 쇼핑 유형에서는 전통시장만 쓴다
STAY_MIN = {12: 90, 14: 90, 28: 120, 32: 0, 38: 90, 39: 60}  # API에 없는 값. 유형별로 정한 체류 시간
HOURS = {12: "usetime", 14: "usetimeculture", 28: "usetimeleports", 38: "opentime", 39: "opentimefood"}
REST = {12: "restdate", 14: "restdateculture", 28: "restdateleports", 38: "restdateshopping", 39: "restdatefood"}
FEE = {14: "usefee", 28: "usefeeleports"}
RADIUS_M = 20000
WORKERS = 6
GAP = 0.06  # 호출 사이의 간격(초). 공공데이터포털은 초당 호출 수를 제한한다
TRIES = 3
LISTED = 300
AREA_SEEN = 6  # 가고 싶다고 한 동네마다 상세를 보는 곳
HOTELS_SEEN = 30  # 요금을 적어 둔 숙소가 넷에 하나쯤이라 넉넉히 본다
# 관광공사 분류(lclsSystm)의 앞부분 → 태그. 긴 것이 먼저 맞는다
CLASS_TAGS = {"FD01": ["korean", "food"], "FD0201": ["chinese", "food"], "FD0202": ["japanese", "food"], "FD0203": ["western", "food"],
              "FD0304": ["snack", "food"], "FD": ["food"], "FD05": ["cafe"], "NA": ["nature", "view", "walk"], "HS": ["history"], "VE07": ["museum", "art"],
              "VE03": ["walk"], "VE01": ["view"], "SH06": ["market", "food"], "EX02": ["craft"], "EX0501": ["spa"], "EX0505": ["spa"], "LS02": ["boat"]}
CLASS_STAY = {"AC01": "hotel", "AC02": "resort", "AC0302": "hanok", "AC03": "pension", "AC04": "motel", "AC05": "camping", "AC06": "guesthouse"}
NOT_A_MEAL = ("FD0301", "FD0305", "FD04", "FD05", "A05020900")  # 빵집, 이동음식, 술집, 카페


_turn, _next = threading.Lock(), [0.0]


class ApiError(Exception):
    """메시지에 주소나 키를 넣지 않는다."""


def has_tour() -> bool:
    return bool(os.environ.get("TOUR_API_KEY"))


def _get(url: str, params: dict) -> dict:
    for left in reversed(range(TRIES)):
        with _turn:
            time.sleep(max(0, _next[0] - time.monotonic()))
            _next[0] = time.monotonic() + GAP
        try:
            with urllib.request.urlopen(f"{url}?{urlencode(params)}", timeout=8) as response:
                body = response.read().decode("utf-8", "replace")
            break
        except urllib.error.HTTPError as exc:
            # 초당 제한에 걸렸을 때만 잠시 쉬었다가 다시 부른다. 하루 한도를 다 썼으면 다시 불러도 소용없다
            if exc.code != 429 or not left or b"PER_SECOND" not in exc.read():
                raise ApiError("오늘 조회 한도를 넘음" if exc.code == 429 else f"HTTP {exc.code}") from None
            time.sleep(1.1)
        except OSError as exc:
            raise ApiError(type(exc).__name__) from None
    try:
        return json.loads(body)
    except ValueError:  # 공공데이터포털은 키 오류와 한도 초과를 XML로 알린다
        code = re.search(r"<returnReasonCode>(\d+)<", body)
        raise ApiError(f"공공데이터포털 오류 {code[1]}" if code else "JSON이 아닌 응답") from None


def _rows(url: str, params: dict) -> list[dict]:
    # 포털은 인코딩된 키와 디코딩된 키를 함께 준다. 어느 쪽을 넣어도 되게 풀어서 보낸다
    data = _get(url, {"serviceKey": unquote(os.environ["TOUR_API_KEY"]), **params})
    data = data.get("response", data)
    code = str((data.get("header") or {}).get("resultCode", "0"))
    if code.strip("0"):
        raise ApiError(f"결과 코드 {code}")
    items = (data.get("body") or {}).get("items") or {}
    rows = items.get("item", []) if isinstance(items, dict) else items
    return [rows] if isinstance(rows, dict) else rows


def _tour(operation: str, **params) -> list[dict]:
    return _rows(f"{TOUR}/{operation}", {"MobileOS": "ETC", "MobileApp": "TravelApp", "_type": "json", **params})


# ---------- 사람이 읽는 글에서 값 뽑기 ----------
def _plain(text) -> str:
    return re.sub(r"<[^>]+>|&nbsp;", " ", str(text or ""))


def _clock(match) -> str:
    """'오후 6시 30분', '9:00' → '18:30', '09:00'"""
    half, hour, minute = match[1], int(match[2]), match[3] or match[4] or "0"
    return f'{hour + 12 if half == "오후" and hour < 12 else hour:02d}:{int(minute):02d}'


def read_hours(text) -> tuple[str | None, str | None, list[str]]:
    """'11:00~21:00 (브레이크타임 15:00~17:00)' → (여는 시각들, 닫는 시각들, 쉬는 시간). 읽지 못하면 None."""
    text = re.sub(r"(오전|오후)?\s*(\d{1,2})\s*(?::\s*(\d{2})|시(?!간)(?:\s*(\d{1,2})분)?)",
                  _clock, _plain(text))
    spans = [(m.start(), m[1], m[2]) for m in re.finditer(r"(\d{2}:\d{2})\s*(?:~|-|–|∼|부터)\s*(?:익일|다음날)?\s*(\d{2}:\d{2})", text)]
    breaks = [s for s in spans if re.search(r"브레이크|준비\s*시간|휴게", text[max(0, s[0] - 14):s[0]])]
    opens = [s for s in spans if s not in breaks]
    if opens:
        return " ".join(s[1] for s in opens), " ".join(s[2] for s in opens), [f"{s[1]}-{s[2]}" for s in breaks]
    if re.search(r"24\s*시간|상시|연중\s*개방|제한\s*없음", text):
        return "00:00", "23:59", []
    return None, None, []


def read_closed(text) -> list[int]:
    """'매주 월요일, 명절 당일' → [0]. 격주 휴무도 그 요일은 쉬는 날로 본다."""
    text = _plain(text)
    days = set(re.findall(r"([월화수목금토일])요일", text))
    for group in re.findall(r"매주\s*((?:[월화수목금토일]\s*[,·/]?\s*)+)(?!요일)", text):
        days |= set(re.findall(r"[월화수목금토일]", group))
    return sorted("월화수목금토일".index(d) for d in days)


def _amounts(text) -> list[int]:
    found = [int(n.replace(",", "")) for n in re.findall(r"(\d{1,3}(?:,\d{3})+|\d{3,7})\s*원", _plain(text))]
    return [n for n in found if n >= 100]


FEE_NAMES = re.compile(r"입\s*장\s*료|관람료|(?<!시설)(?<!시설 )이용\s*(?:요금|료)|체험료")
NOT_ENTRY = re.compile(r"주차|유람선|보트|야영|캠핑|대여|숙박|평상|촬영|대관")


def read_fee(text) -> int | None:
    """어른 요금. '무료'만 있으면 0, 읽지 못하면 None. 주차나 유람선처럼 입장료가 아닌 줄은 뺀다."""
    lines = re.split(r"<br\s*/?>|\n|※|■|●|(?<!\S)-\s", str(text or ""))
    text = " ".join(_plain(line) for line in lines if not NOT_ENTRY.search(line))
    adult = re.search(r"(?:어른|성인|대인|일반)[^\d원]{0,12}([\d,]{3,}\s*원)", text)
    amounts = _amounts(adult[1]) if adult else _amounts(text)
    if amounts:
        return amounts[0]
    return 0 if "무료" in text else None


def _number(value) -> int:
    digits = re.sub(r"\D", "", str(value or ""))
    return int(digits) if digits else 0


def _short(text, limit: int) -> str:
    text = " ".join(_plain(text).split())
    return text if len(text) <= limit else text[:limit].rsplit(" ", 1)[0] + "…"


def _class(row: dict) -> str:
    return row.get("lclsSystm3") or row.get("cat3") or ""


def _by_class(table: dict, code: str, default=None):
    return next((table[k] for k in sorted(table, key=len, reverse=True) if code.startswith(k)), default)


def _domain(row: dict) -> str:
    """체험과 레포츠는 관광지 유형으로 올라와 있어도 체험으로 본다."""
    domain = DOMAIN_OF[str(row["contenttypeid"])]
    return "activities" if domain == "attractions" and _class(row).startswith(("EX", "LS")) else domain


def _usable(row: dict) -> bool:
    """우리가 쓰는 유형인지. 매장과 쇼핑몰은 빼고 전통시장만 관광지로 본다."""
    kind = str(row.get("contenttypeid"))
    return kind in DOMAIN_OF and (kind != str(SHOPS) or _class(row).startswith(MARKET))


def _named(name: str, city: str, center: dict | None) -> dict | None:
    """이름으로 찾은 한 곳. 여행지 가까이에 있고 이름이 똑같은 곳이 먼저다."""
    def rank(row):
        near = not center or row.get("mapx") and tools.distance_km({"lat": float(row["mapy"]), "lon": float(row["mapx"])}, center) <= RADIUS_M / 1000
        title = _plain(row["title"]).replace(" ", "")
        return not near, name.replace(" ", "") not in (title, title.removeprefix(city))
    return min((r for r in _tour("searchKeyword2", keyword=name, numOfRows=20) if tools.is_named(_plain(r["title"]), name) and _usable(r)), key=rank, default=None)


def locate(name: str, city: str, center: dict) -> dict:
    """말한 이름이 장소인지 동네인지 자료로 알아본다. {place: 똑같은 이름의 장소가 있는가, starts: 그 이름으로 시작하는 볼거리가 있는가,
    area: 그 이름이 든 가게와 숙소가 모인 곳의 위치}"""
    word, near = name.replace(" ", ""), []
    for r in _tour("searchKeyword2", keyword=name, numOfRows=100):
        if r.get("mapx"):
            at = {"lat": float(r["mapy"]), "lon": float(r["mapx"])}
            title = _plain(r["title"]).replace(" ", "")
            if word in title and tools.distance_km(at, center) <= RADIUS_M / 1000:
                near.append((r, title, at))
    area = {k: round(median(at[k] for _, _, at in near), 5) for k in ("lat", "lon")} if near else None
    around = [r for r, _, at in near if tools.distance_km(at, area) <= tools.AREA_KM]
    shops = sum(str(r.get("contenttypeid")) in ("32", "38", "39") for r in around)
    return {"place": any(_usable(r) and word in (t, t.removeprefix(city)) for r, t, _ in near),
            "starts": any(_usable(r) and t.removeprefix(city).startswith(word) and _domain(r) in tools.SIGHTS for r, t, _ in near),
            "area": area if shops >= 3 and len(around) >= 0.6 * len(near) else None}


def _core(wish: str) -> str:
    """'패러글라이딩 체험'은 '패러글라이딩'으로 찾는다."""
    return re.sub(r"\s+체험$", "", wish.strip())


def _fits(wishes, said: str) -> list[str]:
    return [w for w in wishes if _core(w).replace(" ", "") in said.replace(" ", "")]


def _homepage(text) -> str | None:
    found = re.search(r"""https?://[^\s"'<>]+""", str(text or ""))
    return found[0] if found else None


# ---------- 관광공사 ----------
def _detail(row: dict, domain: str, city: str = "", wishes=()) -> dict:
    """목록의 한 곳을 조사 결과와 같은 모양으로 바꾼다. 모르는 값은 None으로 둔다."""
    kind = int(row["contenttypeid"])
    ids = {"contentId": row["contentid"], "contentTypeId": kind}
    code, name = _class(row), _plain(row["title"]).strip()
    stars, rooms = None, []
    if domain == "hotels":
        stars = open_data.stars(city, name)
        rooms = [r for r in _tour("detailInfo2", **ids, numOfRows=50) if _number(r.get("roomoffseasonminfee1"))]
    # 요금도 성급도 모르는 숙소는 쓸 일이 드물어 소개까지 부르지 않는다
    common = (_tour("detailCommon2", contentId=row["contentid"]) or [{}])[0] if domain != "hotels" or rooms or stars else {}
    place = {"name": name, "domain": domain, "lat": float(row["mapy"]), "lon": float(row["mapx"]),
             "location_estimated": False, "price_krw": None, "weekend_price_krw": None, "capacity": None,
             "duration_min": STAY_MIN[kind], "open": None, "close": None, "breaks": [], "closed_weekdays": [],
             "tags": _by_class(CLASS_TAGS, code, []), "matches": [], "permanently_closed": False, "source_url": TOUR_PAGE,
             "content_id": str(row["contentid"]), "address": row.get("addr1") or "", "image": re.sub(r"^http:", "https:", row.get("firstimage") or "") or None, "homepage": _homepage(common.get("homepage")), "summary": _short(common.get("overview"), 160)}
    said = f'{name} {place["summary"]}'
    if domain == "hotels":
        if rooms:
            room = min(rooms, key=lambda r: _number(r["roomoffseasonminfee1"]))
            place.update(price_krw=_number(room["roomoffseasonminfee1"]), capacity=_number(room.get("roombasecount")) or 2,
                         weekend_price_krw=_number(room.get("roomoffseasonminfee2")) or None)
        place.update(stay_kind=_by_class(CLASS_STAY, code), stars=stars)
        place["matches"] = _fits(wishes, said)
        return place
    intro = (_tour("detailIntro2", **ids) or [{}])[0]
    place["open"], place["close"], place["breaks"] = read_hours(intro.get(HOURS[kind]))
    place["closed_weekdays"] = read_closed(intro.get(REST[kind]))
    if domain == "restaurants":
        place["menu"] = _short(f'{intro.get("firstmenu") or ""} / {intro.get("treatmenu") or ""}'.strip(" /"), 120)
        prices = _amounts(place["menu"]) or [m["price_krw"] for m in open_data.menu(city, name)]
        place["price_krw"] = round(median(prices)) if prices else None
        place["matches"] = _fits(wishes, f'{said} {place["menu"]}')
        return place
    place["matches"] = _fits(wishes, said)
    if kind == SHOPS:  # 시장은 입장료가 없다
        place["price_krw"] = 0
        return place
    place["price_krw"] = read_fee(intro.get(FEE.get(kind, "")))
    if place["price_krw"] is None:
        rows = _tour("detailInfo2", **ids, numOfRows=50)
        place["price_krw"] = read_fee("\n".join(str(r.get("infotext")) for r in rows
                                               if re.search(FEE_NAMES, _plain(r.get("infoname")))))
    return place


def _listed(city: str, center: dict | None, job: dict) -> list[dict]:
    if job["domain"] == "must_visit":
        rows = [_named(name, city, center) for name in job["names"]]
        return [r for r in rows if r]
    wished, rows = [], []
    for wish in job.get("wishes", []):  # 전국에서 이름으로 찾은 뒤 이 지역 것만 남긴다
        for kind in TYPES["restaurants"] if job["domain"] == "restaurants" else TYPES["activities"] + TYPES["attractions"]:
            near = [r for r in _tour("searchKeyword2", keyword=_core(wish), contentTypeId=kind, numOfRows=100) if center and r.get("mapx") and _usable(r)
                    and tools.distance_km({"lat": float(r["mapy"]), "lon": float(r["mapx"])}, center) <= RADIUS_M / 1000]
            wished += near[:3]
    for area in job.get("areas", []):  # 가고 싶다고 한 동네 안의 관광지와 체험. 먼저 등록된 대표적인 곳부터
        near = []
        for kind in (12, 14, 28):
            near += _tour("searchKeyword2", keyword=area["name"], contentTypeId=kind, numOfRows=100) if area.get("lat") is None else \
                _tour("locationBasedList2", mapX=area["lon"], mapY=area["lat"], radius=round(tools.AREA_KM * 1000), arrange="E", contentTypeId=kind, numOfRows=100)
        near = [r for r in near if r.get("mapx") and _usable(r)]
        wished += sorted(near, key=lambda r: (not r.get("firstimage"), int(re.sub(r"\D", "", r["contentid"]) or 0)))[:AREA_SEEN]
    # 체험은 관광지 유형에도 올라와 있다
    for kind in TYPES[job["domain"]] + ((12, 14) if job["domain"] == "activities" else ()):
        only = {"lclsSystm1": MARKET[:2], "lclsSystm2": MARKET} if kind == SHOPS else {}
        if center:
            rows += _tour("locationBasedList2", mapX=center["lon"], mapY=center["lat"], radius=RADIUS_M,
                          arrange="E", contentTypeId=kind, numOfRows=LISTED, **only)
        else:
            rows += _tour("searchKeyword2", keyword=city, contentTypeId=kind, numOfRows=LISTED, **only)
    rows = [r for r in rows if _usable(r) and _domain(r) == job["domain"] and not _class(r).startswith(NOT_A_MEAL)]
    have = [n.replace(" ", "") for n in [*job["exclude"], *job.get("skip", [])]]
    rows = [r for r in rows if _plain(r["title"]).replace(" ", "") not in have]
    # 하나씩 상세를 불러야 하므로 필요한 만큼만 본다. 관광공사 번호는 먼저 등록된 대표적인 곳일수록 작다. 같은 종류가 몰리지 않게 둘씩만 앞에 둔다
    rows.sort(key=lambda r: int(re.sub(r"\D", "", r["contentid"]) or 0))
    seen, order = {}, {}
    for r in rows:
        code = _class(r)
        seen[code] = seen.get(code, 0) + 1
        order[r["contentid"]] = seen[code] > 2 and job["domain"] in tools.SIGHTS
    rated = {r["contentid"] for r in rows if job["domain"] == "hotels" and open_data.stars(city, _plain(r["title"]))}
    rows.sort(key=lambda r: (city not in r.get("addr1", city), r["contentid"] not in rated, not r.get("firstimage"), order[r["contentid"]]))
    rows = wished + rows[: HOTELS_SEEN if job["domain"] == "hotels" else job["count"] * (4 if job["domain"] == "activities" else 2)]
    return list({r["contentid"]: r for r in rows if _plain(r["title"]).replace(" ", "") not in have}.values())


def tour_places(city: str, center: dict | None, jobs: list[dict]) -> dict:
    """작업별 {places, sources, error}. 한 영역이 실패해도 나머지는 돌려준다."""
    results = {}
    for job in jobs:
        try:
            rows = [r for r in _listed(city, center, job) if r.get("mapx") and r.get("mapy")]
            failed = []

            def look(row):
                try:
                    return _detail(row, _domain(row), city, job.get("wishes", []))
                except ApiError as exc:  # 한 곳을 못 불러도 나머지는 쓴다
                    failed.append(str(exc))
            with ThreadPoolExecutor(WORKERS) as pool:
                places = [p for p in pool.map(look, rows) if p]
            # 모두 못 불렀을 때만 실패로 알린다
            results[job["domain"]] = {"places": places, "sources": [TOUR_PAGE], "error": failed[0] if failed and not places else ""}
        except (ApiError, KeyError, TypeError, ValueError) as exc:
            reason = str(exc) if isinstance(exc, ApiError) else f"응답 형식이 다름({type(exc).__name__})"
            results[job["domain"]] = {"places": [], "sources": [], "error": reason}
    return results


# ---------- 행정안전부 ----------
def closed_restaurants(city: str, places: list[dict]) -> tuple[list[str], str]:
    """(인허가 기록이 모두 폐업인 식당, 조회 오류). 기록이 없거나 확인하지 못한 곳은 폐업으로 보지 않는다.
    지자체 코드를 보내지 않으면 오류 없이 늘 0건이 온다."""
    errors = []

    def is_closed(place):
        name, codes = place["name"], open_data.local_codes(city, place.get("address", ""))
        if not codes:
            errors.append("지자체를 알 수 없음")
        try:
            rows = [r for code in codes for r in _rows(LICENCE, {"pageNo": 1, "numOfRows": 100, "returnType": "json",
                                                                 "cond[OPN_ATMY_GRP_CD::EQ]": code, "cond[BPLC_NM::LIKE]": name})]
        except (ApiError, TypeError, AttributeError) as exc:
            errors.append(str(exc) if isinstance(exc, ApiError) else "응답 형식이 다름")
            return False
        same = [r for r in rows if re.sub(r"\W", "", str(r.get("BPLC_NM"))) == re.sub(r"\W", "", name)]
        return bool(same) and all(r.get("CLSBIZ_YMD") or "폐업" in str(r.get("SALS_STTS_NM")) for r in same)
    if not has_tour() or not places:
        return [], ""
    with ThreadPoolExecutor(WORKERS) as pool:
        closed = [p["name"] for p, gone in zip(places, pool.map(is_closed, places)) if gone]
    return closed, errors[0] if errors else ""


def drop_closed(city: str, report: dict) -> dict:
    closed, error = closed_restaurants(city, [p for p in report["kept"] if p["domain"] == "restaurants"])
    gone = [p for p in report["kept"] if p["domain"] == "restaurants" and p["name"] in closed]
    return {"kept": [p for p in report["kept"] if p not in gone],
            "dropped": report["dropped"] + [{"name": p["name"], "domain": p["domain"], "reason": "폐업 (행정안전부 인허가)"} for p in gone],
            "note": f"식당 폐업 확인 실패 ({error})" if error else ""}


# ---------- 장소 하나 ----------
def _found(city: str, place: dict) -> dict | None:
    """이름이 같고 1km 안에 있는 관광공사 자료."""
    if place.get("content_id"):
        return next(iter(_tour("detailCommon2", contentId=place["content_id"])), None)
    rows = [r for r in _tour("searchKeyword2", keyword=place["name"], numOfRows=20) if r.get("mapx") and tools.is_named(_plain(r["title"]), place["name"])
            and tools.distance_km({"lat": float(r["mapy"]), "lon": float(r["mapx"])}, place) <= tools.SAME_PLACE_KM]
    return next(iter(_tour("detailCommon2", contentId=rows[0]["contentid"])), None) if rows else None


def again(city: str, place: dict) -> dict | None:
    """이미 아는 한 곳의 지금 값. 검색 결과와 같은 모양이고, 관광공사에서 찾지 못하면 None이다."""
    row = _found(city, place)
    return _detail(row, place["domain"], city) if row else None


def about(city: str, place: dict) -> dict | None:
    """장소 정보 팝업에 쓸 자료. 관광공사에 없는 곳이면 None."""
    row = _found(city, place)
    if not row:
        return None
    ids = {"contentId": row["contentid"], "contentTypeId": int(row["contenttypeid"])}
    intro = (_tour("detailIntro2", **ids) or [{}])[0]
    images = [i["originimgurl"] for i in _tour("detailImage2", contentId=row["contentid"], imageYN="Y", numOfRows=8) if i.get("originimgurl")]
    images = [re.sub(r"^http:", "https:", i) for i in dict.fromkeys([*filter(None, [row.get("firstimage")]), *images])]
    note = _short(next((intro[k] for k in ("usefee", "usefeeleports") if intro.get(k)), ""), 60)
    items = []
    if place["domain"] == "restaurants":
        priced = open_data.menu(city, place["name"])
        names = [_plain(n).strip(" -") for n in re.split(r"\s*/\s*|<br\s*/?>|\n|,\s*(?!\d{3})", f'{intro.get("firstmenu") or ""}/{intro.get("treatmenu") or ""}')]
        items = priced or [{"name": n, "price_krw": None} for n in dict.fromkeys(names) if n]
    elif place["domain"] == "hotels":
        items = [{"name": _plain(r["roomtitle"]).strip(), "price_krw": _number(r.get("roomoffseasonminfee1")) or None}
                 for r in _tour("detailInfo2", **ids, numOfRows=50) if r.get("roomtitle")]
    else:
        rows = [(_plain(r.get("infoname")).strip(), r.get("infotext")) for r in _tour("detailInfo2", **ids, numOfRows=50)]
        note = note or _short(next((t for n, t in rows if re.search(FEE_NAMES, n)), ""), 60)
        items = [{"name": _short(t, 60), "price_krw": None} for k in ("expguide", "expguideleports") if (t := intro.get(k))]
    pages = [{"title": "한국관광공사", "url": TOUR_PAGE, "about": ["address", "summary", "items"]}]
    if home := _homepage(row.get("homepage")):
        pages.append({"title": "공식 홈페이지", "url": home, "about": []})
    return {"address": " ".join(filter(None, [row.get("addr1"), row.get("addr2")])) or None, "summary": _short(row.get("overview"), 260) or None,
            "items": items[:6], "price_note": note or None, "review_summary": None, "pages": pages,
            "photos": [{"image": i, "url": TOUR_PAGE, "title": "한국관광공사"} for i in images[:8]]}


def main(city: str) -> None:
    """키가 되는지, 응답에 필요한 값이 얼마나 들어 있는지 보여 준다. 키는 출력하지 않는다."""
    if has_tour():
        jobs = [{"domain": d, "count": 6, "names": [], "exclude": []} for d in TYPES]
        for domain, result in tour_places(city, tools.city_center(city), jobs).items():
            places = result["places"]
            print(f'[관광공사] {domain}: {result["error"] or str(len(places)) + "곳"}, 운영시간 '
                  f'{sum(bool(p["open"]) for p in places)}곳, 요금 {sum(p["price_krw"] is not None for p in places)}곳')
            for p in places[:3]:
                print("   ", p["name"], p["open"], p["close"], p["closed_weekdays"], p["price_krw"])
        try:
            code = next(iter(open_data.local_codes(city)), "3250000")
            rows = _rows(LICENCE, {"pageNo": 1, "numOfRows": 5, "returnType": "json", "cond[OPN_ATMY_GRP_CD::EQ]": code})
            print(f'[행정안전부] {len(rows)}건', [(r.get("BPLC_NM"), r.get("SALS_STTS_NM")) for r in rows[:3]])
        except ApiError as exc:
            print("[행정안전부] 실패:", exc)
    else:
        print("[관광공사·행정안전부] TOUR_API_KEY가 없습니다")

if __name__ == "__main__":
    import sys

    from .config import load_env
    sys.stdout.reconfigure(encoding="utf-8")
    load_env()
    main(sys.argv[1] if len(sys.argv) > 1 else "부산")
