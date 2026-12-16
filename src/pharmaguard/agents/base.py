"""Agent contracts — master §4.

Typed, validated data contracts between agents; agents communicate ONLY
through these contracts — no unrestricted agent-to-agent tool execution
(master §9.3). Every agent's output is wrapped in `AgentOutput` with a
deterministic hash of the payload (master §4, §2.4).
"""

from __future__ import annotations

import time
from abc import ABC, abstractmethod
from typing import Any, ClassVar, Dict, Optional, Type

from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..domain.contracts import AgentOutput
from ..domain.settings import Settings, get_settings


class Agent(ABC):
    """Base class — narrow responsibilities (master §4)."""

    name: ClassVar[str]
    output_type: ClassVar[str]

    def __init__(self, llm=None, settings: Optional[Settings] = None):
        self.settings = settings or get_settings()
        self.llm = llm  # provider interface (master §7); None → deterministic mode
        # (opt-in: ollama / openai_compatible / openrouter / hermes_proxy)

    @abstractmethod
    def input_contract(self) -> Type[BaseModel]:
        """Typed input schema — validated on run (master §4)."""

    @abstractmethod
    def output_contract(self) -> Type[BaseModel]:
        """Typed output schema — validated on run, separate from LLM (master §7)."""

    @abstractmethod
    def execute(self, input_data: BaseModel, session: Optional[Session] = None) -> Dict[str, Any]:
        """Produce output dict (validated against output_contract by run())."""

    def run(self, agent_input: Any, session: Optional[Session] = None) -> AgentOutput:
        """Run the agent: validate input → execute → validate output → wrap.

        Failures produce a `failed` AgentOutput — they never raise into the
        workflow (master §5: fail closed — flag, don't continue).
        """
        try:
            input_data = self.input_contract().model_validate(agent_input)
        except Exception as exc:
            return self._failed(f"input validation failed: {exc}", session, exc)
        try:
            output_data = self.execute(input_data, session=session)
            output = AgentOutput.from_agent(
                agent_id=self.name,
                output_type=self.output_type,
                data=output_data,
                validator=self.output_contract().__name__,
            )
            if output.status == "completed":
                # Separate schema validation — LLM output is never trusted
                # merely because it returned valid JSON (master §7).
                self.output_contract().model_validate(output_data)
                # Milestone B: real LLM shadow (never alters official output).
                self._llm_shadow(input_data, output_data, session)
            return output
        except Exception as exc:
            return self._failed(str(exc), session, exc)

    def _llm_shadow(
        self, input_data: BaseModel, output_data: Dict[str, Any], session: Optional[Session]
    ) -> None:
        """Call `self.llm` (Hermes) in Shadow Mode and store output separately.

        Never raises into the workflow; never mutates `output_data`.
        """
        try:
            mode = (getattr(self.settings, "llm_agent_mode", "off") or "off").lower()
            if self.llm is None or mode != "shadow":
                return
            from .llm_shadow import run_llm_shadow
            payload = input_data.model_dump() if isinstance(input_data, BaseModel) else dict(input_data)
            record = run_llm_shadow(
                self.llm,
                agent_name=self.name,
                output_type=self.output_type,
                input_payload=payload,
                official_output=output_data,
                max_tokens=getattr(self.settings, "llm_max_tokens", 4096) or 4096,
            )
            if session is not None:
                from ..domain.ids import new_id
                from ..storage.sqlite import save_llm_shadow
                investigation_id = str(payload.get("investigation_id") or "") or None
                save_llm_shadow(session, new_id("SHADOW"), record, investigation_id)
        except Exception:
            # Shadow must never break the deterministic pipeline.
            return

    def _failed(self, message: str, session: Optional[Session], exc: Exception) -> AgentOutput:
        return AgentOutput.from_agent(
            agent_id=self.name,
            output_type=self.output_type,
            data={"error": message},
            status="failed",
            error=message,
            validator=self.output_contract().__name__,
        )
