#!/usr/bin/env bash
set -euo pipefail

job=${1:?Indiquer le dossier du job}
scripts=$(cd "$(dirname "$0")" && pwd)
kind=$(python "$scripts/detect.py" "$job")
if [[ "$kind" != python ]]; then
  echo "Le pipeline des dépôts de jobs prend en charge Python à ce stade. Type détecté : $kind." >&2
  exit 1
fi

if [[ -e "$job/kraken.yml" ]]; then
  python "$scripts/render_dag.py" validate "$job/kraken.yml" >&2
fi
printf '%s\n' "$kind"
