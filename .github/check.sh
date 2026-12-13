#!/usr/bin/env bash
set -euo pipefail

report="${RUNNER_TEMP:?}/static-analysis.md"
{
    printf '\n## %s\n\n' "$1"
    shift
    printf '```text\n$ %s\n' "$*"
} >> "$report"

status=0
"$@" 2>&1 | tee -a "$report" || status=$?
printf '\n```\n\nКод возврата: %d\n' "$status" >> "$report"
exit "$status"
