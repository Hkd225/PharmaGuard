import { chromium } from "@playwright/test";

const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 390, height: 844 } });
await page.goto("http://127.0.0.1:8000/app");
await page.waitForTimeout(1200);
const info = await page.evaluate(() => {
  const vw = window.innerWidth;
  const base = document.documentElement.scrollWidth;
  const results = [];
  const candidates = [
    ["header", document.querySelector("header")],
    ["banner", document.querySelector("header > div:nth-child(2)")],
    ["main", document.querySelector("main")],
    ["footer", document.querySelector("footer")],
    ["aside", document.querySelector("aside")],
  ];
  for (const [name, el] of candidates) {
    if (!el) continue;
    const prev = el.style.display;
    el.style.display = "none";
    results.push({ name, without: document.documentElement.scrollWidth });
    el.style.display = prev;
  }
  return { vw, base, results };
});
console.log(JSON.stringify(info, null, 2));
await browser.close();
