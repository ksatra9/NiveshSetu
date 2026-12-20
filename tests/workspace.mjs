import { chromium } from "playwright";
import assert from "node:assert/strict";
const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1440, height: 960 } });
page.setDefaultTimeout(20000);
const failures = [];
page.on("pageerror", (e) => failures.push(e.message));
page.on("console", (e) => {
  if (e.type() === "error") failures.push(e.text().slice(0, 130));
});
page.on("response", (r) => {
  if (r.status() >= 400)
    failures.push(r.url().split("?")[0] + " " + r.status());
});
const button = (name) =>
  page.getByRole("button", { name, exact: true }).first();
const navigate = async (path) => {
  await page
    .locator('aside a[href="/' + path + '"]')
    .first()
    .click();
  await page.waitForURL("**/" + path);
  console.log(path);
};
const waitFor = async (path, fn) => {
  const res = page.waitForResponse((r) => r.url().endsWith("/api/" + path));
  await fn();
  const r = await res;
  assert.ok(r.ok(), path + " " + r.status());
  if (path === "chat/stream") {
    await button("Record voice").waitFor()
    return
  }
  return r.json();
};
try {
  await page.goto("http://127.0.0.1:5173/");
  await page.getByText("My money", { exact: true }).click();
  const data = await waitFor("workspace", () => button("Enter demo").click());
  assert.ok(data.readiness.latest.readiness_score > 0);
  await page.getByText("Readiness score", { exact: true }).first().waitFor();
  await navigate("learn-investing")
  await waitFor("workspace/reading",()=>button("Mark as complete").click())
  await navigate("compare-options")
  await navigate("digital-twin");
  await page.getByTitle("Job loss for two months").click();
  await page.getByLabel("Duration (months)").fill("3");
  const scenario = await waitFor("workspace/scenario", () =>
    button("Run simulation").click(),
  );
  assert.equal(scenario.simulation_results.months.length, 3);
  await navigate("shadow-investment");
  const shop = "Virtual test " + Date.now();
  async function add(amount = "47") {
    await page.locator('[name="merchant"]').fill(shop);
    await page.getByLabel("Amount (₹)", { exact: true }).first().fill(amount);
    return waitFor("dashboards/analytics/transactions", () =>
      button("Add transaction").click(),
    );
  }
  const first = await add();
  assert.equal(first.inserted_count, 1);
  assert.equal(
    first.transactions.find((t) => t.merchant_name === shop)
      .virtual_roundup_amount,
    3,
  );
  await page.getByText("Transaction recorded", { exact: true }).waitFor();
  const initial = data.wallet.wallet.virtual_cash_balance;
  const checkCash = async (value) => {
    const formatted = value.toLocaleString("en-IN", {minimumFractionDigits: 2, maximumFractionDigits: 2});
    await page.getByText("Balance ₹" + formatted, {exact:true}).waitFor();
  };
  await checkCash(initial - 44);
  assert.equal((await add()).inserted_count, 1);
  await checkCash(initial - 88);
  await page.getByLabel("Operation").selectOption("deposit");
  await page.getByLabel("Virtual amount").fill("12000");
  await waitFor("dashboards/shadow-wallet/deposit", () => button("Confirm virtual entry").click());
  await checkCash(initial - 88 + 12000);
  await add("5000");
  await checkCash(initial - 88 + 7000);
  await add("6000");
  await checkCash(initial - 88 + 1000);
  await page.reload();
  await checkCash(initial - 88 + 1000);
  await page.getByLabel("Amount (₹)", {exact:true}).first().fill("99999999");
  assert.ok(await button("Add transaction").isDisabled());
  await page.getByLabel("Payment source").selectOption("external");
  await add();
  await checkCash(initial - 88 + 1003);
  await navigate("adaptive-sip");
  const plan = await waitFor("dashboards/adaptive-sip/compute", () =>
    button("Update profile & compare").click(),
  );
  assert.ok(
    plan.latest_calculation.adaptive_sip_amount <=
      plan.latest_calculation.available_surplus,
  );
  await navigate("analytics");
  await page.getByText("Recorded spending by category").waitFor();
  await navigate("ai-companion");
  async function ask(q) {
    const input = page.getByRole("textbox", { name: "Message", exact: true });
    await input.fill(q);
    await waitFor("chat/stream", () => button("Send").click());
  }
  await ask("What is my financial readiness?");
  await page.locator(".answer").last().getByText(String(data.readiness.latest.readiness_score)+"/100",{exact:true}).waitFor()
  await ask("Simulate a 30% crash on 10000");
  await page.locator(".resultBlock svg").first().waitFor();
  await ask("Test my financial knowledge with five questions");
  for (let i = 0; i < 5; i++) {
    const card = page.locator(".resultBlock").last();
    await card.getByText((i+1)+"/5",{exact:true}).waitFor()
    if (await card.locator("input").count()) await card.locator("input").fill("10");
    const reply = await waitFor("chat/action", () =>
      card.locator("button").first().click(),
    );
    assert.equal(reply.tool_calls[0].status, "completed");
  }
  await page.getByText(/Final quiz score/).last().waitFor()
  await page.reload();
  await page.locator(".resultBlock svg").first().waitFor();
  await page.setViewportSize({ width: 390, height: 844 });
  await page.waitForTimeout(600);
  assert.ok(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth + 2,
    ),
    "mobile overflow",
  );
  assert.deepEqual(failures, []);
  console.log(
    "PASS session, dashboards, deduplication, chat, quiz, reload, mobile",
  );
} catch (e) {
  console.log(failures, (await page.locator("body").innerText()).slice(-600));
  throw e;
} finally {
  await browser.close();
}
