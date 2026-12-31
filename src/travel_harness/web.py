"""python -m travel_harness.web [--demo]  →  http://127.0.0.1:8010"""
import argparse
import json
import os
import sys
import threading
import time
import uuid
from collections import OrderedDict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from langgraph.types import Command

from .cli import make_llm
from .config import load_env
from .demo import DemoLLM
from .graph import build_graph, run_config
from . import my_data, place_info, roads, tools
from .nodes import GO, OPENING, TRIP_FIELDS, facts, summarize
from .spec import WORKFLOW

TITLE = (Path(__file__).parent / "title.js").read_text(encoding="utf-8")  # 타이틀 화면의 지도와 미리 받아 둔 길
PAGE = (Path(__file__).parent / "page.html").read_text(encoding="utf-8").replace("__TITLE__", TITLE)
WORKFLOW_PAGE = (Path(__file__).parent / "workflow.html").read_text(encoding="utf-8")
MAX_RUNS = 20
MAX_CHATS = 50
# 마지막 이벤트가 실행 상태를 정한다. 나머지는 실행 중이다
STATES = {"response": "done", "plan": "done", "reply": "done", "new_trip": "done",
          "question": "waiting", "proposal": "waiting", "error": "error"}


class Runs:
    """최근 실행의 이벤트를 메모리에 둔다. workflow 페이지가 읽는다."""

    def __init__(self):
        self.lock, self.runs = threading.Lock(), OrderedDict()

    def add(self, run_id, text, event):
        with self.lock:
            run = self.runs.setdefault(run_id, {"id": run_id, "text": text, "started": time.time(),
                                                "state": "running", "events": []})
            run["events"].append({**event, "at": round(time.time() - run["started"], 2)})
            run["state"] = STATES.get(event["type"], "running")
            while len(self.runs) > MAX_RUNS:
                self.runs.popitem(last=False)

    def close(self, run_id):
        """답을 기다리던 실행을 끝낸다. 사용자가 수정안에 답하지 않고 다른 말을 했을 때 쓴다."""
        with self.lock:
            if (run := self.runs.get(run_id)) and run["state"] == "waiting":
                run["state"] = "done"

    def list(self):
        with self.lock:
            return [{k: r[k] for k in ("id", "text", "started", "state")}
                    for r in reversed(self.runs.values())]

    def read(self, run_id, after):
        with self.lock:
            run = self.runs.get(run_id)
            return run and {**run, "events": run["events"][after:]}


class Chats:
    """앱에 보낸 것을 대화별로 메모리에 둔다. 새로고침한 앱이 이것을 차례로 다시 그린다. 서버를 끄면 사라진다."""

    def __init__(self):
        self.lock, self.chats = threading.Lock(), OrderedDict()

    def add(self, thread_id, event, busy=None):
        with self.lock:
            chat = self.chats.setdefault(thread_id, {"busy": False, "events": []})
            self.chats.move_to_end(thread_id)
            if event:
                chat["events"].append({**event, "at": time.time()})
            if busy is not None:
                chat["busy"] = busy
            while len(self.chats) > MAX_CHATS:
                self.chats.popitem(last=False)

    def read(self, thread_id, after):
        with self.lock:
            chat = self.chats.get(thread_id)
            return chat and {"busy": chat["busy"], "events": chat["events"][after:]}


def _fields(node, kind, values):
    """그 노드가 실제로 읽거나 쓰는 State 필드만 남긴다."""
    if not isinstance(values, dict):
        values = dict(values or [])
    extra = ("domain", "count", "names") if kind == "reads" else ()
    allowed = (*WORKFLOW["nodes"][node][kind], *extra)
    return {k: values[k] for k in allowed if k in values}


def _origin(body):
    """브라우저가 준 내 위치. 없으면 None, 위치가 아니면 ValueError."""
    if body.get("origin") is None:
        return None
    lat, lon = float(body["origin"]["lat"]), float(body["origin"]["lon"])
    if not (abs(lat) <= 90 and abs(lon) <= 180):  # NaN도 여기서 걸린다
        raise ValueError("origin")
    return {"lat": lat, "lon": lon}


class Server(ThreadingHTTPServer):
    # Windows에서는 이 옵션이 켜져 있으면 남이 쓰는 포트에도 조용히 붙는다
    allow_reuse_address = os.name != "nt"
    request_queue_size = 64  # 기본값 5는 화면 두 개가 함께 요청할 때 넘칠 수 있고, Windows는 넘치면 연결을 끊는다


