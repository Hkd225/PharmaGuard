import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";

const ENV_BANNER = /SYNTHETIC DEMO ENVIRONMENT/;

test("dashboard loads with environment banner and no console errors", async ({ page }) => {
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(String(e)));
  page.on("console", (m) => {
    if (m.type() === "error") errors.push(m.text());
  });
  await page.goto("/app");
  await expect(page.getByText("PHARMAGUARD AI").first()).toBeVisible();
  await expect(page.getByText(ENV_BANNER)).toBeVisible();
  await expect(page.getByRole("heading", { name: "Ringkasan" })).toBeVisible();
  await page.screenshot({ path: "artifacts/01-dashboard.png", fullPage: true });
  expect(errors.filter((e) => !e.includes("favicon"))).toEqual([]);
});

test("navigation exposes every workspace", async ({ page }) => {
  await page.goto("/app");
  const nav = page.getByRole("navigation", { name: "Navigasi utama" });
  for (const label of [
    "Ringkasan", "Investigasi", "Dokumen", "Quality Review", "Audit",
    "Demo Center", "Help Center", "Pengaturan",
  ]) {
    await expect(nav.getByRole("link", { name: label, exact: true })).toBeVisible();
  }
  await nav.getByRole("link", { name: "Help Center" }).click();
  await expect(page.getByRole("heading", { name: "Help Center" })).toBeVisible();
  await page.screenshot({ path: "artifacts/02-help.png", fullPage: true });
});

test("all four demo scenarios reach their documented gate", async ({ page }) => {
  test.setTimeout(600_000);
  await page.goto("/app/demo");
  await expect(page.getByRole("heading", { name: "Demo Center" })).toBeVisible();
  await page.screenshot({ path: "artifacts/03-demo-center.png", fullPage: true });

  const expected: Record<string, string> = {
    "DEMO-01": "SUFFICIENT_EVIDENCE",
    "DEMO-02": "INSUFFICIENT_EVIDENCE",
    "DEMO-03": "NO_DEVIATION_DETECTED",
    "DEMO-04": "INSUFFICIENT_EVIDENCE",
  };
  for (const [id, gate] of Object.entries(expected)) {
    await page.getByRole("button", { name: `Jalankan ${id}` }).click();
    const result = page.getByTestId(`demo-result-${id}`);
    await expect(result).toContainText(gate, { timeout: 240_000 });
    await expect(result).toContainText(/Sesuai ekspektasi|Berbeda dari ekspektasi/);
  }
  await page.screenshot({ path: "artifacts/04-demo-results.png", fullPage: true });
});

test("investigation workspace renders evidence, RCA, CAPA and report sections", async ({ page }) => {
  test.setTimeout(600_000);
  await page.goto("/app/investigations");
  await expect(page.getByRole("heading", { name: "Investigasi" })).toBeVisible();
  const firstRow = page.locator("tbody tr").first();
  await expect(firstRow).toBeVisible();
  await firstRow.getByRole("link").first().click();

  await expect(page.getByRole("heading", { name: "Alur analisis 9 tahap" })).toBeVisible();
  for (const tab of ["Kronologi", "Bukti", "RCA", "CAPA", "Laporan", "Konflik & Coverage", "Riwayat"]) {
    await page.getByRole("tab", { name: tab }).click();
  }
  await page.screenshot({ path: "artifacts/05-investigation.png", fullPage: true });
});

test("documents page lists library and upload control", async ({ page }) => {
  await page.goto("/app/documents");
  await expect(page.getByRole("heading", { name: "Dokumen", exact: true, level: 1 })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Unggah dokumen", level: 2 })).toBeVisible();
  await expect(page.getByLabel("Pilih dokumen")).toBeVisible();
  await page.screenshot({ path: "artifacts/06-documents.png", fullPage: true });
});

test("quality review page enforces role-aware approval controls", async ({ page }) => {
  await page.goto("/app/review");
  await expect(page.getByRole("heading", { name: "Human Review & Approval" })).toBeVisible();
  // No investigation selected -> no decision controls exist yet.
  await expect(page.getByRole("button", { name: "Setujui" })).toHaveCount(0);
  const selector = page.getByLabel("Investigasi untuk ditinjau");
  const optionCount = await selector.locator("option").count();
  expect(optionCount).toBeGreaterThan(1);
  await selector.selectOption({ index: 1 });
  // Demo identity defaults to investigator: approval must stay disabled.
  await expect(page.getByRole("button", { name: "Setujui" })).toBeDisabled();
  await expect(page.getByRole("button", { name: "Tolak" })).toBeDisabled();
  await page.screenshot({ path: "artifacts/07-review.png", fullPage: true });
});

test("mobile viewport has no horizontal page overflow", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/app");
  await expect(page.getByRole("heading", { name: "Ringkasan" })).toBeVisible();
  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth > window.innerWidth + 1,
  );
  expect(overflow).toBe(false);
  await page.screenshot({ path: "artifacts/08-mobile.png", fullPage: true });
});

test("responsive viewports render without horizontal overflow", async ({ page }) => {
  test.setTimeout(180_000);
  for (const [width, height] of [[1366, 768], [1024, 768], [768, 1024]] as const) {
    await page.setViewportSize({ width, height });
    await page.goto("/app");
    await expect(page.getByRole("heading", { name: "Ringkasan" })).toBeVisible();
    const overflow = await page.evaluate(
      () => document.documentElement.scrollWidth > window.innerWidth + 1,
    );
    expect(overflow, `${width}x${height}`).toBe(false);
    await page.screenshot({ path: `artifacts/viewport-${width}x${height}.png`, fullPage: true });
  }
});

test("no critical/serious accessibility violations on main pages", async ({ page }) => {
  test.setTimeout(180_000);
  const serious: string[] = [];
  for (const path of ["/app", "/app/investigations", "/app/demo", "/app/help", "/app/settings"]) {
    await page.goto(path);
    await page.waitForLoadState("networkidle");
    const results = await new AxeBuilder({ page }).analyze();
    for (const v of results.violations) {
      if (v.impact === "critical" || v.impact === "serious") {
        serious.push(`${path}: ${v.id} (${v.impact}) - ${v.help}`);
      }
    }
  }
  expect(serious, serious.join("\n")).toEqual([]);
});
