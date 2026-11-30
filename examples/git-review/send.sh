#!/usr/bin/env bash
# Explicitly submit the saved snapshot using its original retry identity.
set -euo pipefail
umask 077
[ "$#" -eq 1 ] || { printf 'Usage: bash send.sh PRIVATE_REVIEW_DIRECTORY\n' >&2; exit 1; }
state=$1
# Refuse changed source, unsafe permissions or a different API origin.
input=$(python3 - "$state" <<'PY'
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
from uuid import UUID
state = Path(sys.argv[1]).resolve()
for path in [state, state / 'selection.json', state / 'key.txt']:
    if path.is_symlink() or path.stat().st_uid != os.getuid() or stat.S_IMODE(path.stat().st_mode) & 0o077:
        raise SystemExit('Keep the snapshot directory and files private to your user.')
selection = json.loads((state / 'selection.json').read_text())
if selection['input'] not in {'input.md', 'input.mdx'}:
    raise SystemExit('Invalid snapshot name.')
source = state / selection['input']
if source.is_symlink() or source.stat().st_uid != os.getuid() or stat.S_IMODE(source.stat().st_mode) & 0o077:
    raise SystemExit('Keep the snapshot file private to your user.')
if hashlib.sha256(source.read_bytes()).hexdigest() != selection['sha256']:
    raise SystemExit('Snapshot changed. Prepare a new review for revised source.')
if os.environ.get('READLINT_BASE_URL', 'https://api.readlint.com') != selection['base_url']:
    raise SystemExit('Restore the original READLINT_BASE_URL before retrying.')
UUID((state / 'key.txt').read_text().strip())
print(source)
PY
)
printf 'Review the saved input and selection.json. This sends the whole article and uses normal account credits. Type SEND: ' >&2
IFS= read -r answer
[ "$answer" = SEND ] || { printf 'Nothing sent.\n' >&2; exit 1; }
# A failed request must not truncate the previous successful response.
response=$(mktemp "$state/response.XXXXXXXX")
if uvx --from readlint==0.6.0 readlint check "$input" \
  --idempotency-key "$(cat "$state/key.txt")" --json > "$response"; then
  mv "$response" "$state/submission.json"
  cat "$state/submission.json"
else
  rm -f "$response"
  exit 1
fi
