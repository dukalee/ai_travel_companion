"""거리, 이동 시간, 교통비와 전체 비용 계산. 모두 결정론적 코드다."""
import math
from datetime import date

from . import roads
from .store import FICTIONAL

CAR_SEATS = 5
WALK_KM = 1  # 이보다 가까우면 걷는다
LOCAL_KM = 20  # 출발지에서 이보다 가까우면 시내 이동으로 계산한다
MAX_TRANSFER_KM = 600  # 이보다 멀면 직선거리로 어림할 수 없어 왕복 이동을 계산하지 않는다


def distance_km(a: dict, b: dict) -> float:
    lat1, lon1, lat2, lon2 = map(math.radians, (a["lat"], a["lon"], b["lat"], b["lon"]))
    h = (math.sin((lat2 - lat1) / 2) ** 2
         + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2)
    return 6371 * 2 * math.asin(math.sqrt(h))


def by_car(constraints: dict) -> bool:
    return constraints.get("transport") == "car"


def cars(constraints: dict) -> int:
    return math.ceil(constraints["party_size"] / CAR_SEATS)


def _move(km: float, car: bool, road: tuple[float, float] | None = None) -> tuple[int, int]:
    """시내 이동 (분, 비용). 비용은 대중교통이면 1인, 차면 한 대 값이다. 1km 이하는 걷는다.
    km는 직선거리이고, 도로 (km, 분)을 알면 그것으로 계산한다."""
    if km <= WALK_KM:
        return math.ceil(km * 15), 0
    if road and car:  # 도로에서 걸리는 시간에 세우는 5분을 더한다. 기름값은 1km마다 130원
        return math.ceil(5 + road[1]), round(road[0] * 1.3) * 100
    if road:
        return math.ceil(10 + road[0] * 2.2), 1500
    if car:  # 세우는 데 5분, 1km마다 2.2분과 기름값 180원
        return math.ceil(5 + km * 2.2), round(km * 1.8) * 100
    return math.ceil(10 + km * 3), 1500


def travel(a: dict, b: dict, car: bool = False) -> tuple[int, int]:
    return _move(distance_km(a, b), car, roads.between(a, b))


def transfer_by(name: str, km: float, transport: str | None, road: tuple[float, float] | None = None) -> dict:
    """직선으로 km 떨어진 곳까지 편도 {name, minutes, fare, km, road}. 도로 (km, 분)을 알면 그것으로 어림한다. fare는 대중교통이면 1인, 차면 한 대 값이다."""
    car = transport == "car"
    if km <= LOCAL_KM:
        minutes, fare = _move(km, car, road)
    elif road and car:  # 도로에서 걸리는 시간에 타고 내리는 20분, 1km마다 기름값·통행료 200원
        minutes, fare = math.ceil(20 + road[1]), round(road[0] * 2) * 100
    elif road:
        minutes, fare = math.ceil(60 + road[0] * 0.46), round(road[0] * 1.3) * 100
    elif car:  # 타고 내리는 20분에, 1km마다 1분과 기름값·통행료 260원
        minutes, fare = math.ceil(20 + km), round(km * 2.6) * 100
    else:  # 역까지 가고 기다리는 1시간에, 1km마다 0.6분과 170원
        minutes, fare = math.ceil(60 + km * 0.6), round(km * 1.7) * 100
    return {"name": name, "minutes": minutes, "fare": fare, "km": round(km, 1), "road": road and [round(n, 1) for n in road]}


def reachable(city: str, origin: dict | None, center: dict | None) -> bool:
    """오가는 이동을 계산할 수 있는지. 위치를 모르거나 너무 멀면 계산하지 않는다."""
    return bool(origin and center) and city not in FICTIONAL and distance_km(origin, center) <= MAX_TRANSFER_KM


def transfer(city: str, origin: dict | None, center: dict | None, transport: str | None = None) -> dict | None:
    """출발지에서 여행지까지 오가는 이동. 계산할 수 없으면 None."""
    if not reachable(city, origin, center):
        return None
    return transfer_by(origin.get("name", "내 위치"), distance_km(origin, center), transport, roads.between(origin, center))


def transfer_cost(constraints: dict) -> int:
    """일행 전체의 왕복 교통비."""
    way = constraints.get("transfer")
    return way["fare"] * 2 * (cars(constraints) if by_car(constraints) else constraints["party_size"]) if way else 0


def night_cost(hotel: dict, day: str, party: int) -> int:
    """일행 전체의 하룻밤 값. 금요일과 토요일은 주말 요금이다."""
    weekend = date.fromisoformat(day).weekday() in (4, 5)
    return hotel["weekend_price_krw" if weekend else "price_krw"] * math.ceil(party / hotel["capacity"])


def sum_cost(items: list[dict]) -> int:
    """여행지에서 쓰는 돈."""
    return sum(i["cost"] + i["travel_cost"] for i in items)


def trip_cost(items: list[dict], constraints: dict) -> int:
    """여행 전체 비용. 여행지에서 쓰는 돈에 왕복 교통비를 더한다."""
    return sum_cost(items) + transfer_cost(constraints)
