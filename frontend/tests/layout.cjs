const { chromium } = require("playwright-core");
const assert = require("node:assert/strict");
const path = require("node:path");
const os = require("node:os");
(async () => {
  const browser = await chromium.launch({ channel: "msedge" });
  try {
    const p = await browser.newPage();
    const errors = [];
    p.on("pageerror", (e) => errors.push(e.message));
    p.setDefaultTimeout(5500);
    for (const route of [
      "ai-companion",
      "financial-readiness",
      "learn-investing",
      "compare-options",
      "digital-twin",
      "adaptive-sip",
      "shadow-investment",
      "analytics",
    ]) {
      await p.goto("http://127.0.0.1:5173/" + route);
      await p.locator("main .card").first().waitFor();
      await p.evaluate(() => document.fonts.ready);
      for (const width of [1366, 768, 390, 320, 1024]) {
        await p.setViewportSize({ width, height: 880 });
        await p.waitForTimeout(width === 1366 ? 750 : 150);
        const overflow = await p.evaluate(
          () => document.body.scrollWidth - innerWidth,
        );
        if (overflow > 0) errors.push([route, width, overflow]);
        if ([1366, 390].includes(width))
          await p.screenshot({
            path: path.join(os.tmpdir(), "setu-" + route + width + ".png"),
          });
      }
      console.log(route);
    }
    assert.deepEqual(errors, []);
  } finally {
    await browser.close();
  }
})();
