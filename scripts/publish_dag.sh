#!/usr/bin/env bash
set -euo pipefail

if [[ $# -lt 2 || $# -gt 4 ]]; then
  echo "Usage : bash scripts/publish_dag.sh DAG.py DEPOT_DEPLOYMENTS [SHA_SOURCE [dev|prod]]" >&2
  exit 2
fi

source_dag=$1
remote=$2
source_sha=${3:-}
stage=${4:-}
name=${source_dag##*/}
if [[ ! -f "$source_dag" || ! "$name" =~ ^[a-zA-Z0-9_][a-zA-Z0-9_.-]*\.py$ ]]; then
  echo "Fichier DAG Python attendu : $source_dag" >&2
  exit 2
fi
if [[ -n "$source_sha" && ! "$source_sha" =~ ^[[:xdigit:]]{40}$ ]]; then
  echo "Le SHA source doit comporter 40 caractères hexadécimaux." >&2
  exit 2
fi
destination=$name
if [[ -n "$stage" ]]; then
  if [[ "$stage" != dev && "$stage" != prod ]] || [[ -z "$source_sha" || "$name" != *-"$stage".py ]]; then
    echo "La publication attend le SHA source et un fichier <job>-dev.py ou <job>-prod.py." >&2
    exit 2
  fi
  job=${name%-"$stage".py}
  destination="dags/$stage/$name"
fi

# Les fichiers lus viennent de Git. Ils ne sont jamais exécutés par le runner.
generated_for() {
  local file=$1 dag_id=$2
  [[ -f "$file" && ! -L "$file" ]] &&
    [[ "$(head -n 1 "$file")" == "# Généré par Kraken à partir du manifeste du dépôt $job." ]] &&
    grep -Fxq -- "    dag_id='$dag_id'," "$file"
}

pinned_image() {
  sed -nE "s/^        image='([a-z0-9][a-z0-9.\/:_-]*:$source_sha@sha256:[a-f0-9]{64})',$/\1/p" "$1"
}
if [[ -n "$stage" ]]; then
  image=$(pinned_image "$source_dag")
  if ! generated_for "$source_dag" "$job-$stage" || [[ -z "$image" || "$image" == *$'\n'* ]]; then
    echo "DAG invalide pour $job-$stage : vérifier le SHA et le digest de l’image." >&2
    exit 1
  fi
fi

deploy_key=${KRAKEN_DEPLOY_KEY:-}
unset KRAKEN_DEPLOY_KEY
checkout=$(mktemp -d)
started_agent=false
cleanup() {
  if [[ "$started_agent" == true ]]; then ssh-agent -k >/dev/null; fi
  rm -rf -- "$checkout"
}
trap cleanup EXIT
if [[ -n "$deploy_key" ]]; then
  eval "$(ssh-agent -s)" >/dev/null
  started_agent=true
  printf '%s\n' "$deploy_key" | ssh-add - >/dev/null
  unset deploy_key
fi
export GIT_TERMINAL_PROMPT=0
export GIT_SSH_COMMAND="${GIT_SSH_COMMAND:-ssh -o BatchMode=yes -o StrictHostKeyChecking=yes}"

git clone --quiet --branch main --single-branch -- "$remote" "$checkout"
if [[ -n "$stage" ]]; then
  for directory in dags "dags/$stage"; do
    if [[ -L "$checkout/$directory" || ( -e "$checkout/$directory" && ! -d "$checkout/$directory" ) ]]; then
      echo "Répertoire GitOps invalide : $directory" >&2
      exit 1
    fi
  done
  mkdir -p -- "$checkout/dags/$stage"
fi
if [[ -L "$checkout/$destination" || -d "$checkout/$destination" ]]; then
  echo "La destination $destination doit être un fichier ordinaire." >&2
  exit 1
fi
if [[ -n "$stage" && -f "$checkout/$destination" ]] && ! generated_for "$checkout/$destination" "$job-$stage"; then
  echo "Publication interrompue : vérifier l’origine de $destination." >&2
  exit 1
fi
verify_dev() {
  if [[ "$stage" != prod ]]; then return; fi
  local dev_dir="$checkout/dags/dev" dev_dag="$checkout/dags/dev/$job-dev.py"
  if [[ -L "$checkout/dags" || -L "$dev_dir" ]] || ! generated_for "$dev_dag" "$job-dev" ||
     [[ "$(pinned_image "$dev_dag")" != "$image" ]]; then
    echo "Promotion refusée : le DAG dev de $job ne déploie pas ce SHA et ce digest." >&2
    return 1
  fi
}
verify_dev
paths=("$destination")
if [[ "$stage" == prod ]]; then
  paths+=("$job.py")
  if [[ -e "$checkout/$job.py" || -L "$checkout/$job.py" ]]; then
    if [[ -e "$checkout/$destination" ]] || ! generated_for "$checkout/$job.py" "$job"; then
      echo "Migration interrompue : vérifier l’origine de $job.py." >&2
      exit 1
    fi
    git -C "$checkout" rm -- "$job.py"
  fi
fi
install -m 644 "$source_dag" "$checkout/$destination"
cd "$checkout"
git config user.name 'Kraken CI'
git config user.email 'kraken-ci@users.noreply.github.com'
git add -- "$destination"
if git diff --cached --quiet; then
  echo "$destination est déjà à jour."
  exit 0
fi
git commit --quiet -m "Déployer $name${source_sha:+ ($source_sha)}"

for attempt in 1 2 3 4; do
  verify_dev
  if git push origin HEAD:refs/heads/main; then exit 0; fi

  previous=$(git rev-parse origin/main)
  git fetch --quiet origin
  if [[ "$(git rev-parse origin/main)" == "$previous" ]]; then
    echo "Push refusé sans nouveau commit sur deployments/main." >&2
    exit 1
  fi
  if ! git merge-base --is-ancestor "$previous" origin/main; then
    echo "L’historique de deployments/main a changé. Publication interrompue." >&2
    exit 1
  fi
  if ! git diff --quiet "$previous" origin/main -- "${paths[@]}" &&
     ! git diff --quiet HEAD origin/main -- "${paths[@]}"; then
    echo "Un autre run a modifié $destination. Publication interrompue." >&2
    exit 1
  fi
  if [[ "$attempt" == 4 ]]; then break; fi
  git rebase origin/main
done

echo "Publication en échec après $attempt tentatives simultanées." >&2
exit 1
