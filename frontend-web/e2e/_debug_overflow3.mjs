import { chromium } from "@playwright/test";

const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 390, height: 844 } });
await page.goto("http://127.0.0.1:8000/app");
await page.waitForTimeout(1200);
const info = await page.evaluate(() => {
  const main = document.querySelector("main");
  const rect = (el) => (el ? Math.round(el.getBoundingClientRect().width) : null);
  const rows = [];
  if (main) {
    rows.push({ what: "main", width: rect(main) });
    let el = main;
    for (let i = 0; i < 4 && el; i++) {
      el = el.firstElementChild;
      rows.push({ what: `${i}:${el?.tagName}.${el?.className?.toString().slice(0, 60)}`, width: rect(el) });
    }
  }
  const wide = [];
  main?.querySelectorAll("*").forEach((el) => {
    const r = el.getBoundingClientRect();
    if (r.width > 360) {
      wide.push({ tag: el.tagName, cls: String(el.className).slice(0, 60), w: Math.round(r.width) });
    }
  });
  return { rows, wide: wide.slice(0, 10) };
});
console.log(JSON.stringify(info, null, 2));
await browser.close();
