#!/usr/bin/env bash
set -euo pipefail

job=${1:?Indiquer le dossier du job}
scripts=$(cd "$(dirname "$0")" && pwd)
kind=$(python "$scripts/detect.py" "$job")

if [[ -e "$job/kraken.yml" ]]; then
  output_dir=$(python "$scripts/render_dag.py" validate "$job/kraken.yml" --print-output-dir)
  if [[ -n "${GITHUB_OUTPUT:-}" ]]; then
    printf 'scheduled=true\noutput_dir=%s\n' "$output_dir" >> "$GITHUB_OUTPUT"
  fi
fi
printf '%s\n' "$kind"
