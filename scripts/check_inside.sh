#!/usr/bin/env bash
# Invoked inside the offline container only.
set -euo pipefail
mkdir -p /tmp/home /tmp/work
cp -R /src/. /tmp/work/
cd /tmp/work
if [[ -n "${1:-}" ]]; then
  [[ "$1" =~ ^tests\.test_[A-Za-z0-9_]+$ ]] || {
    echo "Expected a tests.test_* module" >&2; exit 2
  }
  exec python -m unittest "$1"
fi
if [[ "${NIGHTSHIFT_INTEGRATION:-0}" == 1 ]]; then
  python -m unittest tests.test_orchestrator -q
  exit
fi
python -m compileall -q -x 'tests/fixtures/|nightshift/lab/assets/|nightshift/lab/hostkit/' nightshift tests scripts
python -m pip check
node --check nightshift/dashboard/app.js
node --check tests/frontend/check.js
python scripts/check_docs.py
bash scripts/check_quality.sh
python3 scripts/replay_results.py
python3 -m examples.two_loops
python -m unittest discover -s tests -t . -q
python -m nightshift tasks | tee /tmp/tasks.out
if [[ "$NUMPY" == with-numpy ]] && grep -q '^SKIP' /tmp/tasks.out; then
  echo "A bundled task was skipped despite NumPy being available." >&2
  exit 1
fi
python3 -m nightshift demo --no-serve --out runs/demo
python3 -m nightshift verify runs/demo
NIGHTSHIFT_ISOLATION=none python -m nightshift demo --no-serve --out runs/limited
python -m nightshift run --task tasks/law-discovery --backend scripted --control --run-dir runs/control
python - <<'PY'
from nightshift.ledger import Ledger

limited = Ledger.read_only("runs/limited")
assert limited.view().finished
assert {e.data["isolation"] for e in limited.events() if e.kind == "experiment.run_started"} == {"none"}
control = Ledger.read_only("runs/control").view()
assert control.finished and not control.findings and not control.malformed
PY
python -m build --wheel --sdist --no-isolation
python scripts/check_dist.py
