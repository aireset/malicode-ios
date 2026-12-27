// Exercise the mobile pairing contract against a disposable local MaliCode CLI.
// Do not use the harness event recorder: it records request paths and bodies.
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { randomBytes } from "node:crypto";
import { mkdtemp, rm, access } from "node:fs/promises";
import { tmpdir } from "node:os";
import path from "node:path";
import { createInterface } from "node:readline";

if (process.argv.length !== 3) {
  throw new Error("Usage: node scripts/scenario-harness/check-pairing.mjs <MaliCode checkout>");
}

const cli = path.resolve(process.argv[2], "packages/cli");
await access(path.join(cli, "src/index.ts"));
const home = await mkdtemp(path.join(tmpdir(), "malicode-pairing-"));
const password = randomBytes(32).toString("base64url");
const child = spawn("bun", ["src/index.ts", "serve", "--stdio", "--hostname", "127.0.0.1", "--port", "0"], {
  cwd: cli,
  stdio: ["pipe", "pipe", "ignore"],
  timeout: 60_000,
  env: {
    PATH: process.env.PATH,
    HOME: home,
    XDG_CONFIG_HOME: path.join(home, "config"),
    XDG_DATA_HOME: path.join(home, "data"),
    XDG_STATE_HOME: path.join(home, "state"),
    XDG_CACHE_HOME: path.join(home, "cache"),
    OPENCODE_DISABLE_AUTOUPDATE: "1",
    OPENCODE_DISABLE_MODELS_FETCH: "1",
    OPENCODE_SERVER_PASSWORD: password,
  },
});
const closed = new Promise((resolve) => child.once("close", resolve));
child.on("error", () => console.error("Cannot start Bun. Check PATH and the MaliCode checkout."));

async function check(origin) {
  async function request(route, credential, method = "GET") {
    const headers = { accept: "application/json" };
    if (credential) headers.authorization = "Basic " + Buffer.from("opencode:" + credential).toString("base64");
    return fetch(new URL(route, origin), { method, headers, redirect: "error", signal: AbortSignal.timeout(10_000) });
  }

  const info = await request("/api/info", password);
  assert.equal(info.status, 200, "Password sign-in");
  assert.equal((await info.json()).pid, child.pid, "Must be the disposable server");
  const pairing = await request("/api/pair", password, "POST");
  assert.equal(pairing.status, 200, "Create pairing code");
  const { code } = await pairing.json();
  assert.ok(typeof code === "string" && /^[a-zA-Z0-9_-]+$/.test(code), "Code must match PairingQRPayload");
  const route = "/auth/connect/" + code;
  const redeemed = await request(route);
  assert.equal(redeemed.status, 200, "JSON redemption");
  const { token } = await redeemed.json();
  assert.ok(typeof token === "string" && token.length > 0, "Expected a session token");
  assert.equal((await request(route)).status, 401, "Single-use code");
  assert.equal((await request("/api/info", token)).status, 200, "Paired connection");
  assert.equal((await request("/api/info", password)).status, 200, "Password still works after pairing");
}

try {
  const lines = createInterface({ input: child.stdout });
  const { value } = await lines[Symbol.asyncIterator]().next();
  assert.ok(value, "Server failed to start. Check Bun and the installed CLI dependencies.");
  const origin = new URL(JSON.parse(value).url);
  assert.ok(origin.protocol === "http:" && origin.hostname === "127.0.0.1" && origin.port, "Expected local server");
  await check(origin);
} finally {
  child.stdin.end();
  await closed;
  await rm(home, { recursive: true, force: true });
}
assert.equal(child.exitCode, 0, "Server did not exit cleanly");
console.log("MaliCode V2 passed: password, one-time code, paired connection, password fallback.");
