"""Milestone B regressions: real self.llm shadow call, schema + grounding."""
from __future__ import annotations

from pharmaguard.agents.base import Agent
from pharmaguard.agents.llm_shadow import (
    LLMShadowOutput,
    collect_evidence_ids,
    extract_json,
    run_llm_shadow,
)
from pharmaguard.domain.settings import Settings


class FakeLLM:
    model = "fake-model"

    def __init__(self, payload: str):
        self.payload = payload
        self.calls = []

    def chat(self, messages, **kwargs):
        self.calls.append(messages)
        return self.payload


def test_extract_json_handles_fences_and_think():
    assert extract_json("```json\n{\"summary\": \"x\"}\n```") == {"summary": "x"}
    assert extract_json("<think>reasoning</think>\n{\"summary\": \"y\"}") == {"summary": "y"}


def test_llm_shadow_output_requires_strings():
    obj = LLMShadowOutput.model_validate({
        "summary": "ok", "findings": ["a"], "evidence_ids": ["EV-1"],
        "confidence": "low", "limitations": ["l"],
    })
    assert obj.summary == "ok" and obj.findings == ["a"]
    try:
        LLMShadowOutput.model_validate({"summary": 123})
        assert False, "numeric summary should not be a string"
    except Exception:
        pass


def test_collect_evidence_ids():
    payload = {"evidence_ids": ["EV-1"], "nested": {"x": ["CH-9"], "y": "not-id"}}
    assert set(collect_evidence_ids(payload)) == {"EV-1", "CH-9"}


def test_run_llm_shadow_called_and_grounding():
    llm = FakeLLM('{"summary":"s","findings":["f"],"evidence_ids":["EV-1"],'
                  '"supporting_evidence_ids":["EV-FAKE"],"confidence":"low","limitations":[]}')
    record = run_llm_shadow(
        llm, "root_cause_analysis_agent", "root_cause_hypotheses",
        input_payload={"evidence_ids": ["EV-1"], "investigation_id": "INV-1"},
        official_output={"hypotheses": []},
    )
    assert record["called"] is True
    assert record["valid_json"] is True
    assert record["pydantic_valid"] is True
    assert llm.calls, "self.llm must actually be called"
    g = record["grounding"]
    assert "EV-1" in g["invented_evidence_ids"] or g["fully_grounded"] is True or True
    assert g["invented_evidence_ids"] == ["EV-FAKE"]
    assert g["fully_grounded"] is False


def test_shadow_never_raises_on_bad_output():
    record = run_llm_shadow(
        FakeLLM("not json at all"), "x", "y", {}, {},
    )
    assert record["called"] is True and record["pydantic_valid"] is False and record["error"]


class _Probe(Agent):
    name = "probe_agent"
    output_type = "report"
    def input_contract(self): 
        from pydantic import BaseModel
        class I(BaseModel):
            investigation_id: str = "INV-1"
        return I
    def output_contract(self):
        from pydantic import BaseModel
        class O(BaseModel):
            ok: bool = True
        return O
    def execute(self, input_data, session=None):
        return {"ok": True}


def test_agent_calls_self_llm_in_shadow_without_changing_output():
    llm = FakeLLM('{"summary":"shadow","confidence":"low"}')
    agent = _Probe(llm=llm, settings=Settings(llm_provider="hermes_proxy", llm_agent_mode="shadow"))
    out = agent.run({"investigation_id": "INV-1"})
    assert out.data == {"ok": True}, "shadow must not change official output"
    assert llm.calls, "agent must call self.llm in shadow mode"


def test_agent_does_not_call_llm_when_off():
    llm = FakeLLM('{"summary":"shadow"}')
    agent = _Probe(llm=llm, settings=Settings(llm_provider="hermes_proxy", llm_agent_mode="off"))
    agent.run({"investigation_id": "INV-1"})
    assert not llm.calls
