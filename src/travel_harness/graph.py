import time

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.errors import GraphBubbleUp
from langgraph.graph import END, START, StateGraph
from langgraph.types import RetryPolicy, Send

from . import config, nodes, tools
from .config import MAX_CLARIFY, MAX_REPLAN, MAX_RESEARCH
from .state import TravelState


def route_start(state: TravelState):
    if state.get("decision"):
        return "apply_edit"
    return "edit_request" if state.get("message") else "constraints"


def route_after_edit(state: TravelState):
    action = state["edit"]["action"]
    if action in ("reply", "new_trip"):
        return END
    if action == "suggest":
        return "suggest"
    if action != "change":
        return "apply_edit"
    return "free_api" if state["research_jobs"] else "revise"


def route_after_constraints(state: TravelState):
    if state.get("suggest") and state["constraints"]["destination"] and state.get("clarify_count", 0) < MAX_CLARIFY:
        return "suggest"
    if state["missing"]:
        return "infeasible" if state.get("clarify_count", 0) >= MAX_CLARIFY else "ask_user"
    if not state["confirmed"] and state.get("clarify_count", 0) < MAX_CLARIFY:
        return "summarize"
    return "data_lookup"


def _domain_agents(state: TravelState):
    domains = ["attractions", "restaurants", "activities"]
    if state["constraints"]["days"] > 1:
        domains.append("hotels")
    return [Send("domain_agent", {"domain": d, "constraints": state["constraints"]})
            for d in domains]


def route_after_check(state: TravelState):
    if state["research_jobs"] and (not config.WEB_SEARCH_ON or not state.get("research_round")):
        return "free_api"  # 웹 검색을 켰으면 두 번째부터는 바로 웹에서 찾는다
    return route_after_free_api(state)


def route_after_free_api(state: TravelState):
    if not state["research_jobs"]:
        return "revise" if state.get("edit") else _domain_agents(state)
    # 웹 검색을 껐으면 읽을 공식 홈페이지가 있는 영역만 조사한다
    return [Send("research_agent", {**job, "constraints": nodes.goal(state)})
            for job in state["research_jobs"] if config.WEB_SEARCH_ON or job.get("check")] or "verify_sources"


def route_after_sources(state: TravelState):
    if state.get("edit"):
        return "revise"
    if state["constraints"]["destination"] not in tools.cities():
        return "infeasible"
    if state["shortage"] and state["research_round"] < MAX_RESEARCH:
        return "check_data"
    return _domain_agents(state)


def route_after_validate(state: TravelState):
    if not state["violations"]:
        # 설명과 교통편 비교는 서로의 결과가 필요 없어 동시에 한다
        return ["write_itinerary"] if tools.by_car(state["constraints"]) else ["write_itinerary", "transit_agent"]
    if state.get("route"):
        return "plan_route"
    return "optimize_route" if state.get("retry_count", 0) <= MAX_REPLAN else "infeasible"


def route_to_transit(state: TravelState):
    """대중교통 여행이면 바뀐 일정의 구간마다 탈것을 견준다."""
    unchanged = state.get("decision") == "reject"
    return END if tools.by_car(state["constraints"]) or unchanged else "transit_agent"


def run_config(thread_id: str) -> dict:
    return {"configurable": {"thread_id": thread_id}, "recursion_limit": 50}


def _logged(name, fn, log):
    """노드 이름, 소요 시간, 오류를 log 목록에 남긴다."""
    def node(state):
        entry, started = {"node": name, "error": None}, time.perf_counter()
        try:
            return fn(state)
        except GraphBubbleUp:  # interrupt는 오류가 아니다
            raise
        except Exception as exc:
            entry["error"] = f"{type(exc).__name__}: {exc}"
            raise
        finally:
            entry["seconds"] = round(time.perf_counter() - started, 3)
            log.append(entry)
    return node


def build_graph(llm, log: list | None = None):
    log = [] if log is None else log
    g = StateGraph(TravelState)
    retry = RetryPolicy(max_attempts=3)
    for name, fn in nodes.make_llm_nodes(llm).items():
        g.add_node(name, _logged(name, fn, log), retry_policy=retry)
    for name in ["summarize", "clarify", "data_lookup", "check_data", "free_api", "verify_sources", "join", "optimize_route", "validate", "infeasible",
                 "revise", "confirm", "apply_edit"]:
        g.add_node(name, _logged(name, getattr(nodes, name), log))

    g.add_conditional_edges(START, route_start, ["constraints", "edit_request", "apply_edit"])
    g.add_conditional_edges("constraints", route_after_constraints,
                            ["ask_user", "suggest", "infeasible", "summarize", "data_lookup"])
    g.add_edge("data_lookup", "check_data")
    # 추천을 물으면 답하고, 대화 중이었으면 이어서 조건을 묻는다
    g.add_conditional_edges("suggest", lambda state: END if state.get("edit") else "clarify", ["clarify", END])
    g.add_edge("ask_user", "clarify")
    g.add_edge("summarize", "clarify")
    g.add_conditional_edges("check_data", route_after_check, ["free_api", "research_agent", "domain_agent"])
    g.add_conditional_edges("free_api", route_after_free_api, ["research_agent", "verify_sources", "domain_agent", "revise"])
    g.add_edge("research_agent", "verify_sources")
    g.add_conditional_edges("verify_sources", route_after_sources,
                            ["check_data", "domain_agent", "infeasible", "revise"])
    g.add_edge("clarify", "constraints")
    g.add_edge("domain_agent", "join")
    g.add_edge("join", "plan_route")
    g.add_edge("plan_route", "optimize_route")
    g.add_edge("optimize_route", "validate")
    g.add_conditional_edges("validate", route_after_validate,
                            ["write_itinerary", "transit_agent", "plan_route", "optimize_route", "infeasible"])
    g.add_edge("write_itinerary", END)
    g.add_edge("transit_agent", END)
    g.add_edge("infeasible", END)
    # 완성된 일정을 대화로 고치는 길
    g.add_conditional_edges("edit_request", route_after_edit, ["free_api", "revise", "apply_edit", "suggest", END])
    g.add_conditional_edges("revise", lambda state: "propose" if state["proposal"] else END, ["propose", END])
    g.add_edge("propose", "confirm")
    g.add_edge("confirm", "apply_edit")
    g.add_conditional_edges("apply_edit", route_to_transit, ["transit_agent", END])
    return g.compile(checkpointer=InMemorySaver())
