import * as React from "react";
import { Card, CardContent, Input, PageHeader } from "@/components/ui/primitives";

const TOPICS: { title: string; body: string }[] = [
  {
    title: "What is an investigation?",
    body: "A container for one deviation being investigated. It holds documents, evidence, the timeline, hypotheses, proposed actions, and the report.",
  },
  {
    title: "What is Evidence?",
    body: "A relevant piece of text from a source document, with an EV-* identifier, a hash, and a verification status. It can be traced back to its source document.",
  },
  {
    title: "What does 'Insufficient evidence' mean?",
    body: "The available documents do not provide enough information to conclude a root cause responsibly. The system deliberately does not guess. Add measurement documents or equipment records and rerun the analysis.",
  },
  {
    title: "What does 'No deviation detected' mean?",
    body: "Based on the evidence and monitoring coverage examined, no deviation indicator was found. This is not a guarantee that no issue exists outside the data scope.",
  },
  {
    title: "What is the difference between RCA and CAPA?",
    body: "RCA produces possible causes. CAPA is a proposed action to address and prevent them. Both remain proposals until a human approves them.",
  },
  {
    title: "Why didn't the system conclude a root cause?",
    body: "Because evidence is missing, contradictory, or monitoring coverage is unclear. A forced conclusion would be dangerous for GMP decisions.",
  },
  {
    title: "Who is allowed to approve?",
    body: "Only a human with the qa_approver role. AI/system is always rejected (403). Approval happens after the investigation is submitted for review.",
  },
  {
    title: "Why is the report still DRAFT?",
    body: "The report becomes final only after human review and approval through the official workflow.",
  },
  {
    title: "What is LLM Shadow?",
    body: "A background trial of a language model. Its output is experimental, stored separately, and never changes official decisions.",
  },
  {
    title: "What is the difference between Demo and Pilot mode?",
    body: "Demo uses an isolated demo database for training. Pilot uses a separate persistent database for controlled use. Neither is a GMP production system.",
  },
];

export function HelpPage() {
  const [query, setQuery] = React.useState("");
  const filtered = TOPICS.filter(
    (t) => !query || `${t.title} ${t.body}`.toLowerCase().includes(query.toLowerCase()),
  );
  return (
    <div className="mx-auto max-w-4xl">
      <PageHeader
        title="Help Center"
        description="Short explanations of terms and flow. The full guide is in docs/USER_GUIDE.md and docs/PRODUCT_MANUAL.md."
      />
      <Input
        placeholder="Search help topics..."
        value={query}
        onChange={(e) => setQuery(e.target.value)}
        aria-label="Search help topics"
      />
      <div className="mt-4 space-y-2">
        {filtered.map((t) => (
          <details key={t.title} className="rounded-md border border-line bg-surface">
            <summary className="cursor-pointer px-4 py-3 text-[13px] font-medium">{t.title}</summary>
            <p className="border-t border-line px-4 py-3 text-[13px] leading-relaxed text-ink-2">{t.body}</p>
          </details>
        ))}
        {filtered.length === 0 ? (
          <p className="text-[13px] text-ink-2">No matching topics.</p>
        ) : null}
      </div>
      <Card className="mt-6">
        <CardContent>
          <h2 className="text-[15px] font-semibold">Workflow at a glance</h2>
          <ol className="mt-2 list-decimal space-y-1 pl-5 text-[13px] text-ink-2">
            <li>Upload documents</li>
            <li>Create an investigation</li>
            <li>Run the 9-stage analysis</li>
            <li>Review evidence and timeline</li>
            <li>Review hypotheses and CAPA</li>
            <li>Generate the report draft</li>
            <li>Submit for human review</li>
            <li>Approve / reject (qa_approver)</li>
            <li>Close the investigation</li>
          </ol>
        </CardContent>
      </Card>
    </div>
  );
}
