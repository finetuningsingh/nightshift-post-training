"""Check package metadata, the local test runner and bundled task discovery offline."""

from __future__ import annotations

import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
RUNNER = REPO / "scripts" / "check_inside.sh"
HINT = "bundled tasks not found next to the nightshift package"


class LocalRunnerTests(unittest.TestCase):
    def test_local_checks_cover_integration_browser_and_offline_tasks(self):
        entrypoint = (REPO / "scripts" / "check.sh").read_text(encoding="utf-8")
        self.assertIn("NIGHTSHIFT_INTEGRATION=1 bash scripts/check.sh 3.12 with-numpy", entrypoint)
        self.assertIn("bash scripts/check.sh browser", entrypoint)
        runner = RUNNER.read_text(encoding="utf-8")
        self.assertIn("NIGHTSHIFT_ISOLATION=none python -m nightshift demo --no-serve", runner)
        self.assertIn("python -m nightshift tasks", runner)
        self.assertIn("python -m unittest discover", runner)
        self.assertIn("python3 scripts/replay_results.py", runner)

    def test_the_compileall_step_leaves_no_bytecode_in_a_task_template(self):
        """A compiled task fixture is rejected by the runner, even when the source is valid."""
        text = RUNNER.read_text(encoding="utf-8")
        match = re.search(r"^(python -m compileall .*)", text, re.M)
        self.assertIsNotNone(match)
        argv = shlex.split(match.group(1))
        argv[0] = sys.executable
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for rel in (
                "nightshift/__init__.py",
                "tests/__init__.py",
                "scripts/tool.py",
                "tests/fixtures/mini_task/template/model.py",
                "tests/fixtures/mini_task/trusted/grade.py",
            ):
                (root / rel).parent.mkdir(parents=True, exist_ok=True)
                (root / rel).write_text("X = 1\n", encoding="utf-8")
            proc = subprocess.run(
                argv,
                cwd=root,
                capture_output=True,
                text=True,
                check=False,
                env={**os.environ, "PYTHONDONTWRITEBYTECODE": ""},
            )
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertTrue((root / "nightshift" / "__pycache__").is_dir())  # it does compile the package ...
            self.assertTrue((root / "scripts" / "__pycache__").is_dir())
            self.assertEqual(
                list((root / "tests" / "fixtures").rglob("__pycache__")), []
            )  # ... but not the task fixture

    def test_a_skipped_task_fails_the_local_check_with_numpy(self):
        """The CLI allows skips, but with NumPy installed every bundled task should run."""
        step = RUNNER.read_text(encoding="utf-8")
        self.assertIn("set -euo pipefail", step)
        self.assertIn("python -m nightshift tasks | tee", step)
        self.assertIn("""[[ "$NUMPY" == with-numpy ]] && grep -q '^SKIP'""", step)
        self.assertIn("exit 1", step)


class PyprojectTests(unittest.TestCase):
    def setUp(self) -> None:
        raw = (REPO / "pyproject.toml").read_bytes()
        self.text = raw.decode("utf-8")
        self.data = tomllib.loads(self.text)
        self.project = self.data["project"]

    def test_the_metadata_is_complete(self):
        p = self.project
        self.assertEqual(p["readme"], "README.md")
        self.assertEqual(p["requires-python"], ">=3.11")
        self.assertEqual(p["dependencies"], [])
        self.assertEqual(p["scripts"], {"nightshift": "nightshift.cli:main"})
        for key in ("name", "version", "description", "license", "keywords", "classifiers"):
            self.assertTrue(p.get(key), key)
        self.assertTrue(any(c.startswith("Programming Language :: Python :: 3.13") for c in p["classifiers"]))

    def test_urls_are_real_not_placeholders(self):
        for label, url in self.project.get("urls", {}).items():
            self.assertRegex(url, r"^https://(github\.com|gitlab\.com)/[\w.-]+/[\w.-]+$", label)
            self.assertNotRegex(url, r"(?i)example|your|todo|placeholder|<|>|xxx", label)
        self.assertNotRegex(self.text, r"(?i)\bTODO\b|example\.com|your-name")

    def test_the_tasks_are_left_out_of_the_wheel_on_purpose_and_the_file_says_why(self):
        self.assertEqual(self.data["tool"]["setuptools"]["packages"]["find"]["include"], ["nightshift*"])
        self.assertNotIn("tasks", str(self.data["tool"]["setuptools"].get("package-data", {})))
        comment = self.text[: self.text.index("[tool.setuptools.packages.find]")]
        self.assertIn("NOT part of the wheel, on purpose", comment)
        self.assertIn("template_has_bytecode", comment)
        self.assertIn("NIGHTSHIFT_TASKS_DIR", comment)


