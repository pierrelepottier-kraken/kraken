#!/usr/bin/env bash
set -euo pipefail

kind=${1:?Préciser dbt ou notebook}
artifacts=${2:?Préciser le dossier des artefacts du run}
case "$kind" in
  dbt|notebook) ;;
  *) echo "Type de job inconnu : $kind" >&2; exit 2 ;;
esac

mkdir -p "$artifacts/$kind"
reports=$(cd "$artifacts/$kind" && pwd)
rm -f -- "$reports/run_results.json" "$reports/manifest.json" "$reports/executed.ipynb"

scripts=$(cd "$(dirname "$0")" && pwd)
requirements=(-r "$scripts/requirements-$kind-ci.txt")
for file in requirements.txt requirements-dev.txt; do
  if [[ -f "$file" ]]; then requirements+=(-r "$file"); fi
done
python -m pip install "${requirements[@]}"

if [[ "$kind" == notebook ]]; then
  python -m nbqa ruff main.ipynb
  # Priorité au kernel de l'interpréteur qui vient d'installer les dépendances.
  jupyter_data=$(python -c 'import sys; print(sys.prefix + "/share/jupyter")')
  export JUPYTER_PATH="$jupyter_data${JUPYTER_PATH:+:$JUPYTER_PATH}"
  python -m papermill --kernel python3 main.ipynb "$reports/executed.ipynb"
  test -s "$reports/executed.ipynb"
else
  export DBT_PROFILES_DIR="$PWD" DBT_SEND_ANONYMOUS_USAGE_STATS=false
  if [[ -f packages.yml || -f dependencies.yml ]]; then dbt deps; fi

  # dbt connaît les chemins du projet, y compris si models/ a été renommé.
  # Le sélecteur exclut les packages tiers et les dossiers générés.
  sources=$(dbt ls --quiet --select package:this --output path)
  sql_files=()
  while IFS= read -r file; do
    if [[ "$file" == *.sql ]]; then sql_files+=("$file"); fi
  done <<< "$sources"
  if (( ${#sql_files[@]} )); then
    sqlfluff lint --dialect duckdb --templater dbt -- "${sql_files[@]}"
  fi
  dbt build --write-json --target-path "$reports"
  test -s "$reports/manifest.json"
  test -s "$reports/run_results.json"
fi
