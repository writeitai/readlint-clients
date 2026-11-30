#!/usr/bin/env bash
# Run from the Git root. Preparation never calls readlint or the network.
set -euo pipefail
umask 077
fail() { printf '%s\n' "$1" >&2; exit 1; }
[ "$#" -eq 3 ] || fail 'Usage: bash prepare.sh unstaged|staged REPO_RELATIVE_PATH PRIVATE_PARENT'
mode=$1
article_path=$2
parent=$3
case "$mode" in unstaged|staged) ;; *) fail 'Choose unstaged or staged.' ;; esac
case "$article_path" in
  /*|../*|*/../*|*/..|..) fail 'Use a path inside the Git root.' ;;
esac
case "$article_path" in *.md|*.mdx) ;; *) fail 'Choose one .md or .mdx file.' ;; esac
repo=$(git rev-parse --show-toplevel)
[ "$(pwd -P)" = "$(cd "$repo" && pwd -P)" ] || fail 'Run from the Git root.'
# No path splitting or wildcard expansion: treat the whole argument literally.
export GIT_LITERAL_PATHSPECS=1
stage=$(git ls-files --format='%(stage)' -- "$article_path")
[ "$stage" = 0 ] || fail 'Choose a tracked, unconflicted file; stage a new file first.'
file_mode=$(git ls-files --format='%(objectmode)' -- "$article_path")
case "$file_mode" in 100644|100755) ;; *) fail 'Choose a regular file, not a symlink or submodule.' ;; esac
if [ "$mode" = staged ]; then
  diff_args=(--no-ext-diff --cached)
else
  diff_args=(--no-ext-diff)
  [ -f "$article_path" ] && [ ! -L "$article_path" ] || fail 'The worktree file is deleted or is not a regular file.'
fi
if git diff --quiet "${diff_args[@]}" -- "$article_path"; then
  fail 'No changes in the selected version. Try the other mode.'
else
  [ "$?" -eq 1 ] || fail 'Git could not compare this path.'
fi
# Resolve parent symlinks before checking that private files stay outside Git.
parent=$(python3 - "$parent" "$repo" <<'PY'
from pathlib import Path
import sys
parent, repo = (Path(value).resolve() for value in sys.argv[1:])
if parent == repo or repo in parent.parents:
    raise SystemExit('Choose a private parent directory outside this repository.')
parent.mkdir(parents=True, exist_ok=True, mode=0o700)
print(parent)
PY
)
state=$(mktemp -d "$parent/review.XXXXXXXX")
trap 'rm -rf -- "$state"' EXIT
input="$state/input.${article_path##*.}"
if [ "$mode" = staged ]; then
  git cat-file blob ":0:$article_path" > "$input"
else
  cat -- "$article_path" > "$input"
fi
python3 - "$state" "$input" "$mode" "$article_path" <<'PY'
import hashlib
import json
from pathlib import Path
import os
import sys
from uuid import uuid4
state, source = (Path(value) for value in sys.argv[1:3])
raw = source.read_bytes()
# The Python CLI reads UTF-8 text with universal newline conversion.
try:
    text = source.read_text(encoding='utf-8')
except UnicodeError:
    raise SystemExit('Choose a UTF-8 file.')
metadata = dict(mode=sys.argv[3], path=sys.argv[4], input=source.name,
                sha256=hashlib.sha256(raw).hexdigest(),
                base_url=os.environ.get('READLINT_BASE_URL', 'https://api.readlint.com'))
(state / 'selection.json').write_text(json.dumps(metadata, indent=2) + '\n')
(state / 'key.txt').write_text(str(uuid4()) + '\n')
print(json.dumps(metadata, indent=2), file=sys.stderr)
print('Snapshot preview (JSON-escaped lines; CRLF becomes LF in the CLI):', file=sys.stderr)
for line in text.splitlines(keepends=True):
    print(json.dumps(line, ensure_ascii=True), file=sys.stderr)
PY
trap - EXIT
printf '%s\n' "$state"
