# Review one changed article with readlint.com

readlint.com reviews an article for places a reader may struggle. This recipe saves one changed article from Git as a private copy, called a snapshot. You inspect that copy before sending it.

Saving a snapshot keeps later edits out of the review and lets you recover the same submission after a lost response. Choose the Git version first to avoid reviewing the wrong edits. The recipe sends the whole article because the checks need the surrounding paragraphs.

Use Bash on macOS or Linux with Git 2.38 or newer, Python 3.11 or newer and uv, the Python tool runner used below. The send step runs the released Python CLI, readlint 0.6.0. The `login` command connects this CLI to your readlint.com account: `uvx --from readlint==0.6.0 readlint login`. Alternatively, set `READLINT_API_KEY` to an account API key through your secret manager. Your account needs normal evaluation access and credits. Preparation makes no network requests; the send step may download the CLI before contacting the API.

## Pick the version you mean

Start at the root of the repository containing your article. Inspect `git status --short`, then use `git diff --name-status` for unstaged changes or `git diff --cached --name-status` for staged changes. These commands only list paths locally.

Choose a single repo-relative `.md` or `.mdx` path. Keep it quoted, including paths with spaces or Git wildcard characters. Untracked files must be staged before selection. Deleted files, symlinks and conflicted index entries are refused.

| Mode | Compared versions | Source saved |
| --- | --- | --- |
| `unstaged` | Working file versus index | Whole current working file, including any already staged edits |
| `staged` | Index versus HEAD | Whole index blob, excluding later unstaged edits |

The workflow sends the whole article rather than a diff because the checks need its surrounding paragraphs. If the chosen comparison has no changes, preparation stops. A rename can be selected by its new staged path. An unstaged deletion has no working file to review; use staged mode only if you deliberately want a changed version still present in the index.

## Prepare without sending

Keep an absolute path to this example directory, then run preparation from your article repository's root. Choose private storage outside that repository, on a local disk you control. Each call creates a new review directory without replacing earlier snapshots.

```sh
recipe='/absolute/path/to/readlint-clients/examples/git-review'
cd /absolute/path/to/your/article-repository
review_dir=$(bash "$recipe/prepare.sh" unstaged \
  'docs/Release guide.md' "$HOME/.local/state/readlint/git-reviews")
```

Use `staged` instead of `unstaged` to capture the index version. The command prints a JSON-escaped source preview and selection metadata to stderr. Stdout is only the private review directory, captured in `review_dir`. Check the command succeeded before continuing. Escaped newlines and control characters make the preview safe to inspect in a terminal.

Open `input.md` (or `input.mdx`) in that directory with your editor to read the saved source. Check `selection.json` for the selected mode, path, API origin and byte hash. The Python CLI reads UTF-8 and converts CRLF or CR line endings to LF before sending. No MDX is executed. Read the [MDX source behavior](https://readlint.com/docs/concepts#article-and-prose-blocks) before relying on coverage of computed content.

`key.txt` holds an idempotency key: a unique value that identifies this submission when you retry it. The directory is created with mode `0700`, and its files with mode `0600`. Keep the source, metadata, key and reports together. They may contain private writing; do not add them to Git or paste them into public issue reports.

## Send deliberately

Read the snapshot first. Then run this command and type `SEND` at its prompt. Any other answer or end of input stops without calling the CLI.

```sh
bash "$recipe/send.sh" "$review_dir"
```

The script verifies the saved source hash, private permissions and original API origin before prompting. It invokes the CLI once using the saved key. The CLI can retry temporary failures with that same key. A successful response is saved as `submission.json`; a failed invocation preserves any earlier successful response. Errors stay on stderr. The scripts do not install hooks, run on file saves or schedule background work.

## Read the report and recover

Check `status` in `submission.json`. If it is `running`, read the saved evaluation ID with the released CLI. A successful HTTP response alone does not mean the review is complete.

```sh
# Replace the placeholder with the id from submission.json.
(umask 077
  uvx --from readlint==0.6.0 readlint get EVALUATION_ID --json \
    > "$review_dir/report-next.json" &&
    mv "$review_dir/report-next.json" "$review_dir/report.json"
)
```

Repeat the `readlint get` command while the status is `running`. A `complete` result contains the report. A finding flags a possible writing problem; an unsure answer means the model did not reach a firm verdict.

Read each note alongside its source passage, then choose edits yourself. The score is the model’s estimate of a writing problem, not a measurement of real readers. [Checks and findings](https://readlint.com/docs/concepts) explains each report field.

After a timeout or lost response, keep the same account, API origin, key and unmodified snapshot. Re-run `send.sh` on the same review directory to recover that submission; do not run preparation again merely to retry. The script asks for `SEND` again. Follow [Limits and recovery](https://readlint.com/docs/limits) for uncertain outcomes, transient failures, idempotency retention and expired reports. If sign-in or credits fail, stop and resolve account access before retrying.

For a revised article, run preparation again to make a new snapshot and key. A later worktree edit does not change a snapshot already saved. Retain or remove your local copies according to your own data policy; server-side report expiry does not remove local files.

## Try a disposable local repository

This fixture creates only a temporary repository with fictional text. It does not send anything. Run it from the readlint-clients root before trying your own writing.

```sh
recipe="$PWD/examples/git-review"
fixture=$(mktemp -d)
git -C "$fixture" init -q
git -C "$fixture" config user.name 'Local fixture'
git -C "$fixture" config user.email 'fixture@example.invalid'
mkdir -p "$fixture/docs"
cp "$recipe/article.md" "$fixture/docs/Release guide.md"
git -C "$fixture" add .
git -C "$fixture" -c core.hooksPath=/dev/null commit -qm 'Fixture base'
printf '\nAdd a task for the release notes.\n' >> "$fixture/docs/Release guide.md"
cd "$fixture"
review_dir=$(bash "$recipe/prepare.sh" unstaged \
  'docs/Release guide.md' "$HOME/.local/state/readlint/git-reviews")
```

To compare staged and working copies, stage that edit with `git add -- 'docs/Release guide.md'`, append a different sentence, and prepare each mode separately. Inspect the two saved files. The staged copy has the first edit; the unstaged copy has both. Stop here for a fully local exercise. A hosted run requires your explicit send and normal credits.