def make_server(llm, port=8000, note=""):
    graph = build_graph(llm)
    details = place_info.build(llm)
    runs, chats = Runs(), Chats()
    pending = set()  # 질문에 대한 답을 기다리는 thread_id
    # 일정이 완성된 여행 {thread_id: 지금 실행 번호}. 실행 중에는 빼 두어 같은 여행을 동시에 고치지 못하게 한다
    planned = {}
    failed = set()  # 일정을 만들지 못한 thread_id. 앞의 대화를 이어 다시 짤 수 있다

    def next_step(path, body, text):
        """요청을 (thread_id, 실행 번호, 그래프 입력)으로 바꾼다. 지금 할 수 없는 요청이면 None."""
        thread_id = body.get("thread_id")
        if path == "/api/trip" and text:
            thread_id = uuid.uuid4().hex
            return thread_id, thread_id, {"request": f"안내원: {OPENING}\n사용자: {text}", "origin": _origin(body)}
        if path == "/api/answer" and thread_id in pending:
            here = _origin(body)  # 출발지를 물었을 때 내 위치 버튼으로 답할 수 있다
            pending.discard(thread_id)
            return thread_id, thread_id, Command(resume=text, update={"origin": here} if here else None)
        if path == "/api/retry" and text and thread_id in failed:
            failed.discard(thread_id)
            values = graph.get_state(run_config(thread_id)).values
            told = f'{values["request"]}\n안내원: {values["response"]}\n사용자: {text}'
            if text in [w["say"] for w in values.get("alternatives") or []]:  # 확인해 둔 안을 골랐으니 다시 묻지 않고 짠다
                told += f"\n안내원: 그렇게 바꾸었습니다. 이대로 짤까요?\n사용자: {GO}"
            here = values.get("origin") or {}
            thread_id = uuid.uuid4().hex
            return thread_id, thread_id, {"request": told, "origin": None if "name" in here else here or None}
        if path not in ("/api/edit", "/api/decide") or not text or thread_id not in planned:
            return None
        values = graph.get_state(run_config(thread_id)).values
        waiting, run_id = bool(values.get("proposal")), planned[thread_id]
        if path == "/api/edit":
            payload = {"message": text, "decision": None}
        elif text in ("apply", "reject") and waiting:
            payload = Command(resume=text)
        elif text == "undo" and values.get("history"):
            payload = {"message": None, "decision": "undo"}
        else:
            return None
        if planned.pop(thread_id, None) is None:  # 그 사이 다른 요청이 먼저 가져갔다
            return None
        if isinstance(payload, dict):  # 승인은 수정안을 만든 실행을 잇고, 나머지는 새 실행이다
            runs.close(run_id)
            run_id = uuid.uuid4().hex
        return thread_id, run_id, payload

    def shown(thread_id):
        """지금 화면에 있는 일정(수정안이 있으면 수정안)과 그 조건. 아직 일정이 없으면 None."""
        values = graph.get_state(run_config(str(thread_id))).values
        if not values.get("itinerary"):
            return None
        offer = values.get("proposal") or {}
        return values, offer.get("itinerary") or values["itinerary"], offer.get("trip") or values["constraints"]

    def road_lines(body):
        """일정을 차례로 잇는 도로. 출발지를 알면 가는 길과 돌아오는 길을 앞뒤에 붙인다. 좌표는 받지 않고 이미 만든 일정의 길만 찾는다."""
        if not (found := shown(body["thread_id"])):
            return None
        values, items, c = found
        home = [values["origin"]] if c.get("transfer") and values.get("origin") else []
        return {"ids": [i["place_id"] for i in items],
                "legs": [] if c["destination"] in tools.FICTIONAL else roads.paths([*home, *items, *home])}

    def about_place(body):
        """일정에 있는 장소 하나의 자세한 정보. 처음 보는 곳은 공공데이터나 출처 페이지에서 찾는다."""
        if not (found := shown(body["thread_id"])):
            return None
        values, items, c = found
        place = next((i for i in [*items, *values["itinerary"]] if i["place_id"] == body["place_id"]), None)
        if not place:
            return None
        if c["destination"] in tools.FICTIONAL:
            return {"error": "가상 도시의 장소라 찾을 수 있는 정보가 없습니다"}
        try:
            again = body.get("again") is True
            info = details.invoke({"city": c["destination"], "place": place, "again": again})["info"]
            return {**info, "recheck": my_data.recheck(c["destination"], [place["place_id"]])} if again else info
        except Exception as exc:  # 모델 호출 실패 등
            print(f"{type(exc).__name__}: {exc}", file=sys.stderr, flush=True)
            return {"error": "정보를 찾지 못했습니다. 잠시 뒤에 다시 눌러 주세요"}

    def photos(body):
        """시간표에 넣을 장소마다의 사진 한 장."""
        if not (found := shown(body["thread_id"])):
            return None
        _, items, c = found
        return {"photos": {} if c["destination"] in tools.FICTIONAL else place_info.covers(c["destination"], items)}

    asks = {"/api/roads": road_lines, "/api/place": about_place, "/api/photos": photos}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def send(self, code, body, kind="application/json"):
            data = body if isinstance(body, str) else json.dumps(body, ensure_ascii=False)
            data = data.encode()
            self.send_response(code)
            self.send_header("Content-Type", f"{kind}; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def local_host(self):
            return self.headers.get("Host", "").split(":")[0] in ("127.0.0.1", "localhost")

        def do_GET(self):
            url = urlsplit(self.path)
            if not self.local_host():
                return self.send(404, {"error": "not found"})
            if url.path == "/":
                return self.send(200, PAGE.replace("__NOTE__", note).replace("__OPENING__", OPENING), "text/html")
            if url.path == "/workflow":
                return self.send(200, WORKFLOW_PAGE, "text/html")
            if url.path == "/api/workflow":
                return self.send(200, WORKFLOW)
            if url.path == "/api/runs":
                return self.send(200, runs.list())
            for path, kept in (("/api/runs/", runs), ("/api/chat/", chats)):
                if url.path.startswith(path):
                    after = parse_qs(url.query).get("after", ["0"])[0]
                    found = kept.read(url.path.removeprefix(path), int(after) if after.isdecimal() else 0)
                    if found:
                        return self.send(200, found)
            self.send(404, {"error": "not found"})

        def do_POST(self):
            raw = self.rfile.read(min(int(self.headers.get("Content-Length") or 0), 10_000))
            # 다른 웹사이트가 내 브라우저로 요청을 보내 API 비용을 쓰지 못하게 막는다
            if not self.local_host() or self.headers.get("Content-Type") != "application/json":
                return self.send(403, {"error": "forbidden"})
            try:
                body = json.loads(raw)
                if self.path in asks:
                    answer = asks[self.path](body)
                    return self.send(200, answer) if answer else self.send(400, {"error": "잘못된 요청입니다"})
                text = str(body["text"]).strip()
                step = next_step(self.path, body, text)
            except (ValueError, KeyError, TypeError, AttributeError):
                step = None
            if not step:
                return self.send(400, {"error": "잘못된 요청입니다"})
            self.stream(*step, {"undo": "되돌리기"}.get(text, text) if self.path == "/api/decide" else text)

        def emit(self, detail=None, **event):
            """앱에는 event만, 실행 기록에는 노드가 주고받은 값(detail)까지 남긴다."""
            runs.add(self.run_id, self.run_text, {**event, **(detail or {})})
            chats.add(self.thread_id, event)
            try:
                self.wfile.write((json.dumps(event, ensure_ascii=False) + "\n").encode())
                self.wfile.flush()
            except OSError:  # 앱 창을 닫아도 실행은 끝까지 기록한다
                pass

        def stream(self, thread_id, run_id, payload, text):
            """그래프를 실행하며 노드 시작·종료를 한 줄에 하나씩 보낸다."""
            self.send_response(200)
            self.send_header("Content-Type", "application/x-ndjson; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.run_id, self.run_text, self.thread_id = run_id, text, thread_id
            chats.add(thread_id, {"type": "me", "text": text, "path": self.path}, busy=True)
            self.emit(type="run", run_id=run_id, thread_id=thread_id, text=text)
            config, running, asked, last = run_config(thread_id), {}, None, None
            editing = isinstance(payload, dict) and "decision" in payload or run_id != thread_id
            try:
                for mode, task in graph.stream(payload, config, stream_mode=["tasks", "custom"]):
                    if mode == "custom":  # 노드 안의 LLM·도구 호출
                        runs.add(run_id, text, task)
                        continue
                    if "triggers" in task:  # 시작
                        data = task["input"] if isinstance(task["input"], dict) else {}
                        info = {"node": task["name"], "domain": data.get("domain")}
                        running[task["id"]] = (info, time.perf_counter())
                        self.emit({"input": _fields(task["name"], "reads", data)},
                                  type="node", status="start", **info)
                        continue
                    info, started = running.pop(task["id"])
                    last = info["node"]
                    seconds = round(time.perf_counter() - started, 2)
                    if task.get("interrupts"):
                        asked = task["interrupts"][0]["value"]
                        status = "wait"
                    else:
                        status = "error" if task.get("error") else "done"
                    output = _fields(info["node"], "writes", task.get("result")) if status == "done" else {}
                    c = output.get("constraints")  # 대화 중에도 앱이 그 지역을 지도에 보여 준다
                    area = {"area": c["center"] and {"name": c["destination"], **c["center"]}, "origin": output.get("origin"), "facts": facts(c)} if c and info["node"] == "constraints" else {}
                    self.emit({"output": output}, type="node", status=status, seconds=seconds, **info, **area)
                values = graph.get_state(config).values
                if asked and "question" in asked:
                    pending.add(thread_id)
                    # 마지막 정리는 앱이 '읽은 정보' 박스에 펼쳐 보여 준다. 대화에 같은 목록을 되풀이하지 않는다
                    final = {"facts": facts(values["constraints"], final=True)} if asked["ready"] and asked["question"] == summarize(values)["question"] else {}
                    self.emit(type="question", thread_id=thread_id, question=asked["question"],
                              ask=(asked["missing"] or [None])[0], ready=asked["ready"], suggestions=asked["suggestions"], **final)
                elif asked:
                    offer = asked["proposal"]
                    self.emit(type="proposal", thread_id=thread_id, **{k: offer[k] for k in (
                        "title", "message", "itinerary", "cost_sum", "unmet_wishes", "trip")})
                elif editing and last not in ("apply_edit", "transit_agent"):
                    edit = values["edit"]
                    self.emit(type="new_trip" if edit["action"] == "new_trip" else "reply", thread_id=thread_id,
                              response=values["response"], request=edit.get("new_request"), suggestions=values.get("suggestions", []))
                elif editing:
                    self.emit(type="plan", thread_id=thread_id, response=values["response"], can_undo=bool(values.get("history")),
                              itinerary=values["itinerary"], unmet_wishes=values["unmet_wishes"], cost_sum=values["cost_sum"], transit=values.get("transit"), facts=facts(values["constraints"]),
                              trip={k: values["constraints"][k] for k in TRIP_FIELDS})
                else:
                    rows = {} if values.get("violations") or values.get("missing") else {
                        "itinerary": values["itinerary"], "unmet_wishes": values["unmet_wishes"], "cost_sum": values["cost_sum"], "transit": values.get("transit"),
                        "not_found": values["constraints"].get("not_found", []), "cautions": values.get("cautions", []),
                        "trip": {k: values["constraints"][k] for k in TRIP_FIELDS}}
                    if not rows:
                        failed.add(thread_id)
                        rows = {"failed": True, "alternatives": values.get("alternatives", [])}
                    self.emit(type="response", thread_id=thread_id,
                              response=values["response"], note=(values.get("route") or {}).get("note"), **rows)
            except Exception as exc:  # 모델 호출 실패 등을 화면에 보여 준다
                print(f"{type(exc).__name__}: {exc}", file=sys.stderr, flush=True)
                for info, _ in running.values():
                    self.emit(type="node", status="error", **info)
                self.emit(type="error", error=f"실행 실패: {type(exc).__name__}")
            finally:
                values = graph.get_state(config).values
                if values.get("itinerary") and not values.get("violations") and not values.get("missing"):
                    planned[thread_id] = run_id
                chats.add(thread_id, None, busy=False)  # 이제 다음 말을 받을 수 있다

    return Server(("127.0.0.1", port), Handler)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="travel_harness.web")
    parser.add_argument("--port", type=int, default=8010)
    parser.add_argument("--demo", action="store_true", help="API 키 없이 고정 결과로 실행")
    args = parser.parse_args(argv)
    if not args.demo and not os.environ.get("OPENAI_API_KEY"):
        print("OPENAI_API_KEY를 설정하거나 --demo로 실행하세요.")
        return 2
    note = ("데모 모드: 입력과 상관없이 '가온시 1박 2일 20만원' 결과가 나옵니다. 가온시는 가상 도시라 지도 위치는 실제와 다릅니다."
            if args.demo else "")
    try:
        server = make_server(DemoLLM(delay=0.7) if args.demo else make_llm(), args.port, note)
    except OSError:
        print(f"{args.port}번 포트를 이미 사용 중입니다. --port로 다른 번호를 지정하세요.")
        return 1
    print(f"http://127.0.0.1:{args.port}", flush=True)
    server.serve_forever()
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    load_env()
    raise SystemExit(main())
