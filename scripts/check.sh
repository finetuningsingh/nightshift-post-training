#!/usr/bin/env bash
# The same entry point is used locally and on GitHub's hosted runners.
set -euo pipefail
cd "$(dirname "$0")/.."
if [[ $# == 0 && "${NIGHTSHIFT_INTEGRATION:-0}" == 0 ]]; then
  bash scripts/check.sh 3.12 with-numpy
  NIGHTSHIFT_INTEGRATION=1 bash scripts/check.sh 3.12 with-numpy
  exec bash scripts/check.sh browser
fi
if [[ $# == 1 && "$1" == browser ]]; then
  image=nightshift-check:browser
  DOCKER_BUILDKIT=1 docker build -t "$image" docker/browser
  exec python3 scripts/check_source.py "$image" browser
fi
version="${1:-3.12}"
numpy="${2:-with-numpy}"
case "$version" in 3.11 | 3.12 | 3.13) ;; *)
  echo "Expected 3.11, 3.12 or 3.13" >&2; exit 2
  ;;
esac
case "$numpy" in with-numpy | without-numpy) ;; *)
  echo "Choose with-numpy or without-numpy" >&2; exit 2
  ;;
esac
image="nightshift-check:$version-$numpy"
# Only the dependency locks enter the build. Tests run without network access.
DOCKER_BUILDKIT=1 docker build --build-arg "PYTHON=$version" --build-arg "NUMPY=$numpy" -t "$image" docker/ci
exec python3 scripts/check_source.py "$image" "$numpy" "${3:-}"
