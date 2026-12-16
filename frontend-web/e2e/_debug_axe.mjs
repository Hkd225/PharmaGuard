import { chromium } from "@playwright/test";
import { readFileSync } from "node:fs";

const source = readFileSync("node_modules/axe-core/axe.min.js", "utf8");
const browser = await chromium.launch();
const page = await browser.newPage();
for (const path of ["/app", "/app/investigations", "/app/demo", "/app/help", "/app/settings"]) {
  await page.goto("http://127.0.0.1:8000" + path);
  await page.waitForTimeout(1200);
  await page.addScriptTag({ content: source });
  const res = await page.evaluate(async () => {
    return await window.axe.run(document, { runOnly: ["color-contrast"] });
  });
  console.log("PAGE", path);
  for (const v of res.violations) {
    for (const n of v.nodes.slice(0, 6)) {
      console.log("  TARGET:", JSON.stringify(n.target));
      console.log("   ", (n.failureSummary || "").replace(/\n/g, " ").slice(0, 180));
    }
  }
}
await browser.close();
