# Review MDX source and check what was omitted

readlint.com checks writing in Markdown and MDX source. MDX mixes Markdown
with JSX, the component markup used by React. Components can add visible
words that a source review skips, so check those words before publishing.

This example locates reviewed passages in the source and helps you inspect
the skipped text. It never runs the MDX code. Use Python 3.11 or later for the
local inspector, which reads a saved report without making network requests.

The CLI is readlint.com's command-line program, distributed as the Python
package `readlint`. The Python package manager uv supplies `uvx`, which runs
the CLI without installing a local project. Follow the
[CLI guide](https://readlint.com/docs/cli) to install uv and sign in, then use
version `readlint==0.6.0` as shown below.

- `article.mdx` is synthetic source with literal prose, a literal caption,
  imports, exports, fenced code and computed JSX. Components, an image and a
  fictional shell command are intentionally not implemented. Never execute it.
- `inspect_report.py` reads source and a saved CLI JSON evaluation. It makes
  no network requests. It prints article checks, prose block numbers, exact unique source-line
  matches, findings, unsure answers and omitted computed JSX. Formatting
  normalization or duplicate text requires manual location.
- `manual-review.md` gives an author-written checklist for omitted content,
  image content and code. It is not a rendered capture or a hosted report.

Set `READLINT_API_KEY` in your environment to your own account key, then run
this block once from this directory. An evaluation is one hosted review and
uses the account's ordinary metered plan.
The private directory retains the exact submitted source and recovery key.

```sh
(
  umask 077
  review_dir=$(mktemp -d) || exit 1
  printf 'Private review directory: %s\n' "$review_dir"
  cp article.mdx "$review_dir/article.mdx" || exit 1
  python3 -c 'import uuid; print(uuid.uuid4())' > "$review_dir/key.txt" || exit 1
  uvx --from readlint==0.6.0 readlint check "$review_dir/article.mdx" \
    --idempotency-key "$(cat "$review_dir/key.txt")" --json \
    > "$review_dir/evaluation.json" || exit 1
  python3 inspect_report.py "$review_dir/article.mdx" "$review_dir/evaluation.json"
)
```

Retain the printed directory path. For `status: running`, get the saved ID
from `evaluation.json`. Replace `ID` in `uvx --from readlint==0.6.0 readlint
get ID --json` with that saved value to fetch the review. Save the response
to a new private file before inspecting it.
Only a `complete` evaluation with a report can be inspected. A failed status
is not a completed review. After an uncertain submission, reuse the saved
source and key; do not rerun the block and create a new key. Follow the
[recovery guide](https://readlint.com/docs/limits#safe-retries).

Reports and inspector output contain article text. Keep them private and
outside Git. The directory uses private permissions on macOS/Linux; use
equivalent access controls on other systems. Never commit your API key.

Each prose block is a passage of text, such as a paragraph or list. Its index
is its number among all parsed blocks, including captions and code, so prose
indices can skip numbers. Literal captions and code provide context rather
than receiving separate prose findings.

Read `manual-review.md` alongside the report. An empty omission list or empty
findings list does not establish full page coverage. The reader profile is
fixed to a software developer new to your product, and a model probability
is not a measured reader outcome.

The hosted run on 30 November 2026 returned prose indices 0, 1, 3, 5 and 6,
matching source lines 10, 12, 18, 24–25 and 31. It listed the callout using
`{copy.summary}` and the figure using `{copy.caption}` as omitted and used 21,759 input tokens. See the
[cookbook](https://readlint.com/docs/mdx-review?utm_source=documentation-and-llm-visibility&utm_medium=other&utm_content=2026-11-30-mdx-review-example)
for the observed verdicts and how we reviewed its unsure answers.
