import assert from "node:assert/strict";
import test from "node:test";
import { Readlint, ReadlintError } from "../dist/index.js";
import { main } from "../dist/cli.js";
const id = "64dfbf5a-2016-41a0-ad7f-b6808929b5ae";
const label = "Agents can cancel plans";
const denial = {code: "agent_permission_disabled", message: `The account has turned off "${label}".`, action: `Ask the account owner to enable "${label}" in Settings → Agent permissions.`, settings_url: "/app/settings#agent-permissions", retryable: false};

test("financial writes are explicit and never automatically retried", async () => {
  for (const kind of ["order", "cancel", "start-now"]) for (const failure of ["timeout", 503, 403]) {
    let calls = 0;
    const client = new Readlint({apiKey: "key", fetch: async () => {
      calls++;
      if (failure === "timeout") throw new Error("PRIVATE_SECRET");
      return new Response(JSON.stringify({detail: denial}), {status: failure});
    }});
    await assert.rejects(kind === "order" ? client.confirmBillingOrder(id, {termsVersion: "2026-11-25", paidOrderConfirmed: true, idempotencyKey: id}) : kind === "cancel" ? client.cancelBillingPlan({idempotencyKey: id}) : client.startPaidPlanNow(id, {paidOrderConfirmed: true, idempotencyKey: id}), ReadlintError);
    assert.equal(calls, 1);
  }
  const client = new Readlint({apiKey: "key", fetch: async () => assert.fail("No unconfirmed request")});
  for (const value of [false, "true", 1, undefined]) {
    assert.throws(() => client.confirmBillingOrder(id, {termsVersion: "2026-11-25", paidOrderConfirmed: value, idempotencyKey: id}), TypeError);
    assert.throws(() => client.startPaidPlanNow(id, {paidOrderConfirmed: value, idempotencyKey: id}), TypeError);
  }
});

test("permission details accept only exact known fields and same-origin settings", async () => {
  for (const change of [{}, {message: "PRIVATE_SECRET"}, {action: "PRIVATE_SECRET"}, {settings_url: "https://evil.test/PRIVATE_SECRET"}, {retryable: true}]) {
    const client = new Readlint({apiKey: "key", baseUrl: "https://sandbox.readlint.com", fetch: async () => new Response(JSON.stringify({detail: {...denial, ...change}}), {status: 403})});
    await assert.rejects(client.cancelBillingPlan({idempotencyKey: id}), error => {
      if (!Object.keys(change).length) {
        assert.equal(error.code, "agent_permission_disabled");
        assert.equal(error.details.settings_url, "https://sandbox.readlint.com/app/settings#agent-permissions");
        assert.equal(error.details.retryable, false);
      } else { assert.equal(error.code, "api_error"); assert.deepEqual(error.details, {}); }
      assert.ok(!JSON.stringify(error).includes("PRIVATE_SECRET")); return true;
    });
  }
});

test("permission settings link uses the website for the API host", async () => {
  const client = new Readlint({apiKey: "key", fetch: async () => new Response(JSON.stringify({detail: denial}), {status: 403})});
  await assert.rejects(client.cancelBillingPlan({idempotencyKey: id}), error => {
    assert.equal(error.details.settings_url, "https://readlint.com/app/settings#agent-permissions"); return true;
  });
});

test("CLI cannot infer payment consent and preserves validated denials", async () => {
  const original = globalThis.fetch, log = console.log, err = console.error;
  let sent = 0; const output = [], diagnostics = [];
  globalThis.fetch = async () => { sent++; return new Response(JSON.stringify({detail: denial}), {status: 403}); };
  console.log = value => output.push(value); console.error = value => diagnostics.push(value);
  try {
    const common = ["--json", "--api-key", "rlk_PRIVATE_SECRET", "--idempotency-key", id];
    assert.equal(await main(["billing", "order", ...common, "--quote-id", id, "--terms-version", "2026-11-25"]), 1);
    assert.equal(await main(["billing", "order", ...common, "--quote-id", id, "--terms-version", "2026-11-25", "--yes"]), 1);
    assert.equal(await main(["billing", "cancel", "--json", "--api-key", "key", "--idempotency-key", "rlk_PRIVATE_SECRET"]), 1);
    assert.equal(sent, 0);
    assert.equal(await main(["billing", "cancel", ...common]), 1);
    const problem = JSON.parse(diagnostics.at(-1)).error;
    assert.equal(problem.code, "agent_permission_disabled"); assert.equal(problem.retryable, false);
    assert.equal(problem.idempotency_key, id); assert.equal(output.length, 0);
    assert.ok(!diagnostics.join("\n").includes("PRIVATE_SECRET"));
  } finally { globalThis.fetch = original; console.log = log; console.error = err; }
});

test("orders send startNow and explain start_now_required", async () => {
  const bodies = [];
  const client = new Readlint({apiKey: "key", fetch: async (url, options) => {
    bodies.push(JSON.parse(options.body));
    return new Response(JSON.stringify({detail: {code: "start_now_required"}}), {status: 422});
  }});
  for (const startNow of [undefined, true]) {
    await assert.rejects(client.confirmBillingOrder(id, {termsVersion: "2026-11-25", paidOrderConfirmed: true, idempotencyKey: id, startNow}), error => {
      assert.equal(error.code, "start_now_required"); assert.ok(error.message.includes("startNow: true")); return true;
    });
  }
  assert.deepEqual(bodies.map(body => body.start_now), [false, true]);
});

