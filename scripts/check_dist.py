"""Check the built archives and run the installed CLI outside the checkout."""

from __future__ import annotations

import os
from pathlib import Path, PurePosixPath
import stat
import subprocess
import sys
import tarfile
import tempfile
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]
NOTICES = ("LICENSE", "NOTICE", "LICENSES/Apache-2.0.txt", "LICENSES/open-instruct.txt")


def safe_parts(name: str) -> tuple[str, ...]:
    path = PurePosixPath(name)
    if not path.parts or path.is_absolute() or ".." in path.parts or "\\" in name:
        raise ValueError(f"Invalid package member: {name}")
    return path.parts


def check_wheel(wheel: Path) -> None:
    with ZipFile(wheel) as z:
        members = set()
        for info in z.infolist():
            parts = safe_parts(info.filename)
            if stat.S_ISLNK(info.external_attr >> 16) or parts[0] in {"tests", "tasks", "runs"}:
                raise ValueError(f"Unexpected wheel member: {info.filename}")
            if not info.is_dir():
                members.add(info.filename)
        (metadata,) = (s for s in members if s.endswith(".dist-info/METADATA"))
        if b"License-Expression: MIT AND Apache-2.0\n" not in z.read(metadata):
            raise ValueError("The wheel must declare MIT and the Apache-2.0 adaptations")
        for notice in NOTICES:
            name = f"{metadata.rsplit('/', 1)[0]}/licenses/{notice}"
            if z.read(name) != (ROOT / notice).read_bytes():
                raise ValueError(f"Missing or altered wheel notice: {notice}")
        for file in (ROOT / "nightshift").rglob("*"):
            if not file.is_file() or "__pycache__" in file.parts:
                continue
            rel = file.relative_to(ROOT).as_posix()
            if rel not in members or z.read(rel) != file.read_bytes():
                raise ValueError(f"Missing or modified package file: {rel}")


def check_sdist(archive: Path) -> None:
    # Inspect members in place. The test never unpacks a tarball.
    required = set(NOTICES) | {
        "README.md",
        ".env.example",
        "docker/browser/package-lock.json",
        "docker/browser/Dockerfile",
        "docker/browser/package.json",
        "tests/frontend/check.js",
        "docs/experiment.md",
        "scripts/replay_results.py",
        "results/historical_studies.json",
        "examples/two_loops.py",
        "tests/support/lab_world.py",
    }
    for task in ("law-discovery", "spiral-classifier"):
        required.update(
            {
                f"tasks/{task}/task.toml",
                f"tasks/{task}/scripted/manifest.json",
                f"tasks/{task}/scripted/manifest.control.json",
            }
        )
    # The manifests refer to patch files, task data and templates. Compare the
    # entire bundled task trees so future additions cannot disappear silently.
    required.update(
        p.relative_to(ROOT).as_posix()
        for p in (ROOT / "tasks").rglob("*")
        if p.is_file() and "__pycache__" not in p.parts and p.suffix not in {".pyc", ".pyo"}
    )
    with tarfile.open(archive) as tar:
        for member in tar:
            root, *parts = safe_parts(member.name)
            if root != archive.name.removesuffix(".tar.gz") or not (member.isfile() or member.isdir()):
                raise ValueError(f"Invalid archive entry: {member.name}")
            if member.isdir():
                continue
            rel = "/".join(parts)
            if rel in required:
                content = tar.extractfile(member)
                if content is None or content.read() != (ROOT / rel).read_bytes():
                    raise ValueError(f"Changed or missing file: {rel}")
                required.remove(rel)
            if not parts or parts[0] in {"runs", ".env", ".git"} or "__pycache__" in parts:
                raise ValueError(f"Unexpected source file: {member.name}")
    if required:
        raise ValueError(f"Source archive lacks {sorted(required)}")


def main() -> None:
    (wheel,) = (ROOT / "dist").glob("*.whl")
    (archive,) = (ROOT / "dist").glob("*.tar.gz")
    check_wheel(wheel)
    check_sdist(archive)
    with tempfile.TemporaryDirectory() as scratch:
        dest = Path(scratch) / "installed"
        subprocess.run(
            [sys.executable, "-m", "pip", "install", "--no-index", "--no-deps", "--target", str(dest), str(wheel)],
            cwd=scratch,
            check=True,
        )
        env = dict(os.environ, PYTHONPATH=str(dest))
        subprocess.run([str(dest / "bin" / "nightshift"), "--help"], cwd=scratch, env=env, check=True)
    print(f"Verified {wheel.name} and {archive.name}")


if __name__ == "__main__":
    main()
