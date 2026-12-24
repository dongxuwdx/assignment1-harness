import json
from pathlib import Path
import subprocess

import pytest

from cs329z_hw1 import llm


@pytest.fixture(autouse=True)
def local_env(monkeypatch, tmp_path):
    monkeypatch.setattr(llm, "_load_env", lambda: None)
    monkeypatch.setenv("CS329Z_CACHE_DIR", str(tmp_path))
    monkeypatch.delenv("CS329Z_BUDGET_USD", raising=False)
    monkeypatch.setenv("LM_BACKEND", "codex")


def test_backend_switch(monkeypatch):
    monkeypatch.delenv("LM_BACKEND")
    original = llm.LM()
    assert original.backend == "openrouter"
    monkeypatch.setenv("LM_BACKEND", "codex")
    assert original._key([]) != llm.LM()._key([])
    assert llm.LM("judge")._key([]) != llm.LM()._key([])
    monkeypatch.setenv("LM_BACKEND", "typo")
    with pytest.raises(ValueError):
        llm.LM()


def test_codex_cache_and_usage(monkeypatch):
    messages = [{"role": "system", "content": "Repeat"}, {"role": "user", "content": "[details]"}]
    monkeypatch.setenv("OPENROUTER_API_KEY", "unused")
    monkeypatch.setenv("CS329Z_CODEX_MODEL", "example")

    def run(cmd, **kwargs):
        assert cmd[:2] == ["codex", "exec"]
        assert cmd[cmd.index("--model") + 1] == "example"
        assert "OPENROUTER_API_KEY" not in kwargs["env"]
        assert kwargs["input"].endswith(json.dumps(messages, ensure_ascii=False))
        Path(kwargs["cwd"], "reply.txt").write_text("[details]", encoding="utf-8")
        usage = dict(input_tokens=14, cached_input_tokens=4, output_tokens=2)
        return subprocess.CompletedProcess(cmd, 0, json.dumps(dict(type="turn.completed", usage=usage)))

    monkeypatch.setattr(subprocess, "run", run)
    lm = llm.LM("user")
    assert lm(messages) == lm(messages) == "[details]"
    assert lm.cached_calls == 1
    assert (lm.input_tokens, lm.output_tokens, lm.cost_usd) == (14, 2, 0)
    assert llm.read_ledger()[0]["cached_tokens"] == 4


def test_cli_failure_does_not_fall_back(monkeypatch):
    def run(cmd, **kwargs):
        return subprocess.CompletedProcess(cmd, 1, "", "login required")

    monkeypatch.setattr(subprocess, "run", run)
    with pytest.raises(RuntimeError, match="login required"):
        llm.LM()([{"role": "user", "content": "test"}])
    assert not llm.read_ledger()
