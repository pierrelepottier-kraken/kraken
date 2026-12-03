#!/usr/bin/env bash
set -euo pipefail

job_type=${1:?Préciser python, dbt ou notebook}
case "$job_type" in
  python)
    # Version du lab utilisée comme exemple, même si le dépôt de job évolue ensuite.
    context='https://github.com/pierrelepottier-kraken/stations-python.git#74613fe8d1736f0dfb7ebbaf9ade2f2c38b35759'
    output=output/stations.parquet
    ;;
  dbt) context=tests/fixtures/dbt; output=target/run_results.json ;;
  notebook) context=tests/fixtures/notebook; output=reports/executed.ipynb ;;
  *) echo "Type inconnu : $job_type" >&2; exit 2 ;;
esac

source_url="${GITHUB_SERVER_URL:-https://github.com}/${GITHUB_REPOSITORY:-pierrelepottier-kraken/kraken}"
base="kraken-$job_type:ci"
recipes="images/$job_type"
if [[ -n "${RUNNER_TEMP:-}" ]]; then
  proofs="$RUNNER_TEMP/preuves-$job_type"
else
  proofs=$(mktemp -d "${TMPDIR:-/tmp}/preuves-$job_type.XXXXXX")
fi
echo "Preuves du test : $proofs"

docker build --tag "$base" \
  --label "org.opencontainers.image.source=$source_url" \
  --label "org.opencontainers.image.revision=$(git rev-parse HEAD)" \
  - < "$recipes/Dockerfile.base"

build_job() {
  local mode=$1 image=$2
  shift 2
  if [[ "$mode" == standalone ]]; then
    docker build --tag "$image" --file - "$@" "$context" < "$recipes/Dockerfile.standalone"
  else
    printf 'FROM %s\n' "$base" | docker build --file - \
      --build-arg BUILDKIT_SYNTAX=docker/dockerfile:1.19 --tag "$image" "$@" "$context"
  fi
}

for mode in standalone base; do
  image="kraken-$job_type-$mode-job:ci"
  build_job "$mode" "$image"
  test "$(docker run --rm --entrypoint id "$image" -u)" -eq 1000
  folder="$proofs/$mode"
  mkdir -p "$folder"
  container=$(docker create "$image")
  trap 'docker rm -f "$container" >/dev/null' EXIT
  status=0
  docker start --attach "$container" || status=$?
  docker cp "$container:/job/$output" "$folder/"
  test "$status" -eq 0
  test "$(docker inspect --format '{{.State.ExitCode}}' "$container")" -eq 0
  docker rm "$container" >/dev/null
  trap - EXIT

  docker run --rm -i --entrypoint python \
    --volume "$PWD/tests/check_image_output.py:/verify.py:ro" \
    "$image" /verify.py "$job_type" < "$folder/${output##*/}"

  if [[ "$job_type" == python || ( "$job_type" == dbt && "$mode" == base ) ]]; then
    volume_image="kraken-$job_type-$mode-job:ci-volume"
    build_job "$mode" "$volume_image" --build-arg KRAKEN_OUTPUT_DIR=/resultats
    test "$(docker run --rm --entrypoint id "$volume_image" -u)" -eq 1000
    volume=$(docker volume create)
    trap 'docker volume rm "$volume" >/dev/null' EXIT
    docker run --rm --mount "type=volume,source=$volume,target=/resultats" \
      --env OUTPUT_DIR=/resultats "$volume_image"
    docker run --rm --mount "type=volume,source=$volume,target=/resultats,readonly" \
      --volume "$PWD/tests/check_image_output.py:/verify.py:ro" --entrypoint sh \
      "$volume_image" -c 'python /verify.py "$1" < "/resultats/$2"' sh "$job_type" "${output##*/}"
    docker volume rm "$volume" >/dev/null
    trap - EXIT
  fi
done