test("CLI sends --start-now only for orders", async () => {
  const original = globalThis.fetch, err = console.error;
  const bodies = [], diagnostics = [];
  globalThis.fetch = async (url, options) => { bodies.push(JSON.parse(options.body)); return new Response(JSON.stringify({detail: {code: "start_now_required"}}), {status: 422}); };
  console.error = value => diagnostics.push(value);
  try {
    const order = ["billing", "order", "--json", "--api-key", "key", "--idempotency-key", id, "--quote-id", id, "--terms-version", "2026-11-25", "--agree-to-pay"];
    assert.equal(await main(order), 1);
    assert.equal(await main([...order, "--start-now"]), 1);
    assert.deepEqual(bodies.map(body => body.start_now), [false, true]);
    const problem = JSON.parse(diagnostics.at(-1)).error;
    assert.equal(problem.code, "start_now_required"); assert.ok(problem.message.includes("--start-now"));
    assert.equal(await main(["billing", "cancel", "--json", "--api-key", "key", "--idempotency-key", id, "--start-now"]), 1);
    assert.equal(bodies.length, 2);
  } finally { globalThis.fetch = original; console.error = err; }
});

test("quotes send the plan, defaulting to starter", async () => {
  const bodies = [];
  const client = new Readlint({apiKey: "key", fetch: async (url, options) => { bodies.push(JSON.parse(options.body)); return new Response("{}"); }});
  await client.createBillingQuote(); await client.createBillingQuote({plan: "starter"}); await client.createBillingQuote({plan: "pro"});
  assert.deepEqual(bodies.map(body => body.plan), ["starter", "starter", "pro"]);
});

test("save_card_first keeps only Stripe or the website plan page", async () => {
  for (const [url, safe] of [
    ["https://readlint.com/app/billing/plan?plan=pro", true], ["https://checkout.stripe.com/c/test", true],
    ["http://readlint.com/app/billing/plan?plan=pro", false], ["https://readlint.com/app/other", false],
    ["https://readlint.com.evil.test/app/billing/plan", false], ["https://secret@readlint.com/app/billing/plan", false],
  ]) {
    const client = new Readlint({apiKey: "key", fetch: async () => new Response(JSON.stringify({detail: {code: "save_card_first", action_url: url}}), {status: 409})});
    await assert.rejects(client.createBillingQuote({plan: "pro"}), error => { assert.equal(error.details.action_url, safe ? url : undefined); return true; });
  }
});

test("CLI start-now reads the current order and validates flags", async () => {
  const original = globalThis.fetch, log = console.log, err = console.error;
  const requests = [], output = [], diagnostics = [];
  let current = id;
  globalThis.fetch = async (url, options) => {
    requests.push([options.method, new URL(url).pathname, options.body ? JSON.parse(options.body) : null]);
    return new Response(JSON.stringify(options.method === "GET" ? {current_order_id: current} : {started: true, order_id: id}));
  };
  console.log = value => output.push(value); console.error = value => diagnostics.push(value);
  try {
    const start = ["billing", "start-now", "--json", "--api-key", "key", "--agree-to-pay", "--idempotency-key", id];
    assert.equal(await main(start), 0);
    assert.deepEqual(requests.splice(0), [["GET", "/v1/billing/status", null], ["POST", "/v1/billing/start-now", {order_id: id, paid_order_confirmed: true}]]);
    assert.equal(await main([...start, "--order-id", id]), 0);
    assert.deepEqual(requests.splice(0), [["POST", "/v1/billing/start-now", {order_id: id, paid_order_confirmed: true}]]);
    current = null;
    assert.equal(await main(start), 1);
    assert.equal(JSON.parse(diagnostics.at(-1)).error.code, "nothing_to_start");
    assert.deepEqual(requests.splice(0).map(request => request[0]), ["GET"]);
    for (const args of [["billing", "start-now", "--json", "--api-key", "key", "--agree-to-pay"], ["billing", "start-now", "--json", "--api-key", "key", "--idempotency-key", id], ["billing", "start-now", "--json", "--api-key", "key", "--idempotency-key", id, "--yes"], ["billing", "quote", "--json", "--api-key", "key", "--plan", "free"], ["billing", "quote", "--json", "--api-key", "key", "--order-id", id], ["billing", "cancel", "--json", "--api-key", "key", "--idempotency-key", id, "--plan", "pro"]]) {
      assert.equal(await main(args), 1);
      assert.equal(JSON.parse(diagnostics.at(-1)).error.code, "invalid_input");
    }
    assert.equal(requests.length, 0);
    assert.equal(await main(["billing", "quote", "--json", "--api-key", "key", "--plan", "pro"]), 0);
    assert.deepEqual(requests.splice(0), [["POST", "/v1/billing/quote", {plan: "pro"}]]);
  } finally { globalThis.fetch = original; console.log = log; console.error = err; }
});
