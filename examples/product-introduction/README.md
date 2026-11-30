# Review a software-product opening with readlint.com

readlint.com checks articles for passages a newcomer may find hard to follow. This exercise uses its command-line client (CLI) to compare two complete fictional articles. It shows how changing an opening can affect the report, including notes that appear later in the article.

An introduction that starts with feature names can leave a reader guessing what the product does. `before.md` demonstrates that problem; `after.md` explains the product and the reader's problem first. The files share the same title, article description and body after the first three paragraphs.

`tracefold.example` is fictional. There is no log-viewer application to install. The drafts are evaluation input for a writing exercise, not product recommendations or measured reader outcomes.

## Prepare

Use Python 3.11 or newer, the [uv Python package runner](https://docs.astral.sh/uv/getting-started/installation/) and a macOS or Linux terminal. The [CLI guide](https://readlint.com/docs/cli?utm_source=search-and-content&utm_medium=other&utm_content=product-introduction-example) explains installation and sign-in. The commands below run released CLI version `0.6.0`.

Run the commands from this example directory. Use your own authorized account, through saved login or `READLINT_API_KEY` supplied by your secret manager. Each deliberate check uses ordinary metered evaluation access. Reading a saved evaluation does not start another evaluation. These commands do not activate a plan or change billing.

Keep review output outside the checkout. In your shell, set an existing private working directory to an absolute path, then enter it:

```sh
export EXAMPLE_DIR=/absolute/path/to/readlint-clients/examples/product-introduction
cd /absolute/path/to/your/private-working-directory
```

## Submit the original once

This block creates a new private directory and saves the exact source, context and key before sending. If `review-before` already exists, the block stops. Keep it for recovery rather than deleting it to start again.

```sh
(
  set -eu
  umask 077
  mkdir -m 700 review-before
  cp "$EXAMPLE_DIR/before.md" review-before/article.md
  cp "$EXAMPLE_DIR/context.txt" review-before/context.txt
  python3 -c 'import uuid; print(uuid.uuid4())' > review-before/key.txt
  key=$(cat review-before/key.txt)
  context=$(cat review-before/context.txt)
  uvx --from readlint==0.6.0 readlint check review-before/article.md \
    --description "$context" --idempotency-key "$key" --json \
    > review-before/response.json 2> review-before/diagnostics.txt
)
```

Read the response's `id` and `status`. If it is `running`, use `get` with that exact ID. Replace `EVALUATION_UUID` below with the response's ID; the example value is not an existing report:

```sh
(
  set -eu
  umask 077
  uvx --from readlint==0.6.0 readlint get EVALUATION_UUID --json \
    > review-before/latest.json 2> review-before/get-diagnostics.txt
)
```

Read `latest.json` after each GET. Wait between reads while status is `running`; stop when it becomes `complete` or `failed`. Only `complete` has a completed report to compare. Keep a copy of the completed JSON privately before the report's normal expiry.

If submission fails or its outcome is uncertain, inspect `diagnostics.txt`. An error may include an `evaluation_id` you can read with `get`. Do not create a new key or alter the saved source/context to recover. Follow [limits and recovery](https://readlint.com/docs/limits?utm_source=search-and-content&utm_medium=other&utm_content=product-introduction-example), then retry only when appropriate using the original saved inputs:

```sh
(
  set -eu
  umask 077
  key=$(cat review-before/key.txt)
  context=$(cat review-before/context.txt)
  test -s review-before/article.md
  test -n "$key"
  uvx --from readlint==0.6.0 readlint check review-before/article.md \
    --description "$context" --idempotency-key "$key" --json \
    > review-before/retry-response.json 2> review-before/retry-diagnostics.txt
)
```

## Submit the revision deliberately

Review the first report before deciding to send the revised source. This is a separate, billable evaluation with its own saved key. It keeps the same context and title; only the first three paragraphs differ. It does not replace the original evaluation.

```sh
(
  set -eu
  umask 077
  mkdir -m 700 review-after
  cp "$EXAMPLE_DIR/after.md" review-after/article.md
  cp "$EXAMPLE_DIR/context.txt" review-after/context.txt
  python3 -c 'import uuid; print(uuid.uuid4())' > review-after/key.txt
  key=$(cat review-after/key.txt)
  context=$(cat review-after/context.txt)
  uvx --from readlint==0.6.0 readlint check review-after/article.md \
    --description "$context" --idempotency-key "$key" --json \
    > review-after/response.json 2> review-after/diagnostics.txt
)
```

Apply the same GET and recovery procedure using the revision's ID, key and `review-after` paths. Never retry the revised source with the original draft's key. Keep saved inputs unchanged after sending.

## Compare the reports

For each complete response, inspect `report.article_checks`. The four opening checks are `says_what_product_is`, `opening_names_problem`, `says_why_it_matters` and `has_hook`. They ask about the first three prose blocks; `says_what_product_is` also considers the title and description. Paragraphs and lists count as prose blocks; headings, code and figures do not. The separate `explains_why_this_approach` check uses the whole article.

Record each check's verdict and `problem_probability` (the model's estimate for that writing question) for both drafts. Keep the passage that supports your interpretation. Retain clear, unsure, remaining and new findings rather than selecting only improvements. Also review `report.prose_blocks` for passage notes, `banned_phrases` for phrase matches and `omitted_computed_jsx` for skipped computed text in MDX (Markdown with JSX). The [report field reference](https://readlint.com/docs/concepts?utm_source=search-and-content&utm_medium=other&utm_content=product-introduction-example) explains those lists. A clearer opening can still have problems later in the article.

Keep the source hashes, CLI version, evaluation IDs, model, `input_tokens` and expiry from each report in your private editorial record. Model probabilities are not measured reader outcomes or a quality score. The reader profile is a software developer new to the product; the description does not configure another audience.

The [worked guide](https://readlint.com/docs/product-introduction?utm_source=search-and-content&utm_medium=other&utm_content=product-introduction-example) records actual observations from both sources, including remaining and new notes. Keep reports, private report links, credentials and your own unpublished drafts out of Git.
