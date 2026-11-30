# Make a local revision checklist

readlint.com checks articles and docs for passages that may confuse a software
developer new to your product. A long report can leave you switching between
its notes and your draft. This example turns one saved report into a private
Markdown checklist so you can keep edit decisions beside each quoted passage.

It reads the report with the TypeScript SDK. Findings are problems suggested
by the model; unsure answers need closer inspection. Phrase matches come from
a fixed word list. The checklist keeps these categories separate, and you
decide which suggestions to use.

The maintained walkthrough is
[Make a revision checklist](https://readlint.com/docs/revision-checklist?utm_source=documentation-and-llm-visibility&utm_medium=other&utm_content=2026-11-30-revision-checklist-example).

## Build and test

From this repository, use Node.js 22 or newer:

```sh
npm --prefix sdk/typescript ci
npm --prefix sdk/typescript run build
npm --prefix sdk/typescript run build:examples
npm --prefix sdk/typescript test
```

The example uses the exported `Readlint` and response types from SDK 0.6.0.
It is repository example code, outside the published package. The synthetic
fixture at `fixtures/checklist-report.json` has invented results and a distant
expiry for repeatable tests. Tests never contact the hosted API.

## Read one report

Create an [API key](https://readlint.com/docs/api-keys) for your readlint.com
account. Supply it through `READLINT_API_KEY` from your secret manager. The SDK
does not read the CLI's saved login. Keep the key in this server-side process,
outside browser bundles, terminal history and source control.

Create a private directory outside the repository and choose an unexpired,
complete evaluation ID belonging to your account:

```sh
mkdir -m 700 "$HOME/readlint-private-checklists"
node sdk/typescript/.example-build/revision-checklist.js \
  <evaluation-id> "$HOME/readlint-private-checklists/revision-1.md"
```

Replace `<evaluation-id>` with the chosen UUID. If the directory already
exists, check that you own it and its permissions are `700` before using it.
The file is created with mode `600` on POSIX systems. On Windows, use a
directory restricted to your account through its access-control settings.
The program refuses to overwrite an existing file, including an existing
symlink. Keep the checklist private: it contains article text and editorial
notes. Its local copy remains after hosted report expiry; delete it when you
no longer need it.

The program calls `getEvaluation` for that ID. SDK read retries can repeat the
GET after a transient failure. It makes no evaluation submission, account
change or billing instruction. It pins the origin to `https://api.readlint.com`.

Running or failed evaluations produce no file. Read a running ID again later;
do not submit again just to obtain a checklist. A 404 can mean expiry,
deletion or a different account, so first confirm the ID with your account's
saved reports. A complete response with a missing report or elapsed expiry
also produces no file.

## Review the checklist

The article title and description come first, followed by article findings.
Prose follows document order, labelled by section and original block index. Each heading change starts a new group; a repeated
heading name can appear more than once. Indices can have gaps because code
and figures are not prose. These are report
indices, not source line numbers. Quotes preserve the report's prose text,
which may differ from your original Markdown or rendered MDX. Keep the
evaluated source revision beside your checklist.

Open the file in a Markdown viewer that supports heading links. Each prose
task's `Source` link targets its `Block N` heading. Find the quoted passage in
the evaluated source before making an edit. The example neither rewrites the
article nor creates a quality score or pass/fail decision. Model estimates
are not measured reader outcomes. Inspect omitted computed JSX in the
rendered page yourself.

Review phrase matches separately. Each includes a surrounding text excerpt,
which the report may shorten and collapse into one line. A null block index
means title or description. Other indices can refer to headings or content
outside the reported prose. An empty findings list does not prove the article
is ready to publish. Record your reasoning next to each task and
choose a new output filename for a later report so your notes survive.
