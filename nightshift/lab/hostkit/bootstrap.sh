#!/usr/bin/env bash
# One-time setup of a fresh rental: the Axolotl 0.19.0 environment, the vLLM 0.32.0 environment and the pinned Glimmer weights.
# Every program, package and data file comes from the operator's verified inputs (nightshift/lab/gpu_inputs.py describes the directory, which
# the trainer uploads to $LAB_OPT/stage/inputs) or is downloaded and checked against a sha256 in those inputs. A missing, changed or unlisted
# input stops the script before it installs anything. Nothing is built from source. Not run on a GPU in this form.
#
# The historical study installed the same direct requirements without hashes. For reference, its stack was:
#   Axolotl environment: torch==2.12.1 and torchvision==0.27.1 (cu130), axolotl==0.19.0, flash-attn==2.8.3 where nvcc existed
#     (required for pack_muse_v0, optional for the SDPA configs), and cut-cross-entropy[transformers] built from
#     https://github.com/axolotl-ai-cloud/ml-cross-entropy.git at 4dfa52212d0552805aec5a6a2176c0abbea277d2
#   vLLM environment: vllm==0.32.0 and huggingface_hub
#   verifier environment: nltk==3.10.4, langdetect==1.0.9, immutabledict==4.3.1, absl-py==2.5.1, and the NLTK data packages punkt, punkt_tab,
#     stopwords and averaged_perceptron_tagger_eng
# The two source builds now have to arrive as wheels the operator built and hashed.
#
# Idempotent: each step leaves a marker that names the inputs it used. A marker from other inputs does not count.
# Secrets: an optional HF_TOKEN in the environment is used for the download and
# never written to disk by this script. Writes $LAB_OPT/bootstrap.done (JSON with the seconds each step took).
set -euo pipefail
HOSTKIT="${HOSTKIT:-$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)}"
# shellcheck source=lib/env.sh
source "$HOSTKIT/lib/env.sh"

INPUTS="$LAB_OPT/stage/inputs"
WEIGHTS_PINS="$INPUTS/weights-$GLIMMER_REVISION.sha256"
UV="$LAB_OPT/uv/bin/uv"
verify() { "$PY" -I "$HOSTKIT/lib/verify_sha256.py" "$@"; }

for f in "$INPUTS/inputs.sha256" "$INPUTS/uv.txt" "$INPUTS/axolotl.txt" "$INPUTS/vllm.txt" "$INPUTS/verify.txt" "$WEIGHTS_PINS"; do
  [ -s "$f" ] || { echo "[bootstrap] required operator input $f is missing; nothing installed" >&2; exit 1; }
done
verify "$INPUTS" "$INPUTS/inputs.sha256" --exact || { echo "[bootstrap] the operator inputs do not match inputs.sha256; nothing installed" >&2; exit 1; }
INPUTS_ID=$(sha256sum "$INPUTS/inputs.sha256" | cut -d" " -f1)

mkdir -p "$LAB_OPT" "$LAB_WORK" "$LAB_MODELS"
T_TOTAL=$(date +%s)
step() { # step NAME COMMAND...: run once, remember it, time it (seconds go to .bootstrap.NAME.secs)
  local name=$1; shift
  if [ "$(cat "$LAB_OPT/.bootstrap.$name.done" 2>/dev/null)" = "$INPUTS_ID" ]; then echo "[bootstrap] $name: already done"; return 0; fi
  echo "[bootstrap] $name: start"
  local t0; t0=$(date +%s)
  "$@"
  echo $(( $(date +%s) - t0 )) > "$LAB_OPT/.bootstrap.$name.secs"
  echo "$INPUTS_ID" > "$LAB_OPT/.bootstrap.$name.done"
  echo "[bootstrap] $name: done in $(cat "$LAB_OPT/.bootstrap.$name.secs") s"
}
secs() { cat "$LAB_OPT/.bootstrap.$1.secs" 2>/dev/null || echo 0; }

check_machine() {
  command -v nvidia-smi >/dev/null || { echo "no nvidia-smi: not a GPU machine" >&2; return 1; }
  nvidia-smi --query-gpu=name,memory.total,driver_version,compute_cap --format=csv,noheader | tee "$LAB_OPT/gpu.txt"
  df -h "$LAB_OPT" "$LAB_MODELS" > "$LAB_OPT/disk.txt"
  command -v python3 >/dev/null || { echo "python3 missing" >&2; return 1; }
}

