// Explicit live smoke test. Uses a generated fixture and Chromium's synthetic capture.
import { chromium } from "playwright";
import { mkdtemp, writeFile, unlink, rmdir } from "node:fs/promises";
import { tmpdir } from "node:os";
import path from "node:path";
import assert from "node:assert/strict";
const base = "http://127.0.0.1:5173";
async function post(route, body, headers = {}) {
  const response = await fetch(base + "/api/" + route, {
    method: "POST",
    headers: { "content-type": "application/json", ...headers },
    body: JSON.stringify(body),
  });
  assert.ok(response.ok, route + " " + response.status);
  return response.json();
}
const { access_token } = await post("auth/demo", {});
const { audio } = await post(
  "workspace/speak",
  { text: "What is my financial readiness score?", language: "en" },
  { Authorization: "Bearer " + access_token },
);
const folder = await mkdtemp(path.join(tmpdir(), "nivesh-"));
const file = path.join(folder, "question.wav");
await writeFile(file, Buffer.from(audio, "base64"));
const browser = await chromium.launch({
  args: [
    "--use-fake-device-for-media-stream",
    "--use-fake-ui-for-media-stream",
    "--use-file-for-fake-audio-capture=" + file,
  ],
});
try {
  const page = await browser.newPage();
  page.setDefaultTimeout(90000);
  await page.goto(base + "/ai-companion");
  await page.getByText("Enter demo").click();
  await page.getByText("Record voice").click();
  await page.getByText("Stop recording").waitFor();
  await page.waitForTimeout(4800);
  const [stt] = await Promise.all([
    page.waitForResponse((r) => r.url().endsWith("/workspace/listen")),
    page.getByText("Stop recording").click(),
  ]);
  assert.equal(stt.status(), 200);
  const question = (await stt.json()).text;
  console.log("Transcribed synthetic question", question);
  assert.match(question, /readiness/i);
  const [chat] = await Promise.all([
    page.waitForResponse((r) => r.url().endsWith("/chat/stream")),
    page.getByRole("button", { name: "Send", exact: true }).click(),
  ]);
  const reply = JSON.parse(
    (await chat.text()).split("event: message_complete\ndata: ")[1],
  );
  console.log(
    "Live Gemini",
    reply.used_live_gemini,
    reply.tool_calls.map((t) => [t.name, t.status]),
  );
  await page
    .getByRole("button", { name: "Listen", exact: true })
    .last()
    .click();
  await page.getByText("Stop audio").waitFor({ timeout: 25000 });
  console.log("Playback started");
  assert.ok(
    reply.used_live_gemini &&
      reply.tool_calls.some(
        (t) => t.name === "get_financial_readiness" && t.status === "completed",
      ),
  );
} finally {
  await browser.close();
  await unlink(file);
  await rmdir(folder);
}
