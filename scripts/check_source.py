"""Run the checks with a read-only source snapshot and a disposable work area."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


def stage(root: Path, snapshot: Path) -> None:
    # Copy only files in the Git index. In particular, never mount .git,
    # developer credentials, local caches, run outputs or linked directories.
    files = subprocess.check_output(["git", "ls-files", "-z"], cwd=root)
    for item in files.split(b"\0"):
        if not item:
            continue
        rel = Path(os.fsdecode(item))
        src = root / rel
        if not src.is_file() or src.resolve() != src or not src.is_relative_to(root):
            raise SystemExit(f"Expected a regular repository file at {rel}")
        dst = snapshot / rel
        dst.parent.mkdir(exist_ok=True, parents=True)
        shutil.copyfile(src, dst)
        dst.chmod(0o755 if src.stat().st_mode & 0o111 else 0o644)
    for folder, _, _ in os.walk(snapshot):
        Path(folder).chmod(0o755)


def main(image: str, mode: str, module: str = "") -> None:
    root = Path(__file__).resolve().parents[1]
    if mode == "browser":
        # Run the JS checks directly. A missing browser (exit 77) must fail this job.
        command = [image, "node", "/src/tests/frontend/check.js"]
    else:
        integration = os.getenv("NIGHTSHIFT_INTEGRATION", "0")
        command = [
            "-e",
            f"NIGHTSHIFT_INTEGRATION={integration}",
            "-e",
            f"NUMPY={mode}",
            image,
            "bash",
            "/src/scripts/check_inside.sh",
            module,
        ]
    # An outer private directory keeps the staged files private on shared hosts.
    with tempfile.TemporaryDirectory(prefix="nightshift-") as tmp:
        snapshot = Path(tmp) / "src"
        snapshot.mkdir()
        stage(root, snapshot)
        subprocess.run(
            [
                "docker",
                "run",
                "--rm",
                "--init",
                "--network",
                "none",
                "--cap-drop",
                "ALL",
                "--security-opt",
                "no-new-privileges",
                "--user",
                "4242:4242",
                "--read-only",
                "--cpus",
                "2",
                "--memory",
                "3g",
                "--pids-limit",
                "512",
                # This path names an isolated tmpfs within a single-use container.
                "--tmpfs",
                "/tmp:exec,nosuid,nodev,size=1800m,mode=1777",  # noqa: S108
                "--mount",
                f"type=bind,source={snapshot},target=/src,readonly",
                *command,
            ],
            check=True,
        )


if __name__ == "__main__":
    main(*sys.argv[1:])
