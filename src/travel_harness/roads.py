"""도로 길찾기. FOSSGIS가 운영하는 OSRM 서버를 쓴다(무료, 키 없음). 실패하면 직선거리로 어림한 값을 그대로 쓴다.

이용 조건 (https://www.fossgis.de/arbeitsgruppen/osm-server/nutzungsbedingungen/): 앱을 알리는 User-Agent, OpenStreetMap 출처와
오류 신고 링크 표시, 1초에 1번 이하, 앱 전체에서 1분에 평균 10번 이하. 웹에 공개하거나 많이 쓰려면 OSRM을 직접 띄우고 ROAD_SERVER를 바꾼다.
보내는 것은 좌표뿐이고 서버 기록에 남는다. 교통 체증은 반영하지 않는다.
"""
import http.client
import json
import threading
import time
from urllib.parse import urlsplit

from .config import ROAD_SERVER

MAX_POINTS = 90  # 한 번에 물을 수 있는 곳(서버 한도 100)
MAX_KNOWN = 300_000
TIMEOUT = 12  # 초. 서버가 표 요청(/table)은 10초에 한 번씩만 받아, 잇달아 부르면 그만큼 기다린다
_known: dict = {}  # {(좌표, 좌표): (km, 분)}. 방향마다 다르다. 메모리에만 둔다
_asked: set = set()  # 이미 물어본 묶음. 답이 비어 있어도 되풀이해 묻지 않는다
_turn, _last, _line_open = threading.Lock(), [0.0], []  # _line_open: 열어 둔 연결 하나


class RoadError(Exception):
    pass


def _fetch(path: str) -> dict:
    """연결 하나를 계속 쓴다."""
    server = urlsplit(ROAD_SERVER)
    if not _line_open:
        kind = http.client.HTTPSConnection if server.scheme == "https" else http.client.HTTPConnection
        _line_open.append(kind(server.netloc, timeout=TIMEOUT))
    _line_open[0].request("GET", server.path + path, headers={"User-Agent": "travel-planner/1.0"})
    response = _line_open[0].getresponse()
    body = response.read()
    if response.status != 200:
        raise RoadError(f"HTTP {response.status}")
    return json.loads(body)


def _get(path: str) -> dict:
    with _turn:  # 한 번에 하나씩, 1초 간격으로
        reused = bool(_line_open)
        for again in (reused, False):  # 쉬는 동안 서버가 끊은 연결이면 새로 이어 한 번만 더 한다
            time.sleep(max(0, _last[0] + 1 - time.monotonic()))
            try:
                return _fetch(path)
            except RoadError:
                raise
            except (OSError, http.client.HTTPException, ValueError) as exc:
                if _line_open:
                    _line_open.pop().close()
                if not again or isinstance(exc, TimeoutError):
                    raise RoadError(type(exc).__name__) from None
            finally:
                _last[0] = time.monotonic()


def _key(p: dict) -> tuple[float, float]:
    return round(p["lat"], 5), round(p["lon"], 5)


def _line(keys) -> str:
    return ";".join(f"{lon},{lat}" for lat, lon in keys)


def learn(points: list[dict]) -> str:
    """서로 오가는 도로 거리와 시간을 한 번에 알아 둔다. 앞에 있는 곳부터 MAX_POINTS개까지."""
    keys = list(dict.fromkeys(_key(p) for p in points))[:MAX_POINTS]
    group = frozenset(keys)
    if len(keys) < 2 or group in _asked or all((a, b) in _known for a in keys for b in keys if a != b):
        return "이미 아는 길"
    try:
        if len(keys) == 2:  # 두 곳이면 기다릴 일이 없는 경로 요청으로 갔다가 돌아온다
            a, b = keys
            go, back = _get(f"/route/v1/driving/{_line([a, b, a])}?overview=false&continue_straight=false")["routes"][0]["legs"]
            found = {"distances": [[0, go["distance"]], [back["distance"], 0]], "durations": [[0, go["duration"]], [back["duration"], 0]]}
        else:
            found = _get(f"/table/v1/driving/{_line(keys)}?annotations=duration,distance")
        rows = [(a, b, found["distances"][i][j], found["durations"][i][j])
                for i, a in enumerate(keys) for j, b in enumerate(keys) if i != j]
    except (RoadError, KeyError, IndexError, TypeError, ValueError) as exc:
        return f"길찾기 실패({exc if isinstance(exc, RoadError) else '알 수 없는 답'}). 직선거리로 어림"
    if len(_known) > MAX_KNOWN:
        _known.clear()
        _asked.clear()
    _asked.add(group)
    _known.update({(a, b): (m / 1000, s / 60) for a, b, m, s in rows if m is not None and s is not None})
    return f"{len(keys)}곳 사이의 도로 거리와 시간"


def between(a: dict, b: dict) -> tuple[float, float] | None:
    """(도로 km, 막히지 않을 때 차로 가는 분). 모르면 None."""
    return _known.get((_key(a), _key(b)))


def _thin(line: list, tolerance: float) -> list:
    """모양을 거의 바꾸지 않는 점을 뺀다(Douglas-Peucker). 화면에 보낼 양을 줄인다."""
    keep, stack = {0, len(line) - 1}, [(0, len(line) - 1)]
    while stack:
        first, last = stack.pop()
        (ax, ay), (bx, by) = line[first], line[last]
        dx, dy = bx - ax, by - ay
        size, far, at = dx * dx + dy * dy, tolerance ** 2, None
        for i in range(first + 1, last):
            x, y = line[i]
            t = max(0, min(1, ((x - ax) * dx + (y - ay) * dy) / size)) if size else 0
            gap = (x - ax - t * dx) ** 2 + (y - ay - t * dy) ** 2
            if gap > far:
                far, at = gap, i
        if at is not None:
            keep.add(at)
            stack += [(first, at), (at, last)]
    return [line[i] for i in sorted(keep)]


def paths(points: list[dict]) -> list[dict]:
    """차례로 지나는 길의 모양. 구간마다 {km, line: [[경도, 위도], ...]}. 찾지 못하면 빈 목록."""
    if not 2 <= len(points) <= MAX_POINTS:
        return []
    try:
        found = _get(f"/route/v1/driving/{_line(map(_key, points))}"
                     "?overview=false&steps=true&geometries=geojson&continue_straight=false")
        legs = []
        for leg in found["routes"][0]["legs"]:
            line = [xy for step in leg["steps"] for xy in step["geometry"]["coordinates"]]
            km = leg["distance"] / 1000
            legs.append({"km": round(km, 1), "line": _thin(line, 0.0006 if km > 30 else 0.00008)})
    except (RoadError, KeyError, IndexError, TypeError, ValueError):
        return []
    return legs if len(legs) == len(points) - 1 else []
