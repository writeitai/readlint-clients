import assert from "node:assert/strict";
import { test } from "node:test";
import { mkdtemp, chmod, writeFile, symlink, unlink, rm } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { credentialsPath, saveCredentials, loadCredentials, login } from "../dist/auth.js";
import { Readlint } from "../dist/index.js";
test("saved credentials reject expired, wrong-origin, readable and symlink files", async () => {
  const temporary = await mkdtemp(join(tmpdir(), "readlint-auth-"));
  const home = process.env.HOME, config = process.env.XDG_CONFIG_HOME;
  process.env.HOME = temporary; process.env.XDG_CONFIG_HOME = temporary;
  try {
    await saveCredentials("https://readlint.com", "rlk_shared", 60);
    assert.equal(await loadCredentials("https://readlint.com"), "rlk_shared");
    await assert.rejects(loadCredentials("https://other.example"), {code: "authentication_required"});
    // A login saved for the website host works on the API host, not the reverse.
    assert.equal(await loadCredentials("https://api.readlint.com"), "rlk_shared");
    await saveCredentials("https://api.readlint.com", "rlk_shared", 60);
    await assert.rejects(loadCredentials("https://readlint.com"), {code: "authentication_required"});
    await assert.rejects(loadCredentials("https://other.example"), {code: "authentication_required"});
    await writeFile(credentialsPath(), JSON.stringify({access_token: "rlk_shared", expires_at: Date.now() / 1000 + 60}), {mode: 0o600});
    for (const other of ["https://other.example", "https://readlint.com", "https://api.readlint.com"]) await assert.rejects(loadCredentials(other), {code: "authentication_required"});
    await saveCredentials("https://readlint.com", "rlk_shared", 60);
    await chmod(credentialsPath(), 0o644);
    await assert.rejects(loadCredentials("https://readlint.com"), {code: "authentication_required", message: /npx readlint\.com login/});
    await saveCredentials("https://readlint.com", "rlk_shared", -1);
    await assert.rejects(loadCredentials("https://readlint.com"), {code: "authentication_required"});
    const target = join(temporary, "target");
    await writeFile(target, JSON.stringify({api: "https://readlint.com", access_token: "rlk_shared", expires_at: Date.now() / 1000 + 60}), {mode: 0o600});
    await unlink(credentialsPath()); await symlink(target, credentialsPath());
    await assert.rejects(loadCredentials("https://readlint.com"), {code: "authentication_required"});
  } finally {
    if (home === undefined) delete process.env.HOME; else process.env.HOME = home;
    if (config === undefined) delete process.env.XDG_CONFIG_HOME; else process.env.XDG_CONFIG_HOME = config;
    await rm(temporary, {recursive: true, force: true});
  }
});

for (const status of [502, 503, 504]) {
  for (const outcome of ["success", "deadline", "access_denied", "invalid_grant", "expired_token", "other"]) {
    test(`device polling survives HTTP ${status} until ${outcome}`, async t => {
      const temporary = await mkdtemp(join(tmpdir(), "readlint-login-"));
      const home = process.env.HOME, config = process.env.XDG_CONFIG_HOME;
      process.env.HOME = temporary; process.env.XDG_CONFIG_HOME = temporary;
      let now = 0, codes = 0, shown = 0;
      const waits = [], polls = [];
      t.mock.method(performance, "now", () => now);
      t.mock.method(globalThis, "setTimeout", (callback, delay) => {
        waits.push(delay); now += delay; callback();
      });
      t.mock.method(console, "error", () => { shown++; });
      const client = new Readlint({fetch: async (url, options) => {
        assert.equal(options.headers.Authorization, undefined);
        if (url.endsWith("/code")) {
          codes++;
          return Response.json({
            device_code: "original_secret", user_code: "BCDF-GHJK",
            verification_uri_complete: "https://example.com/device", expires_in: 600, interval: 5,
          });
        }
        assert.ok(url.endsWith("/auth/device/token"));
        assert.equal(new URLSearchParams(options.body).get("device_code"), "original_secret");
        polls.push(now);
        if (polls.length === 1 || outcome === "deadline") return new Response("Temporarily unavailable", {status});
        if (polls.length === 2) return Response.json({error: "authorization_pending"}, {status: 400});
        if (polls.length === 3) return Response.json({error: "slow_down"}, {status: 400});
        if (outcome !== "success") return Response.json(
          {error: outcome === "other" ? "api_error" : outcome},
          {status: outcome === "other" ? 500 : status},
        );
        return Response.json({access_token: "rlk_test", expires_in: 3600, token_type: "Bearer"});
      }});
      try {
        if (outcome === "success") {
          await login(client);
          assert.equal(await loadCredentials(client.baseUrl), "rlk_test");
        } else {
          await assert.rejects(login(client), {
            code: outcome === "deadline" ? "expired_token" : outcome === "other" ? "api_error" : outcome,
          });
          await assert.rejects(loadCredentials(client.baseUrl), {code: "authentication_required"});
        }
        assert.equal(codes, 1);
        assert.equal(shown, 1);
        if (outcome === "deadline") {
          assert.equal(now, 600000);
          assert.deepEqual(polls, Array.from({length: 119}, (_, i) => (i + 1) * 5000));
          assert.deepEqual(waits, Array(120).fill(5000));
        } else {
          assert.deepEqual(polls, [5000, 10000, 15000, 25000]);
          assert.deepEqual(waits, [5000, 5000, 5000, 10000]);
        }
      } finally {
        if (home === undefined) delete process.env.HOME; else process.env.HOME = home;
        if (config === undefined) delete process.env.XDG_CONFIG_HOME; else process.env.XDG_CONFIG_HOME = config;
        await rm(temporary, {recursive: true, force: true});
      }
    });
  }
}
