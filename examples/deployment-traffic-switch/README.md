# Explain a deployment traffic switch

readlint.com checks a software tutorial and reports passages a newcomer may not follow. This example shows how to use those notes while keeping the tutorial's commands correct.

Switchboard is an invented release selector running on your own computer. A slot is a named place for a release: blue contains v1 and green contains v2. Its temporary HTTP server holds both slots in memory.

The example contains a runnable script, two tutorial drafts and their expected behavior in [facts.md](facts.md). Run the local exercise first, then use [the worked guide](https://readlint.com/docs/deployment-traffic-switch) to compare the writing reports.

## Run the local exercise

Install Python 3.11 or later. From this repository's root, run:

```sh
python3 examples/deployment-traffic-switch/demo.py
python3 -m unittest discover -s examples/deployment-traffic-switch -v
```

Read `demo.py` first. It runs the whole sequence without waiting for input. Seven JSON lines show the initial state, rejected switch, readiness change, successful switch, observed v2, rollback and final v1. Tests make HTTP requests to a temporary server bound to 127.0.0.1. The operating system chooses its port, system proxies are ignored and all state is discarded when the server stops.

The readiness change is an explicit test control. The script deliberately rolls back after observing v2; it does not inject a fault or detect one. Use your deployment platform's tools for a real rollout. This example teaches how to explain the selection rules in a tutorial.

## Review one draft deliberately

Read `before.md` and `after.md` alongside the stipulated facts. The starting draft delays the meaning of the slot names. The revision defines them before the first request. Both drafts describe the same local exercise.

Use the released readlint command-line client, version 0.8.0, through [uv](https://docs.astral.sh/uv/getting-started/installation/). uv runs the pinned package, and `readlint check` submits the named source for an evaluation. Follow [CLI sign-in](https://readlint.com/docs/cli) and check [billing access](https://readlint.com/app/billing) first. Each new evaluation uses normal account credits and billing. The fixed reader is a software developer familiar with common tools, but new to the article's product.

From the repository root, create a private directory once in a dedicated shell:

```sh
umask 077
REPORT_DIR=$(mktemp -d "${TMPDIR:-/tmp}/readlint-switch.XXXXXX")
[ -s "$REPORT_DIR/before.key" ] || python3 -c 'from uuid import uuid4; print(uuid4())' > "$REPORT_DIR/before.key"
uvx --from readlint==0.8.0 readlint check examples/deployment-traffic-switch/before.md \
  --description "A tutorial about Switchboard, an invented local release selector. The reader is a software developer new to Switchboard." \
  --idempotency-key "$(cat "$REPORT_DIR/before.key")" --json > "$REPORT_DIR/before-response.json"
```

A submission key identifies one request so a retry can recover it. Keep the directory path privately. If a response is lost, repeat only the check command using the original source, description and saved key. Do not repeat the directory setup or generate a different key for recovery. Check the command's exit status before reading its JSON; an HTTP error is not a report.

If the response says `running`, use its evaluation ID in the following command. Repeat reads until `status` is `complete` and `report` is present. Stop on `failed` and inspect `error_code` using [limits and recovery](https://readlint.com/docs/limits).

```sh
uvx --from readlint==0.8.0 readlint get EVALUATION_UUID --json > "$REPORT_DIR/before-complete.json"
```

Read the complete starting report before choosing another evaluation. When you deliberately choose to check `after.md`, create a separate `after.key` in the same private directory. Use that key and the revised path in the check command, keeping the description unchanged. Save its response separately and recover it with its own ID.

Compare passages by text and meaning because moving paragraphs changes their indexes. Keep every finding and unsure answer, including new or remaining notes. A finding is a note to examine; an unsure answer means the model did not return a clear or finding verdict. The worked guide records two actual reports and the editor's decisions, and explains the response fields.

Changed verdicts do not measure reader comprehension. Save complete reports, evaluation IDs, source hashes, model, input tokens and expiry privately. Do not commit reports, credentials or account details.
