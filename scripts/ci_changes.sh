#!/usr/bin/env bash
set -euo pipefail
python=true
typescript=true
contract=true
prefect=true
if [[ "${GITHUB_EVENT_NAME:-}" == pull_request ]]; then
  files=$(git diff --no-renames --name-only "$BASE_SHA" "$HEAD_SHA")
  python=false
  typescript=false
  contract=false
  prefect=false
  while IFS= read -r file; do
    case "$file" in
      README.md|AGENTS.md|LICENSE|docs/*|.agents/*|skills-lock.json|sdk/typescript/README.md|sdk/typescript/LICENSE|'') ;;
      examples/export_saved_report/*.md) ;;
      examples/export_saved_report/*) python=true ;;
      examples/prefect-review/*.md) ;;
      examples/prefect-review/*) prefect=true ;;
      examples/cache-refresh-choice/*.md) ;;
      examples/cache-refresh-choice/*) python=true ;;
      examples/deployment-traffic-switch/*.md) ;;
      examples/deployment-traffic-switch/*) python=true ;;
      src/*|tests/*|pyproject.toml|uv.lock|scripts/smoke.py) python=true; contract=true ;;
      sdk/typescript/*) typescript=true; contract=true ;;
      contracts/fixtures.json) typescript=true; contract=true ;;
      contracts/*|scripts/check_contract.py) contract=true ;;
      *) python=true; typescript=true; contract=true; prefect=true ;;
    esac
  done <<< "$files"
fi
printf 'python=%s\ntypescript=%s\ncontract=%s\nprefect=%s\n' "$python" "$typescript" "$contract" "$prefect" >> "$GITHUB_OUTPUT"
