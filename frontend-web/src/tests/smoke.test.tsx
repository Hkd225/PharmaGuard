import { describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";
import { StatusBadge } from "@/components/ui/badge";
import { HelpPage } from "@/features/help/HelpPage";
import { gateFromOutputs, statusLabel } from "@/lib/constants/labels";
import type { AgentOutput } from "@/lib/api/types";

function rcaOutput(data: Record<string, unknown>): AgentOutput {
  return {
    agent_id: "root_cause_analysis_agent",
    output_type: "root_cause_hypotheses",
    status: "completed",
    data,
    data_hash: "x",
    executed_at: 1,
    validator: "RootCauseHypothesesContract",
  };
}

describe("labels", () => {
  it("translates known statuses and falls back to readable text", () => {
    expect(statusLabel("human_review")).toBe("Menunggu pemeriksaan manusia");
    expect(statusLabel("some_new_state")).toBe("some new state");
  });

  it("reads the gate decision from agent output", () => {
    const gate = gateFromOutputs([
      rcaOutput({
        evidence_sufficiency: "INSUFFICIENT_EVIDENCE",
        missing_information: ["Measured observation"],
        material_conflicts: [],
      }),
    ]);
    expect(gate.decision).toBe("INSUFFICIENT_EVIDENCE");
    expect(gate.missing).toHaveLength(1);
  });

  it("returns no decision when RCA has not run", () => {
    expect(gateFromOutputs([]).decision).toBeUndefined();
  });
});

describe("components", () => {
  it("renders a status badge with the raw status text", () => {
    render(<StatusBadge status="INSUFFICIENT_EVIDENCE" />);
    expect(screen.getByText("INSUFFICIENT_EVIDENCE")).toBeInTheDocument();
  });

  it("renders the help center with topics", () => {
    render(<HelpPage />);
    expect(screen.getByRole("heading", { name: "Help Center" })).toBeInTheDocument();
    expect(screen.getByText("Apa itu Evidence (bukti)?")).toBeInTheDocument();
    expect(screen.getByText("Alur kerja singkat")).toBeInTheDocument();
  });
});
