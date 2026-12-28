"""무료 API. 웹 검색보다 먼저 쓴다. 키가 없거나 실패하면 건너뛰고 웹 검색이 이어받는다.

TOUR_API_KEY        공공데이터포털 일반 인증키. 관광공사(장소)와 행정안전부(식당 폐업 여부)에 함께 쓴다
KAKAO_REST_API_KEY  카카오 로컬. 결과를 저장하면 안 되므로 이번 요청의 State에만 둔다

키를 넣은 뒤 확인: python -m travel_harness.public_api 부산
"""
import json
import os
import re
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from statistics import median
from urllib.parse import unquote, urlencode

from . import tools

TOUR = "https://apis.data.go.kr/B551011/KorService2"
TOUR_PAGE = "https://www.data.go.kr/data/15101578/openapi.do"  # 장소의 출처로 남긴다
LICENCE = "https://apis.data.go.kr/1741000/general_restaurants_v2/info_v2"
KAKAO = "https://dapi.kakao.com/v2/local/search/keyword.json"
TYPES = {"attractions": (12, 14), "restaurants": (39,), "hotels": (32,), "activities": (28,)}
DOMAIN_OF = {str(t): d for d, types in TYPES.items() for t in types}
STAY_MIN = {12: 90, 14: 90, 28: 120, 32: 0, 39: 60}  # API에 없는 값. 유형별로 정한 체류 시간
HOURS = {12: "usetime", 14: "usetimeculture", 28: "usetimeleports", 39: "opentimefood"}
REST = {12: "restdate", 14: "restdateculture", 28: "restdateleports", 39: "restdatefood"}
FEE = {14: "usefee", 28: "usefeeleports"}
RADIUS_M = 20000
WORKERS = 8


class ApiError(Exception):
    """메시지에 주소나 키를 넣지 않는다."""


def has_tour() -> bool:
    return bool(os.environ.get("TOUR_API_KEY"))


def has_kakao() -> bool:
    return bool(os.environ.get("KAKAO_REST_API_KEY"))


def _get(url: str, params: dict, headers: dict | None = None) -> dict:
    request = urllib.request.Request(f"{url}?{urlencode(params)}", headers=headers or {})
    try:
        with urllib.request.urlopen(request, timeout=8) as response:
            body = response.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        raise ApiError(f"HTTP {exc.code}") from None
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


def read_fee(text) -> int | None:
    """어른 요금. '무료'만 있으면 0, 읽지 못하면 None."""
    text = _plain(text)
    adult = re.search(r"(?:어른|성인|대인|일반)[^\d원]{0,12}([\d,]{3,}\s*원)", text)
    amounts = _amounts(adult[1]) if adult else _amounts(text)
    if amounts:
        return amounts[0]
    return 0 if "무료" in text else None


def _number(value) -> int:
    digits = re.sub(r"\D", "", str(value or ""))
    return int(digits) if digits else 0


# ---------- 관광공사 ----------
def _detail(row: dict, domain: str) -> dict:
    """목록의 한 곳을 조사 결과와 같은 모양으로 바꾼다. 모르는 값은 None으로 둔다."""
    kind = int(row["contenttypeid"])
    ids = {"contentId": row["contentid"], "contentTypeId": kind}
    intro = (_tour("detailIntro2", **ids) or [{}])[0]
    place = {"name": _plain(row["title"]).strip(), "domain": domain, "lat": float(row["mapy"]), "lon": float(row["mapx"]),
             "location_estimated": False, "price_krw": None, "weekend_price_krw": None, "capacity": None,
             "duration_min": STAY_MIN[kind], "open": None, "close": None, "breaks": [], "closed_weekdays": [],
             "tags": [], "matches": [], "permanently_closed": False, "source_url": TOUR_PAGE}
    if domain == "hotels":
        rooms = [r for r in _tour("detailInfo2", **ids, numOfRows=50) if _number(r.get("roomoffseasonminfee1"))]
        if rooms:
            room = min(rooms, key=lambda r: _number(r["roomoffseasonminfee1"]))
            place.update(price_krw=_number(room["roomoffseasonminfee1"]), capacity=_number(room.get("roombasecount")) or 2,
                         weekend_price_krw=_number(room.get("roomoffseasonminfee2")) or None)
        return place
    place["open"], place["close"], place["breaks"] = read_hours(intro.get(HOURS[kind]))
    place["closed_weekdays"] = read_closed(intro.get(REST[kind]))
    if domain == "restaurants":
        prices = _amounts(f'{intro.get("firstmenu", "")} {intro.get("treatmenu", "")}')
        place["price_krw"] = round(median(prices)) if prices else None
        return place
    place["price_krw"] = read_fee(intro.get(FEE.get(kind, "")))
    if place["price_krw"] is None:
        rows = _tour("detailInfo2", **ids, numOfRows=50)
        place["price_krw"] = read_fee(" ".join(_plain(r.get("infotext")) for r in rows
                                               if re.search(r"입\s*장\s*료|관람료|이용\s*(?:요금|료)|체험료", _plain(r.get("infoname")))))
    return place