must_be_new() { # a leftover directory was not built by a finished step from these inputs, so its contents are unknown
  [ ! -e "$1" ] || { echo "[bootstrap] $1 exists but was not built from these inputs; use a fresh rental" >&2; return 1; }
}

install_uv() { # always the locked uv, never one that happens to be on PATH
  must_be_new "$LAB_OPT/uv" || return 1
  local links=()
  [ ! -d "$INPUTS/wheels" ] || links=(--find-links "$INPUTS/wheels")
  PIP_CONFIG_FILE=/dev/null "$PY" -m pip install --quiet --isolated --no-input --no-deps --require-hashes --only-binary :all: \
    ${links[@]+"${links[@]}"} --target "$LAB_OPT/uv" -r "$INPUTS/uv.txt"
}

make_env() { # make_env VENV LOCK: exact versions, sha256-checked wheels only. uv checks the sha256 of a Python it has to download.
  must_be_new "$1" || return 1
  "$UV" --no-config venv --python 3.12 "$1"
  local links=()
  [ ! -d "$INPUTS/wheels" ] || links=(--find-links "$INPUTS/wheels")
  "$UV" --no-config pip install --python "$1/bin/python" --require-hashes --only-binary :all: ${links[@]+"${links[@]}"} -r "$2"
}

make_axolotl_env() {
  UV_TORCH_BACKEND=cu130 make_env "$AXOLOTL_VENV" "$INPUTS/axolotl.txt"
  "$UV" --no-config pip check --python "$AXOLOTL_VENV/bin/python"
}

make_vllm_env() { make_env "$VLLM_VENV" "$INPUTS/vllm.txt"; }

make_verify_env() { # the pinned IFEvalG checkers need nltk, langdetect, immutabledict, absl-py and the NLTK data; a recipe's plain `python3` must be able to run them
  make_env "$VERIFY_VENV" "$INPUTS/verify.txt"
  must_be_new "$NLTK_DATA" || return 1
  umask 022   # nltk refuses a data directory that is, or sits under, a group- or world-writable directory
  mkdir -p "$NLTK_DATA"
  chmod go-w "$NLTK_DATA"
  cp -R "$INPUTS/nltk_data/." "$NLTK_DATA/"
  mkdir -p "$LAB_OPT/bin"
  printf '#!/usr/bin/env bash\nexec %q "$@"\n' "$VERIFY_VENV/bin/python" > "$LAB_OPT/bin/python3"
  chmod 0755 "$LAB_OPT/bin/python3"
}

download_weights() { # fetch only the files the pins name; verify_weights decides whether they are the right ones
  # LIVE 2026-11-05: Xet stopped writing the large pinned shard while its connection
  # controller repeatedly reported a struggling connection. Ordinary HTTP ranges
  # progressed on the same rental. Keep the Hub downloader on its HTTP transport.
  export HF_HUB_DISABLE_XET="${HF_HUB_DISABLE_XET:-1}"
  "$VLLM_VENV/bin/python" - "$GLIMMER_REPO" "$GLIMMER_REVISION" "$GLIMMER_BASE" "$WEIGHTS_PINS" <<'PY'
import os, sys
repo, rev, dest, pins = sys.argv[1:5]
names = [line.rstrip("\n").split("  ", 1)[1] for line in open(pins) if line.strip()]
if all(os.path.isfile(os.path.join(dest, n)) for n in names):
    sys.exit(0)  # the operator's image already holds them
from huggingface_hub import snapshot_download
snapshot_download(repo_id=repo, revision=rev, local_dir=dest, allow_patterns=names, token=os.environ.get("HF_TOKEN") or None)
PY
}

verify_weights() { # runs every time; serve.sh refuses to start without the installed pins
  verify "$GLIMMER_BASE" "$WEIGHTS_PINS" --exact || { echo "[bootstrap] the base weights do not match their pins" >&2; return 1; }
  install -m 0644 "$WEIGHTS_PINS" "$LAB_OPT/weights.sha256"
}

step machine check_machine
step uv install_uv
step axolotl_env make_axolotl_env
step vllm_env make_vllm_env
step verify_env make_verify_env
step weights download_weights
verify_weights
printf '{"download_s": %s, "env_s": %s, "total_s": %s}\n' "$(secs weights)" "$(( $(secs axolotl_env) + $(secs vllm_env) ))" "$(( $(date +%s) - T_TOTAL ))" > "$LAB_OPT/bootstrap.done"
echo "[bootstrap] ok"
