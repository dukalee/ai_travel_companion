"""저장소에 넣어 둔 공공 파일. 출처와 기준일은 data/open/SOURCES.md에 있다."""
import csv
import re
from functools import cache
from statistics import median, quantiles

from .config import DATA_DIR

KIND = {"chinese": "중식", "japanese": "일식", "western": "양식"}  # 나머지는 한식으로 본다
MIN_PRICES = 4  # 이보다 적으면 시도, 전국으로 넓혀 센다


@cache
def _rows(name: str) -> list[dict]:
    with open(DATA_DIR / "open" / name, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def _key(name: str) -> str:
    return re.sub(r"주식회사|㈜|\(주\)|\([^)]*\)|\W", "", name).lower()


def _won(text: str) -> int:
    return int(re.sub(r"\D", "", text) or 0)


def _near(row: dict, city: str) -> bool:
    return city in row["시군"] or city in row["시도"]


def menu(city: str, name: str) -> list[dict]:
    """착한가격업소에 있는 식당이면 메뉴와 가격."""
    key = _key(name)
    for row in _rows("goodprice.csv"):
        if key and _key(row["업소명"]) == key and _near(row, city):
            return [{"name": row[f"메뉴{n}"], "price_krw": _won(row[f"가격{n}"])} for n in range(1, 5) if row[f"메뉴{n}"] and _won(row[f"가격{n}"])]
    return []


def meal_price(city: str, tags=()) -> int:
    """가격을 모르는 식당의 어림값. 착한가격업소는 싼 곳이 모인 자료라 중간이 아니라 위쪽 4분의 1 지점을 쓴다."""
    kind = next((KIND[t] for t in tags if t in KIND), "한식")
    rows = [r for r in _rows("goodprice.csv") if r["업종"] == kind and _won(r["가격1"])]
    for some in ([r for r in rows if _near(r, city)], rows):
        if len(some) >= MIN_PRICES:
            return round(quantiles([_won(r["가격1"]) for r in some], n=4)[2] / 100) * 100
    return 10000


def stars(city: str, name: str, address: str = "") -> int | None:
    """호텔업 등급. 이름이 같고 주소의 시·군이 맞아야 한다."""
    key = _key(name)
    for row in _rows("hotel_ratings.csv"):
        other = _key(row["호텔명"])
        same = key == other or (min(len(key), len(other)) >= 4 and (key in other or other in key))
        if key and same and city in row["주소"] and row["결정 등급"][:1].isdigit():
            return int(row["결정 등급"][0])
    return None


def region(city: str, lat: float | None = None) -> str | None:
    """fares.csv의 시도 이름. 모르면 None."""
    if city == "광주" and (lat or 0) < 36:  # 경기 광주시가 아니라 광주광역시였던 곳
        return "전남광주(광주)"
    found = {r["region"]: r["name"] for r in _rows("local_codes.csv") if r["name"][:-1] == city or r["name"] == city or r["region"].startswith(city)}
    if len(found) != 1:
        return None
    (name, _), = found.items()
    if name.startswith("전남광주"):
        return "전남광주(전남)"
    return name[0] + name[2] if name[:2] in ("경상", "충청", "전라") else name[:2]


def fares(city: str, lat: float | None = None) -> dict:
    """그 지역의 어른 카드 기본요금 {subway, bus, taxi}. 지역을 모르면 전국 중간값."""
    rows = _rows("fares.csv")
    row = next((r for r in rows if r["region"] == region(city, lat)), {})
    return {k: int(row.get(k) or median(int(r[k]) for r in rows if r[k])) for k in ("subway", "bus", "taxi")}


def local_codes(city: str, address: str = "") -> list[str]:
    """행정안전부 인허가 조회에 넣을 지자체 코드. 주소에 시·군·구가 있으면 그곳, 없으면 도시 이름으로 찾는다."""
    rows, words = _rows("local_codes.csv"), address.split()
    found = [r for r in rows if r["name"] and r["name"] in words]
    if len(found) > 1:  # 중구, 고성군처럼 여러 곳에 있는 이름은 시도까지 본다. 광주와 전남은 통합특별시가 됐다
        found = [r for r in found if r["region"][:2] == words[0][:2] or (words[0].startswith(("광주", "전라남도")) and r["region"].startswith("전남광주"))]
    found = found or [r for r in rows if r["name"][:-1] == city or r["region"].startswith(city)]
    return [r["code"] for r in found] if len(found) <= 3 else []  # 구가 많은 광역시는 주소 없이는 고를 수 없다
