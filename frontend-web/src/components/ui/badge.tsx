import * as React from "react";
import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "@/lib/utils";

const badgeVariants = cva(
  "inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-[11px] font-semibold uppercase tracking-wide",
  {
    variants: {
      variant: {
        neutral: "border-line bg-canvas text-ink-2",
        success: "border-success/30 bg-success-soft text-success",
        warning: "border-warning/30 bg-warning-soft text-warning",
        danger: "border-danger/30 bg-danger-soft text-danger",
        info: "border-info/30 bg-info-soft text-info",
        teal: "border-teal/30 bg-teal-soft text-teal",
      },
    },
    defaultVariants: { variant: "neutral" },
  },
);

export interface BadgeProps
  extends React.HTMLAttributes<HTMLSpanElement>,
    VariantProps<typeof badgeVariants> {}

export function Badge({ className, variant, ...props }: BadgeProps) {
  return <span className={cn(badgeVariants({ variant }), className)} {...props} />;
}

export function StatusBadge({ status }: { status?: string | null }) {
  const value = (status ?? "").toUpperCase();
  const variant =
    value === "SUFFICIENT_EVIDENCE" || ["APPROVED", "CLOSED", "COMPLETED", "VERIFIED", "PASS", "CONSISTENT"].includes(value)
      ? "success"
      : value === "NO_DEVIATION_DETECTED" || ["INSUFFICIENT_EVIDENCE", "HUMAN_REVIEW", "PROPOSED", "CANDIDATE", "DRAFT", "PARTIAL", "PENDING", "POTENTIAL_CONFLICT", "INSUFFICIENT_INFORMATION"].includes(value)
        ? "warning"
        : ["FAILED", "REJECTED", "CONFLICT", "ERROR"].includes(value)
          ? "danger"
          : value.startsWith("RUN") || value === "READY"
            ? "info"
            : "neutral";
  return <Badge variant={variant}>{value || "UNKNOWN"}</Badge>;
}
