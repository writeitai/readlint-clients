import { writeFile } from "node:fs/promises";
import { pathToFileURL } from "node:url";
import { Readlint, ReadlintError } from "readlint.com";
import type { CheckResult, Evaluation, PhraseResult } from "readlint.com";

// This example reads one saved report. It never submits or rewrites an article.
function literal(text: string): string {
  // A source passage may itself contain Markdown fences or HTML.
  const runs = text.match(/`+/g) ?? [];
  const fence = "`".repeat(runs.reduce((length, run) => Math.max(length, run.length + 1), 3));
  return `${fence}text\n${text}\n${fence}`;
}

function label(text: string): string {
  return text.replace(/[\r\n\u0000-\u001f\u007f]/g, " ")
    .replace(/[\\`*_{}\[\]()<>#+.!|~&]/g, "\\$&");
}

function checks(title: string, items: CheckResult[], anchor = "article-context"): string[] {
  return items.length ? [title, "", ...items.map(item =>
    `- [ ] ${label(item.check)} (${label(item.group)}); model estimate ${item.problem_probability}. [Source](#${anchor})`), ""] : [];
}

function phrases(items: PhraseResult[]): string[] {
  return items.flatMap(item => [
    `- [ ] Phrase match ${item.block === null ? "outside indexed blocks (title or description)" : `in block ${item.block}`}:`,
    "", literal(item.phrase), "",
    "Surrounding text excerpt:", "", literal(item.where), "",
  ]);
}

export function revisionChecklist(evaluation: Evaluation, now = Date.now()): string {
  const expiry = Date.parse(evaluation.expires_at);
  if (!Number.isFinite(expiry)) throw new Error("Report expiry is invalid; no checklist written.");
  if (expiry <= now) throw new Error("This saved report has expired; no checklist written.");
  if (evaluation.status === "running") throw new Error("Evaluation is running; read the same ID later.");
  if (evaluation.status === "failed") throw new Error("Evaluation failed; no checklist written. Read its saved status before a deliberate new evaluation.");
  if (evaluation.status !== "complete" || !evaluation.report) {
    throw new Error("A complete report is required; no checklist written.");
  }
  const report = evaluation.report;
  const reportExpiry = Date.parse(report.expires_at);
  if (!Number.isFinite(reportExpiry) || reportExpiry <= now) {
    throw new Error("Report expiry is invalid or elapsed; no checklist written.");
  }
  const lines = [
    `# Revision checklist: ${label(report.title)}`, "",
    `Evaluation: ${label(evaluation.id)}`, "",
    `Report expires: ${label(evaluation.expires_at)}. Input tokens: ${report.input_tokens}.`, "",
    "Review suggestions yourself. Model estimates are not measured reader outcomes.",
    "Phrase matches come from a phrase list, not the model. Empty lists do not certify publication readiness.", "",
    "## Article context", "", "Title:", "", literal(report.title), "",
    "Description:", "", literal(report.description), "",
    "## Article review", "",
    ...checks("Findings", report.article_checks.filter(item => item.verdict === "finding")),
    ...checks("Unsure — inspect before deciding", report.article_checks.filter(item => item.verdict === "unsure")),
  ];
  const clear = report.article_checks.filter(item => item.verdict === "clear");
  if (clear.length) lines.push("Recorded clear article checks (not tasks):", "",
    ...clear.map(item => `- ${label(item.check)}; model estimate ${item.problem_probability}.`), "");
  if (!report.article_checks.length) lines.push("No article checks recorded.", "");

  // A section string is a heading label, not a unique section ID. Preserve
  // document order when headings repeat; indices may skip code and figures.
  const proseIndices = new Set(report.prose_blocks.map(block => block.index));
  let section: string | undefined;
  for (const block of report.prose_blocks) {
    if (block.section !== section) {
      lines.push(`## Section: ${label(block.section || "(no heading)")}`, "");
      section = block.section;
    }
    lines.push(`### Block ${block.index}`, "",
      `Kind: ${label(block.kind)}. Role: ${label(block.role)}.`, "",
      "Quoted report source:", "", literal(block.text), "",
      ...checks("Findings", block.findings, `block-${block.index}`),
      ...checks("Unsure — inspect before deciding", block.unsure, `block-${block.index}`));
    const matches = report.banned_phrases.filter(item => item.block === block.index);
    if (matches.length) lines.push("Phrase matches", "", ...phrases(matches));
    if (!block.findings.length && !block.unsure.length && !matches.length) {
      lines.push("No prose findings, unsure answers or phrase matches for this block.", "");
    }
  }
  const elsewhere = report.banned_phrases.filter(item => item.block === null || !proseIndices.has(item.block));
  if (elsewhere.length) lines.push("## Phrase matches outside reported prose", "",
    "Use each surrounding text excerpt to find the match in the evaluated source. A null block index refers to title or description.", "", ...phrases(elsewhere));
  if (report.omitted_computed_jsx.length) lines.push("## Computed JSX omitted from the review", "",
    "Inspect these expressions in the rendered article yourself:", "",
    ...report.omitted_computed_jsx.flatMap(text => [literal(text), ""]));
  return lines.join("\n");
}

export async function saveChecklist(client: Pick<Readlint, "getEvaluation">, id: string, output: string): Promise<void> {
  const evaluation = await client.getEvaluation(id);
  const text = revisionChecklist(evaluation);
  // Exclusive creation avoids overwriting a checklist with an editor's notes.
  await writeFile(output, text, { flag: "wx", mode: 0o600 });
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  try {
    const [id, output, extra] = process.argv.slice(2);
    if (!id || !output || extra) throw new Error("Usage: node revision-checklist.js <evaluation-id> <new-output.md>");
    // Pin the hosted origin so a development environment cannot redirect the key.
    await saveChecklist(new Readlint({ baseUrl: "https://api.readlint.com" }), id, output);
    console.error("Saved a private checklist. Keep it and the source report out of Git.");
  } catch (error) {
    if (error instanceof ReadlintError) {
      console.error(error.code === "evaluation_not_found"
        ? "Report not found: it may have expired, been deleted or belong to another account. No checklist written."
        : error.message);
    } else if (error instanceof Error && "code" in error) {
      console.error(error.code === "EEXIST" ? "Output exists; choose a new path to preserve your notes." : "Could not write the checklist; check the private output directory.");
    } else {
      console.error(error instanceof Error ? error.message : "Could not create the checklist.");
    }
    process.exitCode = 1;
  }
}
