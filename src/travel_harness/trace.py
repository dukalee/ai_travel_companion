"""LLM 호출과 도구 호출을 노드 안에서 기록한다. 기록은 graph.stream의 custom 이벤트로 나간다."""
import time

from langgraph.config import get_stream_writer

from .config import MAX_SEARCHES, MODEL, WEB_SEARCH


def _web_activity(message) -> tuple[list[str], list[str]]:
    """웹 검색에서 실제로 쓴 검색어와 조회한 URL."""
    queries, urls = [], []
    for block in message.content if isinstance(message.content, list) else []:
        action = block.get("action") or {} if block.get("type") == "web_search_call" else {}
        queries += action.get("queries") or ([action["query"]] if action.get("query") else [])
        urls += [s["url"] for s in action.get("sources") or [] if s.get("url")]
        if action.get("url"):
            urls.append(action["url"])
    return list(dict.fromkeys(queries)), list(dict.fromkeys(urls))


def ask(llm, schema, messages, node, domain=None, web=False):
    """구조화 출력으로 모델을 한 번 부른다. (결과, 조회한 URL)을 돌려준다."""
    emit, started = get_stream_writer(), time.perf_counter()
    call = {"type": "llm", "node": node, "domain": domain, "model": MODEL, "schema": schema.__name__,
            "web_search": web, "messages": [{"role": r, "content": c} for r, c in messages]}
    emit({**call, "status": "start"})
    options = {"tools": [WEB_SEARCH], "include": ["web_search_call.action.sources"],
               "max_tool_calls": MAX_SEARCHES} if web else {}
    result = llm.with_structured_output(schema, include_raw=True, strict=True, **options).invoke(messages)
    if result["parsing_error"] or result["parsed"] is None:
        raise RuntimeError(f"{schema.__name__} 형식의 답을 받지 못했습니다")
    queries, urls = _web_activity(result["raw"])
    usage = result["raw"].usage_metadata or {}
    emit({**call, "status": "done", "output": result["parsed"].model_dump(),
          "seconds": round(time.perf_counter() - started, 2), "queries": queries, "sources": urls,
          "searches": sum(b.get("type") == "web_search_call" for b in result["raw"].content
                          if isinstance(result["raw"].content, list)),
          "tokens": {k: usage.get(k, 0) for k in ("input_tokens", "output_tokens", "total_tokens")}})
    return result["parsed"], urls


def use(node, fn, *args, domain=None, note=""):
    """결정론적 도구를 부르고 이름, 설명, 결과 크기, 시간을 남긴다."""
    started = time.perf_counter()
    result = fn(*args)
    get_stream_writer()({
        "type": "tool", "status": "done", "node": node, "domain": domain, "tool": fn.__name__,
        "note": note, "result": f"{len(result)}건" if isinstance(result, (list, dict)) else str(result),
        "seconds": round(time.perf_counter() - started, 3)})
    return result
