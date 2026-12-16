import { chromium } from "@playwright/test";

const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 390, height: 844 } });
await page.goto("http://127.0.0.1:8000/app");
await page.waitForTimeout(1500);
const info = await page.evaluate(() => {
  const vw = window.innerWidth;
  const docW = document.documentElement.scrollWidth;
  const offenders = [];
  document.querySelectorAll("*").forEach((el) => {
    const r = el.getBoundingClientRect();
    if (r.right > vw + 1 || r.width > vw + 1) {
      offenders.push({
        tag: el.tagName.toLowerCase(),
        cls: (el.className && String(el.className).slice(0, 120)) || "",
        text: (el.textContent || "").trim().slice(0, 80),
        right: Math.round(r.right),
        width: Math.round(r.width),
      });
    }
  });
  return { vw, docW, offenders: offenders.slice(0, 15) };
});
console.log(JSON.stringify(info, null, 2));
await browser.close();
