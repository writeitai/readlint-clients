import assert from "node:assert/strict";
import { test } from "node:test";
import { callTool } from "../dist/mcp.js";
for (const [name, args] of [
  ["secret-token", {}], ["list_evaluations", {api_key: "secret-token"}],
  ["evaluate_article", {article: "text", idempotency_key: "secret-token\n"}],
  ["evaluate_article", {article: "", idempotency_key: "retained"}],
  ["get_evaluation", {evaluation_id: "secret-token"}],
]) test(`sanitized invalid tool input: ${name}`, async () => {
  const result = await callTool(name, args, {apiKey: "secret-token"});
  assert.equal(result.isError, true); assert.equal(result.structuredContent.error.code, "invalid_input");
  assert.ok(!JSON.stringify(result).includes("secret-token"));
});
for (const [status, code] of [[401, "authentication_required"], [422, "validation_error"], [503, "api_error"]]) {
  test(`MCP HTTP ${status} errors retain submission key`, async () => {
    const result = await callTool("evaluate_article", {article: "text", idempotency_key: "retained"}, {apiKey: "secret-token", maxRetries: 0,
      fetch: async () => new Response(JSON.stringify({detail: {code: "secret-token"}}), {status})});
    assert.equal(result.isError, true); assert.equal(result.structuredContent.error.code, code);
    assert.equal(result.structuredContent.error.idempotency_key, "retained"); assert.equal(result.structuredContent.error.status, status);
    assert.deepEqual(result.structuredContent, JSON.parse(result.content[0].text)); assert.ok(!JSON.stringify(result).includes("secret-token"));
  });
}

const NO_PLAN = "This account has no plan yet. Open the link to start the 7-day free trial or choose a plan; a person saves a card there. In the CLI, `billing quote --plan starter` returns the same link.";
const CREDIT_USED = "This account has used its evaluation credit. Open the link to Billing to start the paid plan now or choose a plan. In the CLI, `billing start-now` starts the paid plan now and `billing status` shows the current plan.";
for (const [message, url, shown, link] of [
  [NO_PLAN, "https://readlint.com/app/billing/plan", NO_PLAN, true],
  [CREDIT_USED, "https://readlint.com/app/billing", CREDIT_USED, true],
  ["Pay at evil.test", "https://evil.test/app/billing", null, false],
  [NO_PLAN, "https://billing.stripe.com/p/session/x", NO_PLAN, false],
  [NO_PLAN, "https://readlint.com/app/settings", NO_PLAN, false],
]) test(`MCP credit error shows the next step as is: ${url}`, async () => {
  const result = await callTool("evaluate_article", {article: "text", idempotency_key: "retained"}, {apiKey: "secret-token", maxRetries: 0,
    fetch: async () => new Response(JSON.stringify({detail: {code: "evaluation_credit_exhausted", message, action_url: url}}), {status: 402})});
  const error = result.structuredContent.error;
  assert.equal(result.isError, true); assert.equal(error.code, "evaluation_credit_exhausted");
  assert.ok(error.message.startsWith("HTTP 402: evaluation_credit_exhausted. "));
  if (shown) assert.ok(error.message.endsWith(shown));
  else { assert.ok(!error.message.includes("evil.test")); assert.ok(error.message.includes("Open Billing in the web app")); }
  assert.equal(error.action_url, link ? url : undefined);
});
