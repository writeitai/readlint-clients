# Export a saved readlint.com report

readlint.com checks articles and docs for passages a reader may struggle to follow. Its saved reports expire, so export one before expiry if you need a lasting record of your edits. This Python script saves private JSON and Markdown with the source passages and review details, rather than asking you to copy each finding by hand.

The script reads the evaluation ID you choose. It never submits a new evaluation, deletes a report or changes billing.

Follow the [Python SDK guide](https://readlint.com/docs/python) to install and authenticate. This example uses `readlint==0.6.0`, Python 3.11 or newer, and a macOS or Linux local filesystem with POSIX permissions. Give the SDK an API key through `READLINT_API_KEY`; the command-line client's saved login is separate. The exporter always reads from https://api.readlint.com.

Save the [raw exporter script](https://raw.githubusercontent.com/writeitai/readlint-clients/main/examples/export_saved_report/export_report.py) as `export_report.py`, then run:

```sh
python export_report.py EVALUATION_UUID /private/local/new-report-export
```

Replace `EVALUATION_UUID` with an unexpired evaluation ID from your account. Choose a new directory under an existing private local parent, outside a Git checkout, shared volume, cloud-sync folder or website root. The directory must not already exist. Never put an API key on the command line.

The script creates a directory with mode `0700` and files with mode `0600` (your umask can make access stricter). Use a disk and account you control; POSIX mode bits do not protect against your other programs, administrators, backups or filesystem ACLs. Protect or delete exported copies according to your own retention needs. Server expiry does not remove local copies.

`report.json` preserves the complete evaluation response, including source passages, finding and unsure verdicts, phrase matches, skipped computed content, model, metered input tokens and expiry timestamps. `editorial.md` groups those report fields by passage and leaves space for your decisions. Source content sits in fenced text so article HTML and links stay inert. Additional response fields remain in the JSON.

## Handle status and errors

A running or failed evaluation exits with code `3` and writes no files. For running work, read the same ID later. Missing, expired or inaccessible reports and API errors exit with code `1`; inspect the ID and account rather than submitting another evaluation automatically. Invalid UUIDs or missing arguments exit with code `2`; fix the command before retrying.

An interrupted disk write may leave a partial local directory. Preserve or remove it deliberately, then retry the same ID with a new directory.

This example makes authenticated reads only. It preserves the input-token count from the original review; exporting does not perform another model review. An empty findings list does not prove a passage is clear, and model probability is not measured reader comprehension. Review unsure answers and skipped content before choosing edits.

## Run the local tests

The exporter tests use made-up reports and captured HTTP responses. Run them from the repository root with `uv run pytest tests/test_export_saved_report.py`. They exercise the SDK read without contacting readlint.com.
