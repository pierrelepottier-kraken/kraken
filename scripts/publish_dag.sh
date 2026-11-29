#!/usr/bin/env bash
set -euo pipefail

if [[ $# -lt 2 || $# -gt 3 ]]; then
  echo "Usage : bash scripts/publish_dag.sh DAG.py DEPOT_DEPLOYMENTS [SHA_SOURCE]" >&2
  exit 2
fi

source_dag=$1
remote=$2
source_sha=${3:-}
name=${source_dag##*/}
if [[ ! -f "$source_dag" || ! "$name" =~ ^[a-zA-Z0-9_][a-zA-Z0-9_.-]*\.py$ ]]; then
  echo "Fichier DAG Python attendu : $source_dag" >&2
  exit 2
fi
if [[ -n "$source_sha" && ! "$source_sha" =~ ^[[:xdigit:]]{40}$ ]]; then
  echo "Le SHA source doit comporter 40 caractères hexadécimaux." >&2
  exit 2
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
if [[ -L "$checkout/$name" || -d "$checkout/$name" ]]; then
  echo "La destination $name doit être un fichier ordinaire." >&2
  exit 1
fi
if [[ -f "$checkout/$name" ]] && cmp -s "$source_dag" "$checkout/$name"; then
  echo "$name est déjà à jour."
  exit 0
fi
install -m 644 "$source_dag" "$checkout/$name"
cd "$checkout"
git config user.name 'Kraken CI'
git config user.email 'kraken-ci@users.noreply.github.com'
git add -- "$name"
git commit --quiet -m "Déployer $name${source_sha:+ ($source_sha)}"

for attempt in 1 2 3 4; do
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
  if ! git diff --quiet "$previous" origin/main -- "$name"; then
    if git diff --quiet HEAD origin/main -- "$name"; then
      echo "$name a déjà été publié par un autre run."
      exit 0
    fi
    echo "Un autre run a modifié $name. Publication interrompue." >&2
    exit 1
  fi
  if [[ "$attempt" == 4 ]]; then break; fi
  git rebase origin/main
done

echo "Publication en échec après $attempt tentatives simultanées." >&2
exit 1
