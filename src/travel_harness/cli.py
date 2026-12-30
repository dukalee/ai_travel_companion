"""python -m travel_harness.cli "가온시 1박 2일, 20만원, 1월 9일 출발" """
import argparse
import os
import sys
import uuid

from langchain_core.callbacks import get_usage_metadata_callback
from langgraph.types import Command

from . import transit
from .config import MODEL, load_env
from .graph import build_graph, run_config


def make_llm(api_key: str | None = None):
    from langchain_openai import ChatOpenAI

    return ChatOpenAI(model=MODEL, use_responses_api=True,
                      **({"api_key": api_key} if api_key else {}))


def main(argv=None, llm=None, ask=input) -> int:
    parser = argparse.ArgumentParser(prog="travel_harness", description="AI Travel Companion")
    parser.add_argument("request", help="여행 요청 (자연어)")
    args = parser.parse_args(argv)
    if llm is None:
        if not os.environ.get("OPENAI_API_KEY"):
            print("환경 변수 OPENAI_API_KEY를 설정한 뒤 다시 실행하세요.")
            return 2
        llm = make_llm()

    log = []
    graph = build_graph(llm, log=log)
    config = run_config(uuid.uuid4().hex)
    with get_usage_metadata_callback() as usage:
        result = graph.invoke({"request": args.request}, config)
        while "__interrupt__" in result:
            asked = result["__interrupt__"][0].value
            cards = "".join(f'\n- {p["name"]}: {p["what"]} ({p["address"] or "주소 확인 필요"}). {p["reason"]}' for p in asked["suggestions"])
            answer = ask(f'{asked["question"]}{cards}\n> ')
            result = graph.invoke(Command(resume=answer), config)

    print(result["response"])
    if result.get("transit"):
        print(transit.render(result["transit"]))
    print("\n--- 실행 기록 ---")
    for entry in log:
        print(f'{entry["node"]:<16}{entry["seconds"]:>8.3f}s {entry["error"] or ""}')
    tokens = sum(u["total_tokens"] for u in usage.usage_metadata.values())
    print(f'재계획 {min(result.get("retry_count", 0), 2)}회, 토큰 {tokens:,}')
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    load_env()
    raise SystemExit(main())
