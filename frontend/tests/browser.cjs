const { chromium } = require("playwright-core");
const assert = require("node:assert/strict");
(async () => {
  const browser = await chromium.launch({ channel: "msedge" });
  try {
    const p = await browser.newPage({ viewport: { width: 1366, height: 850 } });
    p.setDefaultTimeout(5000);
    p.setDefaultNavigationTimeout(20000);
    p.on("pageerror", console.error);
    p.on("request", (r) => {
      if (
        !r.url().startsWith("http://127.0.0.1") &&
        !r.url().startsWith("data:")
      )
        console.log(r.url().slice(0, 60));
    });
    const click = (name) =>
      p.getByRole("button", { name, exact: true }).click();
    const field = (name, val) => p.getByLabel(name).first().fill(val);
    const check = async () =>
      console.log(
        await p.locator("h1").innerText(),
        await p.evaluate(() => document.body.scrollWidth - innerWidth),
      );
    await p.goto("http://127.0.0.1:5173/");
    await check();
    await p.waitForTimeout(650);
    await p.screenshot({ path: process.env.TEMP + "/wide.png" });
    await click("Edit demo profile");
    await field("Monthly income", "0");
    await field("Essential expenses", "0");
    await click("Save changes");
    await p.getByText("N/A", { exact: true }).first().waitFor();
    await p.goto("http://127.0.0.1:5173/adaptive-sip");
    await p.getByText("-₹11,000", { exact: true }).waitFor();
    await click("Edit demo profile");
    await click("Reset demo data");
    await p.getByText("₹9,000", { exact: true }).first().waitFor();
    console.log("profile pass");
    await p.setViewportSize({ width: 390, height: 844 });
    await click("Open navigation");
    await click("Close");
    for (const path of [
      "financial-readiness",
      "learn-investing",
      "compare-options",
      "digital-twin",
      "shadow-investment",
      "adaptive-sip",
      "analytics",
      "ai-companion",
    ]) {
      await click("Open navigation");
      await p.locator('dialog a[href="/' + path + '"]').click();
      await p.waitForURL("**/" + path);
      await p.reload();
      await check();
      await p.getByText("Loading dashboard…").waitFor({ state: "hidden" });
      await p.waitForTimeout(200);
      await check();
      if (await p.evaluate(() => document.body.scrollWidth > innerWidth))
        throw Error(path);
      if (path === "financial-readiness")
        await p.screenshot({ path: process.env.TEMP + "/phone.png" });
      if (path === "learn-investing") {
        await click("I might lose money");
        await p
          .getByText("Risk, returns and liquidity", { exact: true })
          .filter({ visible: true })
          .first()
          .waitFor();
        await click("Mark as complete");
        await p.reload();
        await p.getByText("1 of 10 lessons completed").waitFor();
        await click("Resume learning");
        await click("A guaranteed profit");
        await p.getByText(/The answer is/).waitFor();
        for (const choice of [
          "Both gold and mutual fund units",
          "Withdrawal rules, timing and charges",
          "The pressure and promise are warning signs",
        ]) {
          await click("Next question");
          await click(choice);
        }
        await p.getByText(/Final score 3 out of 4/).waitFor();
        await click("Retry quiz");
        await p.getByText(/Question 1 of 4/).waitFor();
        await click("Reset progress");
        await click("Clear lessons");
        await p.reload();
        await p.getByText("0 of 10 lessons completed").waitFor();
      }
      if (path === "compare-options") {
        assert.equal(await p.locator(".product").count(), 3);
        await click("Access to money");
        assert.equal(await p.locator(".product section").count(), 6);
        await click("All details");
        assert.equal(await p.locator(".product section").count(), 21);
        await p.getByText("When will I need the money?").click();
        await p.getByText(/Compare your deadline/).waitFor();
      }
      if (path === "digital-twin") {
        const before = await p.locator(".comparisonRows b").first().innerText();
        await p
          .getByRole("button", { name: /What if the market falls/ })
          .click();
        assert.equal(
          await p.locator(".comparisonRows b").last().innerText(),
          "₹80,000",
        );
        assert.equal(
          await p.locator(".comparisonRows b").first().innerText(),
          before,
        );
        await p.getByText(/Hypothetical market loss of ₹20,000/).waitFor();
        await field("Virtual investment", "20000");
        await click("Run simulation");
        assert.equal(
          await p.locator(".comparisonRows b").last().innerText(),
          "₹16,000",
        );
        await p
          .getByRole("button", { name: /What if my income stops/ })
          .click();
        await p.getByText(/Uncovered expenses/).waitFor();
        await click("Reset");
        await field("Market decline (%)", "20");
        await click("Run simulation");
        await p
          .locator(".comparisonRows b")
          .last()
          .getByText("₹40,000")
          .waitFor();
        assert.match(
          await p.locator(".comparisonRows b").first().innerText(),
          /₹58,000/,
        );
      }
      if (path === "shadow-investment") {
        await field("Merchant", "Test");
        await field("Amount", "101.25");
        await click("Add transaction");
        await p.getByText("₹8.75", { exact: true }).waitFor();
        await p.getByLabel("Filter by category").selectOption("Dining");
        assert.equal(await p.locator("tbody").getByText("Test").count(), 0);
      }
      if (path === "adaptive-sip") {
        await p.getByLabel(/Simulate/).uncheck();
        await field("Fixed monthly contribution", "1500");
        await field("Months (3–60)", "6");
        await click("Update profile & compare");
        assert.equal(await p.locator("tbody tr").count(), 6);
        assert.equal(
          await p.locator(".stats strong").first().innerText(),
          "₹9,000",
        );
      }
      if (path === "analytics") {
        await click("3 months");
        const [file] = await Promise.all([
          p.waitForEvent("download"),
          click("Download CSV"),
        ]);
        const csv = require("node:fs").readFileSync(await file.path(), "utf8");
        assert.match(csv, /Apr,/);
        assert.doesNotMatch(csv, /Jan,/);
      }
      if (path === "ai-companion") {
        await click("What is the difference between an FD and a mutual fund?");
        await p.getByText(/A bank fixed deposit/).waitFor();
        await p.locator(".answer a[href='/compare-options']").waitFor();
        await click("What is a SIP?");
        await p.getByText(/SIP means/).waitFor();
        await field("Message", "what happens in a market downturn");
        await p.getByLabel("Message", { exact: true }).press("Enter");
        await p.locator(".calcResult").waitFor();
        await p.reload();
        await p.locator(".calcResult").waitFor();
        await click("New chat");
        await click("Cancel");
        await click("New chat");
        await click("Clear conversation");
        await p.reload();
        await p.locator(".welcome").waitFor();
        await click("Try a short quiz");
        await click("Separate cash");
        await field("Message", "test");
        await click("Send");
        await p.getByText(/Live AI is not/).waitFor();
        const simulator = p.locator("#crisis");
        const results = simulator.locator(".cs-results");
        const cash = simulator.locator(".cs-stat");
        const initial = await cash.allTextContents();
        assert.equal(initial.length, 4);
        assert.equal(
          await simulator.getByText("Data connection pending").count(),
          4,
        );
        assert.match(await results.innerText(), /₹61,600/);
        for (const width of [1366, 320, 390]) {
          await p.setViewportSize({ width, height: 900 });
          await simulator.evaluate((el) => el.scrollIntoView());
          assert.equal(
            await p.evaluate(() => document.body.scrollWidth > innerWidth),
            false,
          );
          await p.screenshot({
            path: process.env.TEMP + "/nivesh-crisis-" + width + ".png",
          });
        }
        await click("Global financial crisis · 2008");
        await p.getByText(/Historical data connection pending/).waitFor();
        assert.equal(await results.count(), 0);
        await click("Custom decline");
        await click("30%");
        assert.match(await results.innerText(), /₹70,000/);
        await field("Hypothetical decline (%)", "12.5");
        assert.match(await results.innerText(), /₹87,500/);
        assert.deepEqual(await cash.allTextContents(), initial);
        for (const val of ["", "-10", "100000000"]) {
          await field("Hypothetical starting investment", val);
          await simulator.getByRole("alert").waitFor();
          assert.doesNotMatch(await results.innerText(), /₹|NaN/);
        }
        await field("Hypothetical starting investment", "0");
        assert.match(await results.innerText(), /₹0/);
        await field("Hypothetical starting investment", "100000");
        await field("Hypothetical decline (%)", "101");
        await simulator.getByRole("alert").waitFor();
        await click("40%");
        await click("Stay invested");
        await p.getByText(/A past recovery/).waitFor();
        await click("Continue hypothetical monthly contributions");
        await p.getByText(/Regular contributions buy/).waitFor();
        await click("3 months");
        assert.match(await cash.last().innerText(), /₹68,000/);
        await click("Medical expense");
        assert.match(await cash.nth(2).innerText(), /₹29,000/);
        await click("Custom expense");
        await field("Unexpected expense", "50000");
        assert.match(await cash.last().innerText(), /₹1,000/);
        await click("Edit cash assumptions");
        await field("Emergency savings", "50000");
        await click("Save changes");
        assert.match(await cash.nth(2).innerText(), /₹9,000/);
        await p.getByText(/Live AI is not/).waitFor();
        console.log("Crisis simulator passed");
      }
    }
    console.log("passed");
  } finally {
    await browser.close();
  }
})();
