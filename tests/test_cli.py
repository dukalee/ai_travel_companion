from travel_harness import cli

from .fakes import FULL, FakeLLM


def test_without_api_key_explains_and_fails(monkeypatch, capsys):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    assert cli.main(["가온시 여행"]) == 2
    assert "OPENAI_API_KEY" in capsys.readouterr().out


def test_asks_missing_value_then_prints_plan_and_log(capsys):
    llm = FakeLLM({**FULL, "budget_krw": None}, FULL)
    code = cli.main(["가온시 1박 2일"], llm=llm, ask=lambda prompt: "20만원")
    out = capsys.readouterr().out
    assert code == 0
    assert "1일차" in out and "optimize_route" in out and "재계획 0회" in out


def test_model_is_fixed_to_gpt_6_luna():
    llm = cli.make_llm("sk-test-not-real")
    assert llm.model_name == "gpt-6-luna" and llm.use_responses_api
