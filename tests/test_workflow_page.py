import json
import threading
import urllib.request

import pytest
from langgraph.types import Command

from travel_harness import graph as graph_module
from travel_harness import public_api, tools, web
from travel_harness.graph import build_graph, run_config
from travel_harness.spec import WORKFLOW

from .fakes import FULL, FakeLLM, change, edit, good_research
from .test_public_api import Portal
from .test_web import post


@pytest.fixture
def base():
    server = web.make_server(FakeLLM({**FULL, "destination": "강릉", "budget_krw": 1000000},
                                     research=good_research), port=0)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_address[1]}"
    server.shutdown()
    server.server_close()


def get(url):
    with urllib.request.urlopen(url) as response:
        return response.read().decode()


def test_spec_matches_the_real_graph():
    graph = build_graph(FakeLLM()).get_graph()
    names = {"__start__": "start", "__end__": "end"}
    real = {(names.get(e.source, e.source), names.get(e.target, e.target)) for e in graph.edges}
    assert {(e["from"], e["to"]) for e in WORKFLOW["edges"]} == real
    assert set(WORKFLOW["nodes"]) == {names.get(n, n) for n in graph.nodes}


def test_spec_reads_and_writes_only_known_state_fields():
    for node in WORKFLOW["nodes"].values():
        assert set(node["reads"]) | set(node["writes"]) <= set(WORKFLOW["state"])


def test_spec_lists_the_files_each_node_really_touches(monkeypatch):
    now, seen = threading.local(), {}

    def spy(name, label):
        real = getattr(tools, name)

        def wrapped(*args):
            seen.setdefault(now.node, set()).add(label or args[0])
            return real(*args)
        monkeypatch.setattr(tools, name, wrapped)

    spy("_rows", None)
    spy("_json", None)
    spy("_saved_research", "researched/*.json")
    spy("save_research", "쓰기")
    monkeypatch.setattr(public_api, "_get", Portal(listed=3))
    monkeypatch.setenv("TOUR_API_KEY", "k")
    logged = graph_module._logged

    def tracked(name, fn, log):
        def run(state):
            now.node = name
            return fn(state)
        return logged(name, run, log)
    monkeypatch.setattr(graph_module, "_logged", tracked)
    trip = {**FULL, "destination": "강릉", "budget_krw": 1000000}
    for llm in (FakeLLM(trip, research=good_research), FakeLLM({**FULL, "budget_krw": 10000}),
                FakeLLM({**FULL, "budget_krw": None})):
        build_graph(llm).invoke({"request": "x"}, run_config("files"))
    graph = build_graph(FakeLLM(trip, research=good_research, edits=[
        edit(change("add", domain="meal", want="막국수"), conditions={"days": 3})]))
    for step in ({"request": "x"}, {"message": "하루 더", "decision": None}, Command(resume="apply")):
        graph.invoke(step, run_config("files"))

    for name, node in WORKFLOW["nodes"].items():
        files = seen.get(name, set())
        assert set(node["files_in"]) == files - {"쓰기"}, name
        assert bool(node["files_out"]) == ("쓰기" in files), name


def test_every_llm_node_names_its_agent_and_code_nodes_do_not():
    for node in WORKFLOW["nodes"].values():
        assert ("에이전트" in node["agent"] and "없음" not in node["agent"]) == (node["kind"] in ("llm", "web"))


def test_workflow_page_places_every_node(base):
    page = get(base + "/workflow")
    for name in WORKFLOW["nodes"]:
        assert f"  {name}: [" in page


def test_app_page_links_to_workflow_and_has_no_graph(base):
    page = get(base + "/")
    assert "/workflow" in page and "data-node" not in page


def test_run_records_what_each_node_received_and_returned(base):
    _, done = post(base + "/api/trip", {"text": "강릉 1박 2일"})
    assert json.loads(get(base + "/api/runs"))[0]["id"] == done["thread_id"]
    run = json.loads(get(f'{base}/api/runs/{done["thread_id"]}'))
    assert run["state"] == "done"
    events = run["events"]
    finished = {(e["node"], e["domain"]): e for e in events if e["type"] == "node" and e["status"] == "done"}
    started = {(e["node"], e["domain"]): e for e in events if e["type"] == "node" and e["status"] == "start"}
    assert started["join", None]["input"]["candidates"]["restaurants"]
    assert finished["join", None]["output"]["pool"]
    for (name, _), event in finished.items():
        assert set(event["output"]) <= set(WORKFLOW["nodes"][name]["writes"])

    calls = [e for e in events if e["type"] == "llm" and e["status"] == "done"]
    assert {c["model"] for c in calls} == {"gpt-6-luna"}
    research = next(c for c in calls if c["node"] == "research_agent")
    assert research["sources"] and research["queries"] and research["tokens"]["total_tokens"] == 10
    assert research["messages"][0]["role"] == "system" and research["output"]["places"]
    assert {e["tool"] for e in events if e["type"] == "tool"} >= {
        "search_places", "verify_research", "brief", "lay_out", "validate_plan"}


def test_events_can_be_read_from_an_offset(base):
    _, done = post(base + "/api/trip", {"text": "강릉 1박 2일"})
    url = f'{base}/api/runs/{done["thread_id"]}'
    everything = json.loads(get(url))["events"]
    assert json.loads(get(url + "?after=3"))["events"] == everything[3:]
