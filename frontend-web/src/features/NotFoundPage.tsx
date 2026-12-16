import { Link } from "react-router-dom";
import { EmptyState } from "@/components/ui/primitives";

export function NotFoundPage() {
  return (
    <EmptyState
      title="Page not found"
      description="The address you opened is not available."
      action={<Link className="text-[13px] font-medium text-teal hover:underline" to="/">Kembali ke Ringkasan</Link>}
    />
  );
}
