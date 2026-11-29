# A local Prefect article review

readlint.com flags unclear passages in articles. Prefect runs Python steps,
called tasks, and can retry them when they fail. This readlint.com-maintained
example saves one draft before sending it for review. After a lost response,
a task retry uses the same saved text and submission key (an identifier for one
review request) to recover that review.

The readlint Python client already retries short connection failures. Use this
recipe when a Prefect task or a restarted process also needs to recover a saved
request. It uses Python 3.12, Prefect 3.9.5 and readlint 0.6.0 on macOS or Linux.
The recipe turns off the client's request retries to keep Prefect's retry budget
explicit. A temporary local Prefect server starts automatically. No Prefect Cloud account,
deployment or schedule is needed.

## Run one review

Install [uv](https://docs.astral.sh/uv/), which runs Python scripts with their
declared packages. Run these commands from this directory. Supply
`READLINT_API_KEY`, a private readlint.com account credential, through your secret
manager before `resume`. Check the account has evaluation access and credits.
Each new review uses credits. These commands make no billing changes.

```sh
umask 077
review_dir="$(mktemp -d "${TMPDIR:-/tmp}/article-review.XXXXXX")"
uv run --no-project --python 3.12 review.py prepare "$review_dir/one" article.md
# Inspect the private request in "$review_dir/one/state.json" before continuing.
uv run --no-project --python 3.12 review.py resume "$review_dir/one" --polls 5
```

`prepare` saves the exact article, title, description and a new submission key
in `state.json`, without sending a request. Editing `article.md` after
preparation does not change that saved request. Prepare another directory only
when you choose to review a new or revised draft.

`resume` authorizes the saved request and up to two task retries
for connection failures. The flow itself does not retry. HTTP errors, including rate limits and server
errors, stop the run. A server error during submission leaves an unknown
outcome to reconcile.

Exit 0 means complete; read `evaluation.report` in private `state.json`. Exit 2
means still running; repeat the same `resume` command to read the saved ID.
Exit 1 means stopped; inspect state privately and reconcile. Failed, deleted
and expired evaluations never trigger a new submission.

A later invocation with no saved ID needs explicit `--retry-unknown`. First
reconcile recent reports and confirm nobody deleted the evaluation. Recover
with the original key within ten minutes of the first send. An older unknown
outcome stops. Do not delete reports during recovery: the service retains the
key with its evaluation, and deletion or expiry prevents it from establishing
the original outcome.

The task disables caching and saved results, so it rereads the report on each
flow run. It accepts no arguments and returns only an exit status. Optional
analytics, cloud telemetry, resource metrics and server log shipping are off.
Project settings that select a remote Prefect API stop the run before sending.

The private `prefect/` directory still retains a local SQLite database of run
names, times and source locations. `state.json` keeps the draft and report.
Keep the whole review directory private, outside Git and shared backups.
Remove it once the outcome is known and you no longer need it.

## Test failures locally

```sh
uv run --no-project --python 3.12 \
  --with prefect==3.9.5 --with readlint==0.6.0 --with pytest==9.1.1 \
  pytest test_flow.py -q
```

The tests run real Prefect tasks/flows with the released SDK against a local
HTTP server. They lose responses, interrupt reads, retry a parent flow and
exercise terminal reports. They scan framework files, including the actual
database and its recent-change log, for synthetic draft/report/credential
markers. They make no hosted calls.

## Sample article

`article.md` is review input about Cedar, a fictional preview tool. The article's `cedar preview`
command is sample text, not something to run. Run the Python example above. The
[worked guide](https://readlint.com/docs/prefect-review) explains the retry
budget, local retention and an example hosted review. Prefect's
[retry guide](https://www.prefect.io/docs/v3/how-to-guides/workflows/retries)
and [cache guide](https://www.prefect.io/docs/v3/concepts/caching) describe the
framework settings.
