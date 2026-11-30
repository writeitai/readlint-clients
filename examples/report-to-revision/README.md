# Review and revise a software article

readlint.com checks articles and reports passages that may lose a newcomer. This example shows how to use that report to choose edits, rather than change every flagged passage. It contains two versions of an article about Draftbox, an invented command-line product. Its commands are article text, not software to install or run. `before.md` is the starting draft; `after.md` contains the editorial revision used in the worked guide.

Use the [report-to-revision guide](https://readlint.com/docs/report-to-revision) to choose findings, read unsure answers and compare saved reports. The guide compares two actual hosted reports and explains the edits and remaining notes. The source files contain article text, not report payloads.

## Check one draft

Install Python 3.11 or later and [uv](https://docs.astral.sh/uv/getting-started/installation/), the tool that runs the pinned Python package. The commands use the released readlint.com command-line tool, version 0.8.0. [Sign in or configure an API key](https://readlint.com/docs/cli) first. Each new evaluation uses your account's normal credits and billing.

From the repository root, run this setup once in a dedicated shell:

```sh
umask 077
REPORT_DIR=$(mktemp -d "${TMPDIR:-/tmp}/readlint-walkthrough.XXXXXX")
```

The `umask 077` setting keeps new files private and lasts until this shell closes. Keep `REPORT_DIR` in this shell and note its path privately. Do not repeat this setup to recover a submission: that would make a different directory and lose the saved key.

A submission key identifies one evaluation request, so repeating the same source with the same key can recover a lost response. Create the starting draft's key below. The guard keeps an existing key:

```sh
[ -s "$REPORT_DIR/before.key" ] || python3 -c 'from uuid import uuid4; print(uuid4())' > "$REPORT_DIR/before.key"
```

Submit the starting draft below. Check the command's exit status before reading the JSON. An error goes to stderr and exits nonzero. After a lost response, repeat only this command with the original directory, key and unchanged file:

```sh
uvx --from readlint==0.8.0 readlint check examples/report-to-revision/before.md \
  --idempotency-key "$(cat "$REPORT_DIR/before.key")" --json \
  > "$REPORT_DIR/before-response.json"
```

An HTTP or authentication failure is not a report. See [limits and recovery](https://readlint.com/docs/limits) before retrying a failed evaluation.

Open `before-response.json` locally. If `status` is `running`, wait 15–30 seconds, then use its `id` in `uvx --from readlint==0.8.0 readlint get EVALUATION_UUID --json`. Save that response to `"$REPORT_DIR/before-complete.json"`. Repeat reads until `status` is `complete` and `report` is present. If the first response was already complete, keep it as the complete report. Stop on `failed` and inspect `error_code`.

## Check the revised draft deliberately

Read the starting report and the source changes before choosing another paid evaluation. The checked-in revision was chosen after reviewing the starting report. It is an editorial example, not an automatic rewrite. When ready, create its separate key:

```sh
[ -s "$REPORT_DIR/after.key" ] || python3 -c 'from uuid import uuid4; print(uuid4())' > "$REPORT_DIR/after.key"
```

Submit the revision. To recover a lost response, repeat only this command with its original directory, key and unchanged file:

```sh
uvx --from readlint==0.8.0 readlint check examples/report-to-revision/after.md \
  --idempotency-key "$(cat "$REPORT_DIR/after.key")" --json \
  > "$REPORT_DIR/after-response.json"
```

Read the revised evaluation to completion in the same way. Use its own ID and keep its response separate from the starting report. Never reuse the starting key for changed source or regenerate a key merely to recover a lost response.

In the JSON report, `article_checks` holds opening and purpose checks. Each entry in `prose_blocks` contains a source passage with separate `findings` and `unsure` lists. Compare the reports passage by passage and track unsure answers separately from findings. A lower count does not measure reader comprehension. Keep `model`, `input_tokens`, `expires_at` and each evaluation ID with your private notes. Save what you need before expiry and delete the local directory when the review is over. Do not commit reports, account details or credentials.
