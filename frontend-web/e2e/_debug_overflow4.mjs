import { chromium } from "@playwright/test";

const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 390, height: 844 } });
await page.goto("http://127.0.0.1:8000/app");
await page.waitForTimeout(1200);
const info = await page.evaluate(() => {
  const nowrap = [];
  document.querySelectorAll("main *").forEach((el) => {
    const cs = getComputedStyle(el);
    if (cs.whiteSpace === "nowrap" || cs.whiteSpace === "pre") {
      const r = el.getBoundingClientRect();
      if (r.width > 120) {
        nowrap.push({ tag: el.tagName, cls: String(el.className).slice(0, 50), w: Math.round(r.width), text: (el.textContent || "").trim().slice(0, 60) });
      }
    }
  });
  return nowrap.sort((a, b) => b.w - a.w).slice(0, 8);
});
console.log(JSON.stringify(info, null, 2));
await browser.close();