def _listed(city: str, center: dict | None, job: dict) -> list[dict]:
    if job["domain"] == "must_visit":
        rows = [next((r for r in _tour("searchKeyword2", keyword=name, numOfRows=20)
                      if tools.is_named(_plain(r["title"]), name) and str(r.get("contenttypeid")) in DOMAIN_OF), None)
                for name in job["names"]]
        return [r for r in rows if r]
    wished, rows = [], []
    for wish in job.get("wishes", []):  # 전국에서 이름으로 찾은 뒤 이 지역 것만 남긴다
        for kind in TYPES["restaurants"] if job["domain"] == "restaurants" else TYPES["activities"] + TYPES["attractions"]:
            near = [r for r in _tour("searchKeyword2", keyword=wish, contentTypeId=kind, numOfRows=100) if center and r.get("mapx")
                    and tools.distance_km({"lat": float(r["mapy"]), "lon": float(r["mapx"])}, center) <= RADIUS_M / 1000]
            wished += near[:3]
    for kind in TYPES[job["domain"]]:
        if center:
            rows += _tour("locationBasedList2", mapX=center["lon"], mapY=center["lat"], radius=RADIUS_M,
                          arrange="E", contentTypeId=kind, numOfRows=100)
        else:
            rows += _tour("searchKeyword2", keyword=city, contentTypeId=kind, numOfRows=100)
    have = [n.replace(" ", "") for n in job["exclude"]]
    rows = [r for r in rows if _plain(r["title"]).replace(" ", "") not in have]
    # 하나씩 상세를 불러야 하므로 대표 사진이 있는 곳부터, 필요한 수의 두 배까지만 본다
    rows = wished + sorted(rows, key=lambda r: not r.get("firstimage"))[: job["count"] * 2]
    return list({r["contentid"]: r for r in rows if _plain(r["title"]).replace(" ", "") not in have}.values())


def tour_places(city: str, center: dict | None, jobs: list[dict]) -> dict:
    """작업별 {places, sources, error}. 한 영역이 실패해도 나머지는 돌려준다."""
    results = {}
    for job in jobs:
        try:
            rows = [r for r in _listed(city, center, job) if r.get("mapx") and r.get("mapy")]
            with ThreadPoolExecutor(WORKERS) as pool:
                places = list(pool.map(lambda r: _detail(r, DOMAIN_OF[str(r["contenttypeid"])]), rows))
            results[job["domain"]] = {"places": places, "sources": [TOUR_PAGE], "error": ""}
        except (ApiError, KeyError, TypeError, ValueError) as exc:
            reason = str(exc) if isinstance(exc, ApiError) else f"응답 형식이 다름({type(exc).__name__})"
            results[job["domain"]] = {"places": [], "sources": [], "error": reason}
    return results


