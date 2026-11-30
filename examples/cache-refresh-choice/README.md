# Explain why a preview needs explicit refresh

readlint.com checks articles for passages a newcomer may struggle to follow. This example shows how to explain a choice, rather than only describe a mechanism. Revision Shelf is an invented article-preview tool. An author using it chooses when an edited article becomes visible to a reviewer.

This directory holds a runnable fixture, its tests, a fact sheet and two article drafts. The [worked guide](https://readlint.com/docs/cache-refresh-choice) compares the starting and revised articles using actual hosted reports. The local fixture establishes the technical behavior separately. This example is maintained by readlint.com.

## Run the local example

Use Python 3.11 or later. From the repository root, run:

```sh
python3 examples/cache-refresh-choice/refresh.py
python3 -m unittest discover -s examples/cache-refresh-choice -v
```

The first command prints five JSON lines. Its clock advances directly without waiting. All state lives in memory and is discarded when the process ends. Nothing is installed and no network request is made by these two commands.

Both previews start saved at second 0. The timed rule copies the source on a read at least five seconds after its last load. The explicit rule copies it only when the author calls `refresh_manual()`, here at second 6. If that call is forgotten, the earlier preview stays visible indefinitely. These are stipulated rules for this exercise, not advice for every cache.

| Logical second | Source | Explicit refresh preview | Timed preview |
| --- | --- | --- | --- |
| 0 | v1 | v1 | v1 |
| 2 | v2 | v1 | v1 |
| 4 | v2 | v1 | v1 |
| 5 | v2 | v1 | v2 |
| 6 | v2 | v2 | v2 |

Read `facts.md` for the complete behavior. `before.md` deliberately omits the reason for choosing explicit refresh. `after.md` adds the alternative and explains why author control suits this publishing task. The runnable fixture and tests check technical statements; prose verdicts do not test software behavior.

## Review a draft deliberately

Use the released `readlint==0.6.0` command-line client with Python 3.11 or later and [uv](https://docs.astral.sh/uv/getting-started/installation/), the tool that runs the pinned Python package. Follow [CLI sign-in](https://readlint.com/docs/cli) and check your [billing access](https://readlint.com/app/billing) first. An evaluation is one check of one source. `readlint check` submits the named source for an evaluation; `readlint get` reads an existing evaluation by its ID. Each new evaluation uses normal account credits and billing.

In a dedicated shell, create a private directory once and retain its path. Do not repeat this setup to recover a lost response:

```sh
umask 077
REPORT_DIR=$(mktemp -d "${TMPDIR:-/tmp}/readlint-refresh.XXXXXX")
```

A submission key identifies one evaluation request, so the same source and key can recover a lost response. Create the starting source's key below. The guard preserves an existing key:

```sh
[ -s "$REPORT_DIR/before.key" ] || python3 -c 'from uuid import uuid4; print(uuid4())' > "$REPORT_DIR/before.key"
```

Submit the starting source once. Check the exit status before reading the JSON. After a lost response, repeat this command with the original source, directory and key:

```sh
uvx --from readlint==0.6.0 readlint check examples/cache-refresh-choice/before.md \
  --idempotency-key "$(cat "$REPORT_DIR/before.key")" --json \
  > "$REPORT_DIR/before-response.json"
```

If `status` is `running`, wait 15–30 seconds and use the returned `id` in the read below. Replace `EVALUATION_UUID` with that ID, then repeat reads until `complete` includes a report. Keep an initially complete response as the complete report. Stop on `failed` and inspect `error_code`; HTTP or authentication errors are not reports.

```sh
uvx --from readlint==0.6.0 readlint get EVALUATION_UUID --json \
  > "$REPORT_DIR/before-complete.json"
```

Read the starting source and report before deciding to check the revision. Checking changed source is a separate evaluation, with its own key:

```sh
[ -s "$REPORT_DIR/after.key" ] || python3 -c 'from uuid import uuid4; print(uuid4())' > "$REPORT_DIR/after.key"
uvx --from readlint==0.6.0 readlint check examples/cache-refresh-choice/after.md \
  --idempotency-key "$(cat "$REPORT_DIR/after.key")" --json \
  > "$REPORT_DIR/after-response.json"
```

Read the revised evaluation to completion using its own ID and separate output file. Recover either request with its original source and key, rather than creating a new key. See [limits and recovery](https://readlint.com/docs/limits) for failures and expiry.

The report's `article_checks` list covers the whole article. In that list, `explains_why_this_approach` asks whether the article names another way to solve the problem and says why its own approach is better. Compare that verdict across both complete reports.

The report's `prose_blocks` list holds individual source passages with separate `findings` and `unsure` lists. Match passages by text and meaning, keeping findings and unsure answers separate. Use the [report-to-revision guide](https://readlint.com/docs/report-to-revision) for that workflow. Save complete reports, source hashes, model, input tokens, IDs and expiry privately; do not commit credentials or account reports.
