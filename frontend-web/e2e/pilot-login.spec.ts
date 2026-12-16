import { expect, test } from "@playwright/test";

// Runs only against a pilot server: PW_PILOT=1 PW_BASE_URL=... PW_PILOT_USER/PASS=...
const enabled = process.env.PW_PILOT === "1";
const USER = process.env.PW_PILOT_USER ?? "";
const PASS = process.env.PW_PILOT_PASS ?? "";
const GENERIC_ERROR = "Username atau password salah";

test.describe("pilot login", () => {
  test.skip(!enabled, "set PW_PILOT=1 and point PW_BASE_URL at a pilot server");

  async function login(page: import("@playwright/test").Page) {
    await page.goto("/app");
    await page.getByLabel("Username").fill(USER);
    await page.getByLabel("Password").fill(PASS);
    await page.getByRole("button", { name: "Masuk" }).click();
  }

  test("login gate shown and demo identity absent", async ({ page }) => {
    await page.goto("/app");
    await expect(page.getByRole("heading", { name: "Masuk ke mode pilot" })).toBeVisible();
    await expect(page.getByText("Simulated demo identity")).toHaveCount(0);
    await page.goto("/app/documents");
    await expect(page.getByRole("heading", { name: "Masuk ke mode pilot" })).toBeVisible();
  });

  test("wrong password and unknown user share one generic error", async ({ page }) => {
    await page.goto("/app");
    await page.getByLabel("Username").fill(USER);
    await page.getByLabel("Password").fill("definitely-wrong-password");
    await page.getByRole("button", { name: "Masuk" }).click();
    await expect(page.getByText(GENERIC_ERROR)).toBeVisible();
    const knownText = await page.getByText(GENERIC_ERROR).textContent();

    await page.getByLabel("Username").fill("unknown.user");
    await page.getByLabel("Password").fill("definitely-wrong-password");
    await page.getByRole("button", { name: "Masuk" }).click();
    await expect(page.getByText(GENERIC_ERROR)).toBeVisible();
    const unknownText = await page.getByText(GENERIC_ERROR).textContent();

    expect(unknownText).toBe(knownText);
    await expect(page.getByRole("heading", { name: "Masuk ke mode pilot" })).toBeVisible();
  });

  test("valid login shows server identity and survives reload", async ({ page }) => {
    await login(page);
    await expect(page.getByRole("heading", { name: "Ringkasan" })).toBeVisible();
    await expect(page.getByText("Pilot session")).toBeVisible();
    await expect(page.getByText(USER, { exact: true })).toBeVisible();
    await page.reload();
    await expect(page.getByRole("heading", { name: "Ringkasan" })).toBeVisible();
    await expect(page.getByText("Pilot session")).toBeVisible();
  });

  test("logout clears the session and protects routes", async ({ page }) => {
    await login(page);
    await expect(page.getByText("Pilot session")).toBeVisible();
    await page.getByRole("button", { name: "Keluar" }).click();
    await expect(page.getByRole("heading", { name: "Masuk ke mode pilot" })).toBeVisible();
    await page.goto("/app/documents");
    await expect(page.getByRole("heading", { name: "Masuk ke mode pilot" })).toBeVisible();
  });
});
