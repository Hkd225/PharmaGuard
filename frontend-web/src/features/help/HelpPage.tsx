import * as React from "react";
import { Card, CardContent, Input, PageHeader } from "@/components/ui/primitives";

const TOPICS: { title: string; body: string }[] = [
  { title: "Apa itu Investigasi?", body: "Wadah untuk satu penyimpangan yang diselidiki. Berisi dokumen, bukti, kronologi, hipotesis, usulan tindakan, dan laporan." },
  { title: "Apa itu Evidence (bukti)?", body: "Potongan teks dari dokumen sumber yang relevan, dengan nomor EV-*, hash, dan status verifikasi. Dapat ditelusuri kembali ke dokumen asalnya." },
  { title: "Apa arti 'Bukti belum mencukupi'?", body: "Dokumen yang tersedia belum cukup untuk menyimpulkan akar penyebab secara bertanggung jawab. Sistem sengaja tidak menebak. Tambahkan dokumen pengukuran atau catatan mesin lalu jalankan ulang." },
  { title: "Apa arti 'Tidak ditemukan penyimpangan'?", body: "Berdasarkan bukti dan cakupan monitoring yang diperiksa, tidak ada indikator penyimpangan. Bukan jaminan tidak ada masalah di luar cakupan data." },
  { title: "Apa beda RCA dan CAPA?", body: "RCA menghasilkan kemungkinan penyebab. CAPA adalah usulan tindakan untuk menangani dan mencegahnya. Keduanya usulan sampai disetujui manusia." },
  { title: "Mengapa sistem tidak menyimpulkan akar penyebab?", body: "Karena bukti belum cukup, bertentangan, atau cakupan monitoring belum jelas. Kesimpulan paksa berbahaya untuk keputusan GMP." },
  { title: "Siapa yang boleh menyetujui?", body: "Hanya manusia dengan role qa_approver. AI/system selalu ditolak (403). Approval dilakukan setelah investigasi diajukan untuk review." },
  { title: "Mengapa laporan masih DRAFT?", body: "Laporan menjadi final hanya setelah ditinjau dan disetujui manusia melalui workflow resmi." },
  { title: "Apa itu LLM Shadow?", body: "Uji coba model bahasa di latar belakang. Hasilnya eksperimental, disimpan terpisah, dan tidak pernah mengubah keputusan resmi." },
  { title: "Apa beda mode Demo dan Pilot?", body: "Demo memakai database demo terisolasi untuk latihan. Pilot memakai database persisten terpisah untuk penggunaan terkendali. Keduanya bukan sistem GMP production." },
];

export function HelpPage() {
  const [query, setQuery] = React.useState("");
  const filtered = TOPICS.filter((t) => !query || `${t.title} ${t.body}`.toLowerCase().includes(query.toLowerCase()));
  return (
    <div className="mx-auto max-w-4xl">
      <PageHeader title="Help Center" description="Penjelasan singkat istilah dan alur. Panduan lengkap ada di docs/USER_GUIDE.md dan docs/PRODUCT_MANUAL.md." />
      <Input placeholder="Cari topik bantuan..." value={query} onChange={(e) => setQuery(e.target.value)} aria-label="Cari topik bantuan" />
      <div className="mt-4 space-y-2">
        {filtered.map((t) => (
          <details key={t.title} className="rounded-md border border-line bg-surface">
            <summary className="cursor-pointer px-4 py-3 text-[13px] font-medium">{t.title}</summary>
            <p className="border-t border-line px-4 py-3 text-[13px] leading-relaxed text-ink-2">{t.body}</p>
          </details>
        ))}
        {filtered.length === 0 ? <p className="text-[13px] text-ink-2">Tidak ada topik yang cocok.</p> : null}
      </div>
      <Card className="mt-6">
        <CardContent>
          <h2 className="text-[15px] font-semibold">Alur kerja singkat</h2>
          <ol className="mt-2 list-decimal space-y-1 pl-5 text-[13px] text-ink-2">
            <li>Unggah dokumen</li>
            <li>Buat investigasi</li>
            <li>Jalankan analisis 9 tahap</li>
            <li>Periksa bukti &amp; kronologi</li>
            <li>Tinjau hipotesis &amp; CAPA</li>
            <li>Hasilkan draf laporan</li>
            <li>Ajukan review manusia</li>
            <li>Approve / Reject (qa_approver)</li>
            <li>Tutup investigasi</li>
          </ol>
        </CardContent>
      </Card>
    </div>
  );
}
