#!/usr/bin/env bash
set -euo pipefail

source_url="${GITHUB_SERVER_URL:-https://github.com}/${GITHUB_REPOSITORY:-pierrelepottier-kraken/kraken}"
docker build --tag kraken-python:ci \
  --label "org.opencontainers.image.source=$source_url" \
  --label "org.opencontainers.image.revision=$(git rev-parse HEAD)" \
  - < images/python/Dockerfile.base

# Version du lab utilisée comme exemple, même si le dépôt de job évolue ensuite.
job='https://github.com/pierrelepottier-kraken/kraken-bootstrap.git#74613fe8d1736f0dfb7ebbaf9ade2f2c38b35759'
# Utilise la même syntaxe que la base pour interpréter ONBUILD COPY --exclude.
printf '%s\n' 'FROM kraken-python:ci' | docker build --file - \
  --build-arg BUILDKIT_SYNTAX=docker/dockerfile:1.19 --tag kraken-python-smoke:ci "$job"

test "$(docker run --rm --entrypoint id kraken-python-smoke:ci -u)" -eq 1000
docker run --rm kraken-python-smoke:ci | grep -Fx 'Written: output/stations.parquet'
