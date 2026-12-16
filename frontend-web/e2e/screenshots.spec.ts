import { expect, test } from "@playwright/test";

// Captures the pages required by the release acceptance. Demo data only.
test("capture all main pages", async ({ page }) => {
  test.setTimeout(300_000);
  const shot = (name: string) => page.screenshot({ path: `artifacts/page-${name}.png`, fullPage: true });

  await page.goto("/app");
  await expect(page.getByRole("heading", { name: "Ringkasan" })).toBeVisible();
  await shot("01-dashboard");

  await page.goto("/app/investigations");
  await expect(page.getByRole("heading", { name: "Investigasi" })).toBeVisible();
  await shot("03-investigation-list");

  await page.goto("/app/investigations/new");
  await expect(page.getByRole("heading", { name: "Buat investigasi baru" })).toBeVisible();
  await shot("04-investigation-wizard");

  await page.goto("/app/documents");
  await expect(page.getByRole("heading", { name: "Dokumen", exact: true, level: 1 })).toBeVisible();
  await shot("05-documents");

  await page.goto("/app/demo");
  await expect(page.getByRole("heading", { name: "Demo Center" })).toBeVisible();
  await shot("13-demo-center");

  await page.goto("/app/review");
  await expect(page.getByRole("heading", { name: "Human Review & Approval" })).toBeVisible();
  await shot("12-review-queue");

  await page.goto("/app/audit");
  await expect(page.getByRole("heading", { name: "Audit Trail" })).toBeVisible();
  await shot("14-audit");

  await page.goto("/app/help");
  await expect(page.getByRole("heading", { name: "Help Center" })).toBeVisible();
  await shot("15-help-center");

  await page.goto("/app/settings");
  await expect(page.getByRole("heading", { name: "Pengaturan & Status" })).toBeVisible();
  await shot("16-settings");

  // Run one scenario, then capture the investigation workspace tabs.
  await page.goto("/app/demo");
  await page.getByRole("button", { name: "Jalankan DEMO-01" }).click();
  const result = page.getByTestId("demo-result-DEMO-01");
  await expect(result).toContainText("SUFFICIENT_EVIDENCE", { timeout: 240_000 });
  await result.getByRole("link").first().click();
  await expect(page.getByRole("heading", { name: "Alur analisis 9 tahap" })).toBeVisible();
  await shot("06-investigation-workspace");

  for (const [tab, name] of [
    ["Bukti", "07-evidence"],
    ["Kronologi", "08-timeline"],
    ["RCA", "09-rca"],
    ["CAPA", "10-capa"],
    ["Laporan", "11-report"],
  ] as const) {
    await page.getByRole("tab", { name: tab }).click();
    await page.waitForTimeout(300);
    await shot(name);
  }
});

test("investigation wizard completes all five steps", async ({ page }) => {
  test.setTimeout(180_000);
  await page.goto("/app/investigations/new");
  await page.getByLabel(/Judul investigasi/).fill("Deviasi suhu - wizard E2E");
  await page.getByLabel(/Deskripsi deviasi/).fill(
    "Deviation observed: T-101 reported 28.4 C at 2026-11-02 10:05:00; limit 25.0 C.",
  );
  await page.getByRole("button", { name: "Lanjut", exact: true }).click();
  await expect(page.getByText("Dokumen pendukung (opsional)")).toBeVisible();
  await page.getByRole("button", { name: "Lanjut", exact: true }).click();
  await expect(page.getByText(/Periksa metadata dokumen/)).toBeVisible();
  await page.getByRole("button", { name: "Lanjut", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Review informasi" })).toBeVisible();
  await page.getByRole("checkbox").check();
  await page.getByRole("button", { name: /Lanjut ke pembuatan/ }).click();
  await expect(page.getByText(/ID investigasi dibuat oleh server/)).toBeVisible();
  await page.getByRole("button", { name: "Buat investigasi", exact: true }).click();
  await expect(page.getByText(/ID dari server/)).toBeVisible();
  await expect(page.locator("code").first()).toContainText("INV-");
  await page.screenshot({ path: "artifacts/page-17-wizard-result.png", fullPage: true });
});
