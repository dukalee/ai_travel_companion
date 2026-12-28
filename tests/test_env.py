import os

from travel_harness.config import load_env


def test_loads_values_without_overriding_and_ignores_blank(tmp_path, monkeypatch):
    env = tmp_path / ".env"
    env.write_text('# 주석\nHARNESS_A="from-file"\nHARNESS_B=from-file\nHARNESS_C=\n',
                   encoding="utf-8-sig")
    monkeypatch.setenv("HARNESS_B", "already-set")
    monkeypatch.delenv("HARNESS_A", raising=False)
    monkeypatch.delenv("HARNESS_C", raising=False)
    load_env(env)
    assert os.environ["HARNESS_A"] == "from-file"
    assert os.environ["HARNESS_B"] == "already-set"
    assert "HARNESS_C" not in os.environ
    monkeypatch.delenv("HARNESS_A")


def test_missing_file_is_fine(tmp_path):
    load_env(tmp_path / "none")
