import { spawn } from "node:child_process";
import { existsSync } from "node:fs";
import { resolve } from "node:path";
import { createServer } from "vite";
import { setTimeout as wait } from "node:timers/promises";
const pythonCandidates = process.platform === "win32"
  ? ["backend/.venv/Scripts/python.exe", ".venv/Scripts/python.exe"]
  : ["backend/.venv/bin/python", ".venv/bin/python"];
const python = pythonCandidates.map((candidate) => resolve(candidate)).find(existsSync);
if (!python)
  throw Error("Create a Python virtualenv at .venv/ or backend/.venv/ and install backend/requirements.txt.");
const health = "http://127.0.0.1:8000/api/health/ready";
if (await fetch(health).catch(() => null))
  throw Error("Port 8000 is occupied.");
if (process.argv.includes("--ai")) {
  process.env.LIVE_AI = "true";
  process.env.DEMO_MODE ??= "false";
} else {
  process.env.LIVE_AI ??= "false";
  process.env.DEMO_MODE ??= "true";
}
const api = spawn(
  python,
  [
    "-m",
    "uvicorn",
    "app.main:app",
    "--host",
    "127.0.0.1",
    "--port",
    "8000",
    "--no-access-log",
  ],
  { cwd: "backend", stdio: "inherit" },
);
let server;
function stop(code = 0) {
  api.kill();
  server?.close();
  process.exit(code);
}
process.on("SIGINT", () => stop());
process.on("SIGTERM", () => stop());
api.on("exit", () => stop(1));
try {
  let ready;
  for (let i = 0; i < 60; i++) {
    await wait(500);
    ready = await fetch(health, { signal: AbortSignal.timeout(5000) }).catch(
      () => null,
    );
    if (ready) break;
  }
  if (!ready?.ok)
    throw Error(
      "Backend unavailable. Check database schema or enable DEMO_MODE=true.",
    );
  process.env.VITE_INTELLIGENCE_API_URL = "/api";
  server = await createServer({
    server: { host: "127.0.0.1", port: 5173, strictPort: true },
  });
  await server.listen();
  console.log("Health", health, "Application http://127.0.0.1:5173/");
} catch (error) {
  console.error(error.message);
  stop(1);
}
