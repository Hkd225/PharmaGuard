import { Link } from "react-router-dom";
import { EmptyState } from "@/components/ui/primitives";

export function NotFoundPage() {
  return (
    <EmptyState
      title="Halaman tidak ditemukan"
      description="Alamat yang Anda buka tidak tersedia."
      action={<Link className="text-[13px] font-medium text-teal hover:underline" to="/">Kembali ke Ringkasan</Link>}
    />
  );
}
