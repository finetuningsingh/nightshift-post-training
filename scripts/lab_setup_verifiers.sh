#!/usr/bin/env bash
# Fetch and pin the third-party verifier code the lab scorer uses. Nothing is vendored into the repository.
#
#   scripts/lab_setup_verifiers.sh [--verify-only] [--nltk-data DIR] <third_party_dir>
#
# <third_party_dir> is <lab>/third_party (LabLayout.third_party_dir). It ends up holding
#   IFBench/        allenai/IFBench at the commit pinned in scripts/lab_pins.json (verifies the test split; its README says the package
#                   bundles the test file, so this directory lives on the control host only)
#   open-instruct/  allenai/open-instruct, sparse checkout of open_instruct/IFEvalG only, at the pinned commit (dev and selection verifier)
# then the sha256 of every file the scorer executes is checked against scripts/lab_pins.json. The scorer repeats that check before it
# imports anything. No downloaded code is run by this script.
#
# Python dependencies and NLTK data are NOT installed or downloaded by this script. Provision and pin them separately.
# Pass --nltk-data DIR to check locally that the required NLTK resources are already present under DIR (not hash-pinned).
#
# Environment: IFBENCH_URL and OPEN_INSTRUCT_URL override the clone sources (a local path works, for mirrors and for tests).
set -euo pipefail

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
pins="$here/lab_pins.json"
verify_only=0
check_nltk=0
nltk_dir=""
dest=""
while [ $# -gt 0 ]; do
  case "$1" in
    --verify-only) verify_only=1 ;;
    --nltk-data)
      [ $# -ge 2 ] || {
        echo "--nltk-data needs a directory" >&2
        exit 2
      }
      shift
      [ -n "$1" ] || {
        echo "--nltk-data needs a directory" >&2
        exit 2
      }
      check_nltk=1
      nltk_dir="$1"
      ;;
    -h | --help)
      sed -n '2,16p' "$0"
      exit 0
      ;;
    -*)
      echo "unknown option $1" >&2
      exit 2
      ;;
    *)
      [ -z "$dest" ] || {
        echo "unexpected extra argument $1" >&2
        exit 2
      }
      dest="$1"
      ;;
  esac
  shift
done
[ -n "$dest" ] || {
  echo "usage: $0 [--verify-only] [--nltk-data DIR] <third_party_dir>" >&2
  exit 2
}
[ -f "$pins" ] || {
  echo "missing $pins" >&2
  exit 2
}

pin() { python3 -I -c 'import json,sys; d=json.load(open(sys.argv[1])); print(d[sys.argv[2]][sys.argv[3]])' "$pins" "$1" "$2"; }
ifbench_commit="$(pin ifbench commit)"
oi_commit="$(pin open_instruct commit)"
ifbench_url="${IFBENCH_URL:-$(pin ifbench repo)}"
oi_url="${OPEN_INSTRUCT_URL:-$(pin open_instruct repo)}"

git_safe=(
  -c core.hooksPath=/dev/null
  -c core.symlinks=false
  -c filter.lfs.process=
  -c filter.lfs.smudge=
  -c filter.lfs.required=false
)

at_commit() { { [ -d "$1/.git" ] || [ -f "$1/.git" ]; } && [ "$(git -C "$1" rev-parse HEAD 2>/dev/null || true)" = "$2" ]; }

if [ "$verify_only" -eq 0 ]; then
  mkdir -p "$dest"
  if ! at_commit "$dest/IFBench" "$ifbench_commit"; then
    [ ! -e "$dest/IFBench" ] || {
      echo "$dest/IFBench exists but is not at $ifbench_commit; move it away" >&2
      exit 1
    }
    git "${git_safe[@]}" clone --quiet --no-checkout --no-recurse-submodules -- "$ifbench_url" "$dest/IFBench"
    git -C "$dest/IFBench" "${git_safe[@]}" checkout --quiet --detach "$ifbench_commit"
  fi
  if ! at_commit "$dest/open-instruct" "$oi_commit"; then
    [ ! -e "$dest/open-instruct" ] || {
      echo "$dest/open-instruct exists but is not at $oi_commit; move it away" >&2
      exit 1
    }
    git "${git_safe[@]}" clone --quiet --filter=blob:none --no-checkout --no-recurse-submodules -- "$oi_url" "$dest/open-instruct"
    git -C "$dest/open-instruct" sparse-checkout set open_instruct/IFEvalG
    git -C "$dest/open-instruct" "${git_safe[@]}" checkout --quiet --detach "$oi_commit"
  fi
