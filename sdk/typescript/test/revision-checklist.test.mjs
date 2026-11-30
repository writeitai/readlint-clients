import assert from "node:assert/strict";
import { mkdtemp, readFile, stat, rm, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { test } from "node:test";
import { Readlint } from "../dist/index.js";
import { revisionChecklist, saveChecklist } from "../.example-build/revision-checklist.js";

const fixture = JSON.parse(await readFile(new URL("../examples/fixtures/checklist-report.json", import.meta.url), "utf8"));
const copy = () => structuredClone(fixture);
const json = (body, status = 200) => new Response(JSON.stringify(body), { status });

test("checklist locates sparse blocks, preserves source and separates verdicts from phrase matches", () => {
  const text = revisionChecklist(fixture);
  assert.equal(text.split("## Section: Start\n").length, 3, "nonadjacent repeated labels stay separate");
  assert(text.indexOf("### Block 0\n") < text.indexOf("### Block 3\n"));
  assert(text.indexOf("### Block 3\n") < text.indexOf("### Block 7\n"), "document order is preserved");
  for (const block of fixture.report.prose_blocks) {
    assert(text.includes(block.text), "quoted source keeps exact newlines and punctuation");
    assert(text.includes(`### Block ${block.index}\n`));
  }
  assert(text.includes("[Source](#block-0)"));
  assert(text.includes("[Source](#article-context)"));
  assert(text.includes("`````text\n"), "fence is longer than source backticks");
  assert(text.includes("## Section: Run \\<script\\>"));
  assert.match(text, /Findings\n\n- \[ \] says/);
  assert.match(text, /Unsure — inspect before deciding\n\n- \[ \] says/);
  assert.match(text, /Recorded clear article checks \(not tasks\):\n\n- has/);
  assert(!text.includes("[ ] has"), "clear article checks are not tasks");
  assert(text.includes("Phrase match in block 7"));
  assert(text.includes("Phrase match outside indexed blocks (title or description)"));
  assert(text.includes("Phrase match in block 2"), "non-prose block matches survive");
  for (const match of fixture.report.banned_phrases) {
    assert(text.includes(match.where), "surrounding source excerpt is preserved exactly");
  }
  assert(text.includes("<Computed>{account.secret}</Computed>"));
  assert(!text.includes("https://"), "no remote requests or report links embedded in output");
});

test("uses verdict categories rather than inventing quality thresholds", () => {
  const value = copy();
  value.report.article_checks[1].problem_probability = 0.99;
  assert.match(revisionChecklist(value), /Unsure — inspect before deciding\n\n- \[ \] says.*model estimate 0.99/);
  value.report.prose_blocks = [];
  value.report.article_checks = [];
  value.report.banned_phrases = [];
  value.report.omitted_computed_jsx = [];
  assert(revisionChecklist(value).includes("Empty lists do not certify publication readiness."));
});

test("running, failed, expired and missing reports cannot produce a checklist", () => {
  for (const [patch, pattern] of [
    [{status: "running", report: null}, /running/],
    [{status: "failed", report: null}, /failed/],
    [{status: "complete", report: null}, /complete report/],
    [{expires_at: "2020-01-01T00:00:00Z"}, /expired/],
    [{expires_at: "invalid"}, /invalid/],
    [{report: {...fixture.report, expires_at: "2020-01-01T00:00:00Z"}}, /elapsed/],
  ]) assert.throws(() => revisionChecklist({...copy(), ...patch}), pattern);
});

test("SDK transport reads only the selected ID and exclusive output preserves notes", async () => {
  const directory = await mkdtemp(join(tmpdir(), "readlint-checklist-"));
  const output = join(directory, "checklist.md");
  const requests = [];
  const client = new Readlint({apiKey: "fixture-only", fetch: async (url, options) => {
    requests.push([url, options.method]);
    return json(fixture);
  }});
  try {
    await saveChecklist(client, fixture.id, output);
    assert.deepEqual(requests, [[`https://api.readlint.com/v1/evaluations/${fixture.id}`, "GET"]]);
    assert.equal(await readFile(output, "utf8"), revisionChecklist(fixture));
    if (process.platform !== "win32") assert.equal((await stat(output)).mode & 0o777, 0o600);
    await writeFile(output, "editor notes");
    await assert.rejects(saveChecklist(client, fixture.id, output), {code: "EEXIST"});
    assert.equal(await readFile(output, "utf8"), "editor notes");
  } finally { await rm(directory, {recursive: true, force: true}); }
});

test("SDK auth/not-found/failed errors and incomplete reports leave no file", async () => {
  const directory = await mkdtemp(join(tmpdir(), "readlint-checklist-errors-"));
  const output = join(directory, "checklist.md");
  try {
    for (const [body, status, pattern] of [
      [{detail: {code: "authentication_required"}}, 401, /authentication_required/],
      [{detail: {code: "evaluation_not_found"}}, 404, /evaluation_not_found/],
      [{...fixture, status: "failed", report: null}, 502, /Evaluation failed/],
      [{...fixture, status: "failed", report: null}, 200, /failed/],
      [{...fixture, status: "running", report: null}, 200, /running/],
      [{...fixture, expires_at: "2020-01-01T00:00:00Z"}, 200, /expired/],
    ]) {
      const client = new Readlint({apiKey: "fixture-only", maxRetries: 0, fetch: async () => json(body, status)});
      await assert.rejects(saveChecklist(client, fixture.id, output), pattern);
      await assert.rejects(stat(output), {code: "ENOENT"});
    }
  } finally { await rm(directory, {recursive: true, force: true}); }
});
