"""The operator's verified inputs for a GPU rental, checked on the control host before anything is rented.

The release ships no lock for the GPU stack and no hash of the base weights. The operator prepares one directory and names it in
``LAB_GPU_INPUTS``:

* ``inputs.sha256``: ``<sha256>  <relative path>`` for every other file in the directory, and no others;
* ``uv.txt``, ``axolotl.txt``, ``vllm.txt``, ``verify.txt``: complete requirement locks, every line ``name==version`` with sha256 hashes;
* ``weights-<revision>.sha256``: the pins of every file of the base checkpoint at that revision;
* ``nltk_data/``: the NLTK resources the checkers read;
* ``wheels/`` (optional): wheels the operator built, each of them named with its hash in a lock.

``hostkit/bootstrap.sh`` checks the same manifest again on the rental and installs from these files only. These checks show that the inputs
are complete and unchanged since the operator hashed them. They do not show that the packages are safe or that the stack works on a GPU.
"""

from __future__ import annotations

import re
import shutil
from pathlib import Path, PurePosixPath
from typing import Optional

from nightshift.lab import gpu_remote as remote
from nightshift.lab.contracts import GpuError, TrainerError
from nightshift.lab.rewards import NLTK_RESOURCES

MANIFEST = "inputs.sha256"
# The direct requirements of the historical stack (hostkit/bootstrap.sh records how they were installed). None: any version, because the
# study did not pin one or pinned a source commit that a wheel version cannot show.
LOCK_PINS: dict[str, dict[str, Optional[str]]] = {
    "uv.txt": {"uv": None},
    "axolotl.txt": {
        "torch": "2.12.1",
        "torchvision": "0.27.1",
        "axolotl": "0.19.0",
        "cut-cross-entropy": None,
        "flash-attn": "2.8.3",
    },
    "vllm.txt": {"vllm": "0.32.0", "huggingface-hub": None},
    "verify.txt": {"nltk": "3.10.4", "langdetect": "1.0.9", "immutabledict": "4.3.1", "absl-py": "2.5.1"},
}
OPTIONAL_PACKAGES = frozenset({"flash-attn"})  # SDPA recipes can omit it. pack_muse_v0 requires it.
_PIN = re.compile(r"([0-9a-f]{64})  (\S.*)")
_INDEX = re.compile(r"--(?:extra-)?index-url[ =]https://\S+")
_REQUIREMENT = re.compile(
    r"([A-Za-z0-9][A-Za-z0-9._-]*)(?:\[[A-Za-z0-9._, -]*\])?==([A-Za-z0-9.!+_-]+)"  # name[extras]==version
    r"\s*(?:;(?:(?!--)[^#])*)?"  # environment marker
    r"(?:\s*--hash=sha256:[0-9a-f]{64})+"
)


def _refuse(why: str) -> TrainerError:
    return TrainerError(f"GPU inputs refused, nothing was rented: {why}. See nightshift/lab/hostkit/README.md.")


def _read_pins(path: Path) -> dict[str, str]:
    pins: dict[str, str] = {}
    for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        m = _PIN.fullmatch(line)
        if m is None or m[2].startswith("/") or ".." in m[2].split("/") or m[2] in pins:
            raise _refuse(f"{path.name} line {n} is not a unique '<sha256>  <relative path>' pin")
        pins[m[2]] = m[1]
    return pins


def _check_lock(path: Path) -> None:
    """Every requirement is exact and hashed, and the direct requirements are the historical ones. Other options are refused: a lock could
    otherwise turn source builds back on or include an unchecked file."""
    found: dict[str, set[str]] = {}
    for line in path.read_text(encoding="utf-8").replace("\\\n", " ").splitlines():
        line = re.sub(r"(^|\s)#.*", "", line).strip()
        if not line or _INDEX.fullmatch(line):
            continue
        m = _REQUIREMENT.fullmatch(line)
        if m is None:
            raise _refuse(f"{path.name}: {line[:80]!r} is not 'name==version' with sha256 hashes")
        found.setdefault(re.sub(r"[-_.]+", "-", m[1]).lower(), set()).add(m[2].split("+")[0])
    for name, want in LOCK_PINS[path.name].items():
        have = found.get(name)
        if have is None and name not in OPTIONAL_PACKAGES:
            raise _refuse(f"{path.name} does not lock {name}")
        if have and want and have != {want}:
            raise _refuse(f"{path.name} locks {name} {sorted(have)}, the historical stack used {want}")


def check_gpu_inputs(root: Optional[Path], revision: Optional[str]) -> dict[str, str]:
    """Check the whole directory and return its pins. Raises TrainerError. ``revision`` is the base checkpoint the rental will hold (None
    when the caller names none: then any weights manifest counts)."""
    if root is None:
        raise _refuse("no directory of verified GPU inputs was given (set LAB_GPU_INPUTS)")
    root = Path(root)
    try:
        files = dict(remote._walk_tree(root))
        if MANIFEST not in files:
            raise _refuse(f"{root / MANIFEST} is missing")
        pins = _read_pins(files[MANIFEST])
        wrong = sorted(set(pins) ^ (set(files) - {MANIFEST}))
        if wrong:
            raise _refuse(f"{MANIFEST} and the directory list different files: {wrong[:5]}")
        for rel, want in pins.items():
            if remote.sha256_of_regular(files[rel]) != want:
                raise _refuse(f"{rel} does not match its sha256 in {MANIFEST}")
        for name in LOCK_PINS:
            if name not in pins:
                raise _refuse(f"{name} is missing")
            _check_lock(files[name])
        weights = [n for n in pins if re.fullmatch(rf"weights-{re.escape(revision) if revision else '.+'}\.sha256", n)]
        if not weights:
            raise _refuse(f"weights-{revision or '<revision>'}.sha256 is missing")
        for name in weights:
            pinned = _read_pins(files[name])
            if "config.json" not in pinned or not any(p.endswith(".safetensors") for p in pinned):
                raise _refuse(f"{name} does not pin config.json and the safetensors files")
        for res in NLTK_RESOURCES:
            want_dir = PurePosixPath("nltk_data", res)
            if not any(want_dir in PurePosixPath(p).parents or p == f"{want_dir}.zip" for p in pins):
                raise _refuse(f"{want_dir} is missing")
    except (OSError, UnicodeDecodeError, GpuError) as exc:
        raise _refuse(str(exc)) from None
    return pins


def stage_gpu_inputs(root: Optional[Path], revision: Optional[str], bundle: Path) -> list[str]:
    """Check ``root``, copy it to ``bundle/inputs`` and return the lines for the bundle's ``pins.sha256``. ``acquire_lease`` checks the copy."""
    pins = check_gpu_inputs(root, revision)
    assert root is not None  # check_gpu_inputs refused None
    lines = []
    for rel in (*pins, MANIFEST):
        dest = bundle / "inputs" / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(Path(root) / rel, dest)
        lines.append(f"{remote.sha256_of_regular(dest)}  inputs/{rel}")
    return lines