fi

# verify every pinned file by content (reads files, runs nothing from them)
python3 -I - "$pins" "$dest" <<'PY'
import hashlib, json, os, stat, sys
pins = json.load(open(sys.argv[1]))
dest = sys.argv[2]
bad = []
def check(base, table):
    for rel, want in sorted(table.items()):
        p = os.path.join(base, rel)
        try:
            st = os.lstat(p)
            if not stat.S_ISREG(st.st_mode):
                bad.append(f"{p}: not a regular file"); continue
            got = hashlib.sha256(open(p, "rb").read()).hexdigest()
        except OSError as e:
            bad.append(f"{p}: {e.strerror}"); continue
        if got != want:
            bad.append(f"{p}: sha256 {got} != pinned {want}")
check(os.path.join(dest, "IFBench"), pins["ifbench"]["file_sha256"])
check(os.path.join(dest, "open-instruct", pins["open_instruct"]["ifevalg_dir"]), pins["open_instruct"]["ifevalg_sha256"])
if bad:
    print("verifier pins NOT satisfied:", *bad, sep="\n  ", file=sys.stderr)
    sys.exit(1)
print("verifier pins ok: IFBench %s, open-instruct %s" % (pins["ifbench"]["commit"][:12], pins["open_instruct"]["commit"][:12]))
PY

if [ "$check_nltk" -eq 1 ]; then
  # verify local presence of operator-provisioned NLTK resources without downloading or importing third-party code
  python3 -I - "$pins" "$nltk_dir" <<'PY'
import json, os, stat, sys
pins = json.load(open(sys.argv[1]))
nltk_dir = sys.argv[2]
subdirs = {
    "punkt": "tokenizers/punkt",
    "punkt_tab": "tokenizers/punkt_tab",
    "stopwords": "corpora/stopwords",
    "averaged_perceptron_tagger_eng": "taggers/averaged_perceptron_tagger_eng",
}
if not os.path.isdir(nltk_dir):
    print(
        f"NLTK data directory not found: {nltk_dir}\n"
        "Automated unpinned NLTK downloads are disabled. Provision the required NLTK resources separately.",
        file=sys.stderr,
    )
    sys.exit(1)
missing = []
for res in pins["nltk_resources"]:
    rel = subdirs.get(res)
    if rel is None:
        missing.append(f"{res}: unsupported resource name in pins")
        continue
    cat, _ = rel.split("/", 1)
    try:
        cat_st = os.lstat(os.path.join(nltk_dir, cat))
    except OSError:
        missing.append(f"{res} (expected {rel}/ or {rel}.zip)")
        continue
    if not stat.S_ISDIR(cat_st.st_mode):
        missing.append(f"{res} ({cat} must be a regular directory)")
        continue
    base = os.path.join(nltk_dir, rel)
    ok = False
    for cand, want_dir in ((base, True), (base + ".zip", False)):
        try:
            st = os.lstat(cand)
        except OSError:
            continue
        if want_dir and stat.S_ISDIR(st.st_mode):
            try:
                if any(os.scandir(cand)):
                    ok = True
                    break
            except OSError:
                pass
        if not want_dir and stat.S_ISREG(st.st_mode) and st.st_size > 0:
            ok = True
            break
    if not ok:
        missing.append(f"{res} (expected {rel}/ or {rel}.zip)")
if missing:
    print(
        f"NLTK resources missing in {nltk_dir} (automated unpinned NLTK downloads are disabled):",
        *missing,
        sep="\n  ",
        file=sys.stderr,
    )
    sys.exit(1)
print(f"NLTK data present in {nltk_dir} (operator-provisioned, not hash-pinned): export NLTK_DATA={nltk_dir}")
PY
else
  resources="$(python3 -I -c 'import json,sys; print(" ".join(json.load(open(sys.argv[1]))["nltk_resources"]))' "$pins")"
  echo "operator prerequisites (provision and pin separately): Python packages absl-py, langdetect, nltk, immutabledict, emoji==2.15.0, syllapy==0.7.2, setuptools<81"
  echo "operator prerequisites (provision separately, then export NLTK_DATA): NLTK resources $resources"
fi