class TaskDiscoveryProcessTests(unittest.TestCase):
    """The real CLI in a child process."""

    @classmethod
    def setUpClass(cls) -> None:
        cls._tmp = tempfile.TemporaryDirectory()
        cls.tmp = Path(cls._tmp.name)
        # what `pip install .` leaves behind: the package, no tasks/, no pyproject.toml, nothing above it
        cls.site = cls.tmp / "site-packages"
        shutil.copytree(REPO / "nightshift", cls.site / "nightshift", ignore=shutil.ignore_patterns("__pycache__"))
        cls.elsewhere = cls.tmp / "elsewhere"
        cls.elsewhere.mkdir()
        cls.empty = cls.tmp / "empty-tasks"
        cls.empty.mkdir()

    @classmethod
    def tearDownClass(cls) -> None:
        cls._tmp.cleanup()

    @staticmethod
    def env(pythonpath: Path, **extra: str) -> dict[str, str]:
        env = {
            k: v
            for k, v in os.environ.items()
            if k not in ("NIGHTSHIFT_TASKS_DIR", "NIGHTSHIFT_ISOLATION", "MODEL_API_KEY", "META_API_KEY")
        }
        env["PYTHONPATH"] = str(pythonpath)
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        env.update(extra)
        return env

    def cli(self, argv: list[str], *, cwd: Path, pythonpath: Path, timeout: float = 180, **env: str):
        return subprocess.run(
            [sys.executable, "-m", "nightshift", *argv],
            cwd=cwd,
            env=self.env(pythonpath, **env),
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )

    def test_tasks_works_from_another_directory_inside_the_checkout(self):
        proc = self.cli(["tasks"], cwd=REPO / "docs", pythonpath=REPO)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("law-discovery", proc.stdout)
        self.assertNotIn(HINT, proc.stderr)

    def test_a_task_name_resolves_from_a_subdirectory_of_the_checkout(self):
        proc = self.cli(["demo", "--task", "no-such-task"], cwd=REPO / "tests", pythonpath=REPO, timeout=60)
        self.assertEqual(proc.returncode, 2, proc.stderr)
        self.assertIn(str(REPO / "tasks" / "no-such-task"), proc.stderr)  # it looked in the checkout's tasks/
        self.assertNotIn(HINT, proc.stderr)

    def test_an_empty_tasks_dir_gives_the_one_line_hint_and_a_usage_exit(self):
        for argv in (["tasks"], ["demo"], ["run", "--task", "law-discovery"]):
            with self.subTest(argv=argv):
                proc = self.cli(
                    argv, cwd=REPO / "docs", pythonpath=REPO, timeout=60, NIGHTSHIFT_TASKS_DIR=str(self.empty)
                )
                self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
                lines = proc.stderr.strip().splitlines()
                self.assertEqual(len(lines), 1, proc.stderr)
                for part in (HINT, "run from a clone of the repository", "pip install -e .", "--task /path/to/task"):
                    self.assertIn(part, lines[0])
                self.assertFalse((REPO / "docs" / "runs").exists())  # nothing was created for the failed command

    def test_a_non_editable_install_without_tasks_says_so_in_every_command_that_needs_them(self):
        for argv in (
            ["tasks"],
            ["demo", "--out", "rel-out"],
            ["run", "--task", "law-discovery", "--run-dir", "rel-run"],
        ):
            with self.subTest(argv=argv):
                proc = self.cli(argv, cwd=self.elsewhere, pythonpath=self.site, timeout=60)
                self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
                self.assertIn(HINT, proc.stderr)
        self.assertEqual(list(self.elsewhere.iterdir()), [])  # no run directory appeared in the caller's cwd

    def test_the_tasks_dir_variable_makes_a_non_editable_install_work(self):
        proc = self.cli(["tasks"], cwd=self.elsewhere, pythonpath=self.site, NIGHTSHIFT_TASKS_DIR=str(REPO / "tasks"))
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("law-discovery", proc.stdout)
        proc = self.cli(
            ["demo", "--task", "no-such-task"],
            cwd=self.elsewhere,
            pythonpath=self.site,
            timeout=60,
            NIGHTSHIFT_TASKS_DIR=str(REPO / "tasks"),
        )
        self.assertEqual(proc.returncode, 2)
        self.assertIn(str(REPO / "tasks" / "no-such-task"), proc.stderr)  # the variable's directory was searched
        self.assertNotIn(HINT, proc.stderr)

    def test_an_invalid_isolation_value_is_refused_before_a_run_directory_exists(self):
        for argv in (
            ["demo", "--out", "rel-out"],
            ["run", "--task", str(REPO / "tasks" / "law-discovery"), "--run-dir", "rel-run"],
        ):
            with self.subTest(argv=argv):
                proc = self.cli(argv, cwd=self.elsewhere, pythonpath=REPO, timeout=60, NIGHTSHIFT_ISOLATION="fortress")
                self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
                for word in ("NIGHTSHIFT_ISOLATION", "fortress", "userns", "unshare-net", "none", "auto"):
                    self.assertIn(word, proc.stderr)
                self.assertEqual(list(self.elsewhere.iterdir()), [])
        proc = self.cli(["doctor"], cwd=self.elsewhere, pythonpath=REPO, timeout=60, NIGHTSHIFT_ISOLATION="fortress")
        self.assertEqual(proc.returncode, 2)
        self.assertIn("fortress", proc.stdout)
        self.assertNotIn("probe failed", proc.stdout)


if __name__ == "__main__":
    unittest.main()
