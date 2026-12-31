"""사용자가 말한 이름이 장소인지 동네인지, 어디인지를 공공데이터로 확인한다. 모델의 짐작보다 자료를 먼저 믿는다."""
from . import my_data, public_api, tools


def settle_names(constraints: dict) -> dict:
    """{areas, must_visit, stay_near} 가운데 바로잡은 것. 자료에서 알 수 없는 이름은 모델이 읽은 대로 둔다."""
    c, city, center = constraints, constraints["destination"], constraints.get("center")
    near = c.get("stay_near")
    if city in tools.FICTIONAL or not center or not public_api.has_tour():
        return {}

    def look(name):
        try:
            return public_api.locate(name, city, center)
        except (public_api.ApiError, KeyError, TypeError, ValueError):
            return {"place": False, "starts": False, "area": None}
    areas, must = [], []
    for a in c.get("areas", []):
        found = look(a["name"])
        if found["place"] and not found["area"]:  # 시장이나 시설을 동네로 읽었다
            must.append(a["name"])
        elif found["area"] and (a["lat"] is None or tools.distance_km(a, found["area"]) > tools.AREA_KM):
            areas.append({"name": a["name"], **found["area"]})
        else:
            areas.append(a)
    for name in c.get("must_visit", []):
        if my_data.find(city, name):  # 이미 아는 곳은 묻지 않는다
            must.append(name)
            continue
        found = look(name)
        if found["area"] and not found["place"] and not found["starts"]:  # 동네를 장소로 읽었다
            areas.append({"name": name, **found["area"]})
        else:
            must.append(name)
    if near and near["lat"] is None and (at := look(near["name"])["area"]):
        near = {"name": near["name"], **at}
    new = {"areas": list({a["name"]: a for a in areas}.values()), "must_visit": list(dict.fromkeys(must)), "stay_near": near}
    return {k: v for k, v in new.items() if v != (c.get(k) if k == "stay_near" else c.get(k, []))}