# ---------- 행정안전부 ----------
def closed_restaurants(city: str, names: list[str]) -> tuple[list[str], str]:
    """(인허가 기록이 모두 폐업인 식당, 조회 오류). 기록이 없거나 확인하지 못한 곳은 폐업으로 보지 않는다."""
    errors = []

    def is_closed(name):
        try:
            rows = _rows(LICENCE, {"pageNo": 1, "numOfRows": 100, "returnType": "json",
                                   "cond[BPLC_NM::LIKE]": name, "cond[ROAD_NM_ADDR::LIKE]": city})
        except (ApiError, TypeError, AttributeError) as exc:
            errors.append(str(exc) if isinstance(exc, ApiError) else "응답 형식이 다름")
            return False
        same = [r for r in rows if re.sub(r"\W", "", str(r.get("BPLC_NM"))) == re.sub(r"\W", "", name)]
        return bool(same) and all(r.get("CLSBIZ_YMD") or "폐업" in str(r.get("SALS_STTS_NM")) for r in same)
    if not has_tour() or not names:
        return [], ""
    with ThreadPoolExecutor(WORKERS) as pool:
        closed = [name for name, gone in zip(names, pool.map(is_closed, names)) if gone]
    return closed, errors[0] if errors else ""


def drop_closed(city: str, report: dict) -> dict:
    closed, error = closed_restaurants(city, [p["name"] for p in report["kept"] if p["domain"] == "restaurants"])
    gone = [p for p in report["kept"] if p["domain"] == "restaurants" and p["name"] in closed]
    return {"kept": [p for p in report["kept"] if p not in gone],
            "dropped": report["dropped"] + [{"name": p["name"], "domain": p["domain"], "reason": "폐업 (행정안전부 인허가)"} for p in gone],
            "note": f"식당 폐업 확인 실패 ({error})" if error else ""}


# ---------- 카카오 ----------
def exact_locations(city: str, places: list[dict]) -> list[dict]:
    """주소로 추정한 위치를 카카오의 실제 위치로 바꾼다. 카카오 정책에 따라 파일에는 저장하지 않는다."""
    def look_up(place):
        if not place.get("location_estimated"):
            return place
        try:
            found = _get(KAKAO, {"query": f'{city} {place["name"]}', "size": 5},
                         {"Authorization": f'KakaoAK {os.environ["KAKAO_REST_API_KEY"]}'})["documents"]
            for doc in found:
                at = {"lat": float(doc["y"]), "lon": float(doc["x"])}
                if tools.is_named(doc["place_name"], place["name"]) and tools.distance_km(at, place) <= tools.MAX_KM_FROM_CENTER:
                    return {**place, **at, "location_estimated": False}
        except (ApiError, KeyError, TypeError, ValueError):
            pass
        return place
    if not has_kakao():
        return places
    with ThreadPoolExecutor(WORKERS) as pool:
        return list(pool.map(look_up, places))


def main(city: str) -> None:
    """키가 되는지, 응답에 필요한 값이 얼마나 들어 있는지 보여 준다. 키는 출력하지 않는다."""
    if has_tour():
        jobs = [{"domain": d, "count": 4, "names": [], "exclude": []} for d in TYPES]
        for domain, result in tour_places(city, tools.city_center(city), jobs).items():
            places = result["places"]
            print(f'[관광공사] {domain}: {result["error"] or str(len(places)) + "곳"}, 운영시간 '
                  f'{sum(bool(p["open"]) for p in places)}곳, 요금 {sum(p["price_krw"] is not None for p in places)}곳')
            for p in places[:3]:
                print("   ", p["name"], p["open"], p["close"], p["closed_weekdays"], p["price_krw"])
        try:
            rows = _rows(LICENCE, {"pageNo": 1, "numOfRows": 5, "returnType": "json", "cond[ROAD_NM_ADDR::LIKE]": city})
            print(f'[행정안전부] {len(rows)}건', [(r.get("BPLC_NM"), r.get("SALS_STTS_NM")) for r in rows[:3]])
        except ApiError as exc:
            print("[행정안전부] 실패:", exc)
    else:
        print("[관광공사·행정안전부] TOUR_API_KEY가 없습니다")
    if has_kakao():
        try:
            docs = _get(KAKAO, {"query": f"{city} 시청", "size": 1}, {"Authorization": f'KakaoAK {os.environ["KAKAO_REST_API_KEY"]}'})
            print("[카카오]", [d["place_name"] for d in docs["documents"]])
        except ApiError as exc:
            print("[카카오] 실패:", exc)
    else:
        print("[카카오] KAKAO_REST_API_KEY가 없습니다")


if __name__ == "__main__":
    import sys

    from .config import load_env
    sys.stdout.reconfigure(encoding="utf-8")
    load_env()
    main(sys.argv[1] if len(sys.argv) > 1 else "부산")
