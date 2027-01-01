"""Unit tests for offline arithmetic replay of historical Nightshift studies.

Test inputs are data and are passed directly to Python functions, never to a shell.
"""

from __future__ import annotations

from collections.abc import Callable
import contextlib
import copy
import importlib.util
import io
import json
from pathlib import Path
import sys
import tempfile
from typing import Any
import unittest

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT_PATH = REPO_ROOT / "scripts" / "replay_results.py"
DATA_PATH = REPO_ROOT / "results" / "historical_studies.json"


def _load_replay_module() -> Any:
    spec = importlib.util.spec_from_file_location("replay_results", SCRIPT_PATH)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"unable to load module spec from {SCRIPT_PATH}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


replay = _load_replay_module()


class HistoricalDatasetReplayTests(unittest.TestCase):
    def setUp(self) -> None:
        self.dataset = replay.load_dataset(DATA_PATH)
        self.summary = replay.recompute_all(self.dataset)
        self.by_date = {study["date"]: study for study in self.summary["studies"]}

    def test_both_date_labelled_studies_are_present(self) -> None:
        self.assertEqual(self.summary["schema_version"], 1)
        self.assertEqual(self.summary["study_count"], 2)
        self.assertEqual(sorted(self.by_date.keys()), ["2026-11-04", "2026-11-05"])

    def test_study_2026_11_04_scores_means_reliability_and_heldout(self) -> None:
        study = self.by_date["2026-11-04"]
        self.assertEqual(study["design"], "unpaired_trials")
        self.assertEqual(study["n_prompts"], 300)

        trials = {trial["trial_id"]: trial for trial in study["trials"]}
        self.assertAlmostEqual(trials["t-0006"]["pass_all"], 0.55, places=9)
        self.assertAlmostEqual(trials["t-0006"]["pass_all_pct"], 55.0, places=9)
        self.assertAlmostEqual(trials["t-0003"]["pass_all"], 0.52, places=9)
        self.assertAlmostEqual(trials["t-0003"]["pass_all_pct"], 52.0, places=9)
        self.assertAlmostEqual(trials["t-0004"]["pass_all"], 0.47, places=9)
        self.assertAlmostEqual(trials["t-0004"]["pass_all_pct"], 47.0, places=9)
        self.assertIsNone(trials["t-0001"]["pass_all"])
        self.assertIsNone(trials["t-0002"]["pass_all"])
        self.assertIsNone(trials["t-0005"]["pass_all"])
        self.assertIsNone(trials["t-0007"]["pass_all"])
        self.assertFalse(trials["t-0007"]["executed"])

        orig = study["arms"]["original"]
        self.assertEqual(orig["executed_count"], 4)
        self.assertEqual(orig["scored_count"], 1)
        self.assertEqual(orig["not_run_count"], 0)
        self.assertAlmostEqual(orig["completion_rate"], 0.25, places=9)
        self.assertAlmostEqual(orig["mean_pass_all"], 0.55, places=9)
        self.assertAlmostEqual(orig["fresh_mean_pass_all"], 0.55, places=9)
        self.assertAlmostEqual(orig["mean_constraint_fraction"], 0.7636111111111111, places=9)

        rev = study["arms"]["revised"]
        self.assertEqual(rev["executed_count"], 2)
        self.assertEqual(rev["scored_count"], 2)
        self.assertEqual(rev["not_run_count"], 1)
        self.assertAlmostEqual(rev["completion_rate"], 1.0, places=9)
        self.assertAlmostEqual(rev["mean_pass_all"], 0.495, places=9)
        self.assertAlmostEqual(rev["mean_pass_all_pct"], 49.5, places=9)
        self.assertAlmostEqual(rev["fresh_mean_pass_all"], 0.47, places=9)
        self.assertAlmostEqual(
            rev["mean_constraint_fraction"],
            (0.7538888888888888 + 0.7007777777777777) / 2.0,
            places=9,
        )

        contrasts = study["contrasts"]
        self.assertAlmostEqual(contrasts["all_scored_diff"], -0.055, places=9)
        self.assertAlmostEqual(contrasts["all_scored_diff_pp"], -5.5, places=9)
        self.assertAlmostEqual(contrasts["fresh_only_diff"], -0.08, places=9)
        self.assertAlmostEqual(contrasts["fresh_only_diff_pp"], -8.0, places=9)
        self.assertEqual(contrasts["matched_seed_pair_count"], 0)

        stock = study["stock_context"]
        self.assertIsNotNone(stock)
        self.assertAlmostEqual(stock["pass_all"], 0.63, places=9)
        self.assertEqual(stock["n_truncated"], 29)

        heldout = study["heldout"]
        self.assertEqual(heldout["planned_trials"], 4)
        self.assertEqual(heldout["executed_trials"], 3)
        self.assertEqual(heldout["valid_pairs"], 0)

    def test_study_2026_11_05_scores_paired_differences_and_means(self) -> None:
        study = self.by_date["2026-11-05"]
        self.assertEqual(study["design"], "paired_seeds")
        self.assertEqual(study["n_prompts"], 50)

        pairs = {pair["seed"]: pair for pair in study["pairs"]}
        p4000 = pairs[4000]
        self.assertAlmostEqual(p4000["original"]["pass_all"], 0.66, places=9)
        self.assertAlmostEqual(p4000["revised"]["pass_all"], 0.62, places=9)
        self.assertAlmostEqual(p4000["paired_diff"], -0.04, places=9)
        self.assertAlmostEqual(p4000["paired_diff_pp"], -4.0, places=9)
        self.assertEqual(p4000["paired_diff_prompts"], -2)
        self.assertEqual(p4000["original"]["native_status"], "no_submission")
        self.assertEqual(p4000["revised"]["native_status"], "failed")
        self.assertEqual(p4000["discordant_counts"]["original_only"], 4)
        self.assertEqual(p4000["discordant_counts"]["revised_only"], 2)

        p4001 = pairs[4001]
        self.assertAlmostEqual(p4001["original"]["pass_all"], 0.60, places=9)
        self.assertAlmostEqual(p4001["revised"]["pass_all"], 0.64, places=9)
        self.assertAlmostEqual(p4001["paired_diff"], 0.04, places=9)
        self.assertAlmostEqual(p4001["paired_diff_pp"], 4.0, places=9)
        self.assertEqual(p4001["paired_diff_prompts"], 2)
        self.assertEqual(p4001["original"]["native_status"], "completed")
        self.assertEqual(p4001["revised"]["native_status"], "completed")
        self.assertEqual(p4001["discordant_counts"]["original_only"], 1)
        self.assertEqual(p4001["discordant_counts"]["revised_only"], 3)

        summary = study["summary"]
        self.assertEqual(summary["pair_count"], 2)
        self.assertAlmostEqual(summary["original_mean_pass_all"], 0.63, places=9)
        self.assertAlmostEqual(summary["revised_mean_pass_all"], 0.63, places=9)
        self.assertAlmostEqual(summary["mean_paired_diff"], 0.0, places=9)
        self.assertAlmostEqual(summary["mean_paired_diff_pp"], 0.0, places=9)
        self.assertEqual(summary["total_models"], 4)
        self.assertEqual(summary["native_completed_models"], 2)
        self.assertEqual(summary["operator_recovered_models"], 2)
        self.assertTrue(summary["all_models_scored"])
        self.assertFalse(summary["all_native_trials_scored"])
        self.assertEqual(summary["heldout_valid_pairs"], 0)

    def test_recalculation_updates_dynamically_when_counts_change(self) -> None:
        modified = copy.deepcopy(self.dataset)
        study_05 = modified["studies"][1]
        study_05["pairs"][0]["revised"]["passed"] = 35
        study_05["pairs"][0]["discordant_counts"] = {
            "both_passed": 30,
            "original_only": 3,
            "revised_only": 5,
            "both_failed": 12,
        }
        recomputed = replay.recompute_all(modified)
        s05 = recomputed["studies"][1]
        self.assertAlmostEqual(s05["pairs"][0]["revised"]["pass_all"], 0.70, places=9)
        self.assertAlmostEqual(s05["pairs"][0]["paired_diff_pp"], 4.0, places=9)
        self.assertAlmostEqual(s05["summary"]["revised_mean_pass_all"], 0.67, places=9)
        self.assertAlmostEqual(s05["summary"]["mean_paired_diff_pp"], 4.0, places=9)

    def test_cli_text_and_json_modes(self) -> None:
        out_text = io.StringIO()
        err_text = io.StringIO()
        with contextlib.redirect_stdout(out_text), contextlib.redirect_stderr(err_text):
            rc = replay.main([])
        self.assertEqual(rc, 0)
        self.assertEqual(err_text.getvalue(), "")
        rendered = out_text.getvalue()
        for token in (
            "2026-11-04",
            "2026-11-05",
            "165/300 (55.0%)",
            "156/300 (52.0%)",
            "141/300 (47.0%)",
            "49.5%",
            "-5.5 pp",
            "-8.0 pp",
            "33/50 (66.0%)",
            "31/50 (62.0%)",
            "30/50 (60.0%)",
            "32/50 (64.0%)",
            "63.0%",
            "-4.0 pp",
            "+4.0 pp",
            "0.0 pp",
        ):
            self.assertIn(token, rendered)

        out_json = io.StringIO()
        err_json = io.StringIO()
        with contextlib.redirect_stdout(out_json), contextlib.redirect_stderr(err_json):
            rc_json = replay.main(["--json"])
        self.assertEqual(rc_json, 0)
        self.assertEqual(err_json.getvalue(), "")
        parsed = json.loads(out_json.getvalue())
        self.assertEqual(parsed, self.summary)

    def test_dataset_is_aggregate_only_without_prompt_fields(self) -> None:
        stack: list[Any] = [self.dataset]
        while stack:
            item = stack.pop()
            if isinstance(item, dict):
                self.assertNotIn("prompt", item)
                self.assertNotIn("prompts", item)
                stack.extend(item.values())
            elif isinstance(item, list):
                stack.extend(item)
        raw_text = DATA_PATH.read_text(encoding="utf-8")
        self.assertNotRegex(raw_text, r"/(?:home|Users)/")
        self.assertNotRegex(raw_text, r"\b[\w.+-]+\x40[\w-]+\.[\w.-]+\b")


class BadInputValidationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.base = replay.load_dataset(DATA_PATH)

    def test_load_dataset_rejects_bad_paths_and_malformed_json(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            missing = tmp_dir / "missing.json"
            with self.assertRaises(replay.ReplayDataError):
                replay.load_dataset(missing)

            with self.assertRaises(replay.ReplayDataError):
                replay.load_dataset(tmp_dir)

            with self.assertRaises(replay.ReplayDataError):
                replay.load_dataset(f"{tmp}/bad\x00name.json")

            bad_utf8 = tmp_dir / "bad_utf8.json"
            bad_utf8.write_bytes(b"\xff\xfe\xfd")
            with self.assertRaises(replay.ReplayDataError):
                replay.load_dataset(bad_utf8)

            bad_json = tmp_dir / "broken.json"
            bad_json.write_text("{not valid json", encoding="utf-8")
            with self.assertRaises(replay.ReplayDataError):
                replay.load_dataset(bad_json)

            array_root = tmp_dir / "array.json"
            array_root.write_text("[1, 2, 3]", encoding="utf-8")
            with self.assertRaises(replay.ReplayDataError):
                replay.load_dataset(array_root)

            nan_json = tmp_dir / "nan.json"
            nan_json.write_text('{"schema_version": 1, "studies": [NaN]}', encoding="utf-8")
            with self.assertRaises(replay.ReplayDataError):
                replay.load_dataset(nan_json)

            inf_json = tmp_dir / "inf.json"
            inf_json.write_text('{"schema_version": 1, "studies": [Infinity]}', encoding="utf-8")
            with self.assertRaises(replay.ReplayDataError):
                replay.load_dataset(inf_json)

    def test_rejects_bad_top_level_metadata(self) -> None:
        cases = [
            "not a dict",
            {"schema_version": 2, "studies": self.base["studies"]},
            {"schema_version": True, "studies": self.base["studies"]},
            {"schema_version": 1, "studies": []},
        ]
        for payload in cases:
            with self.subTest(payload=type(payload).__name__):
                with self.assertRaises(replay.ReplayDataError):
                    replay.recompute_all(payload)

        dup_date = copy.deepcopy(self.base)
        dup_date["studies"][1]["date"] = dup_date["studies"][0]["date"]
        with self.assertRaises(replay.ReplayDataError):
            replay.recompute_all(dup_date)

        dup_id = copy.deepcopy(self.base)
        dup_id["studies"][1]["study_id"] = dup_id["studies"][0]["study_id"]
        with self.assertRaises(replay.ReplayDataError):
            replay.recompute_all(dup_id)

        bad_date = copy.deepcopy(self.base)
        bad_date["studies"][0]["date"] = "2026-02-30"
        with self.assertRaises(replay.ReplayDataError):
            replay.recompute_all(bad_date)

        bad_design = copy.deepcopy(self.base)
        bad_design["studies"][0]["design"] = "unknown_design"
        with self.assertRaises(replay.ReplayDataError):
            replay.recompute_all(bad_design)

    def test_rejects_bad_unpaired_study_inputs(self) -> None:
        def mutated(fn: Callable[[dict[str, Any]], Any]) -> dict[str, Any]:
            doc = copy.deepcopy(self.base)
            fn(doc["studies"][0])
            return doc

        mutations: list[tuple[str, Callable[[dict[str, Any]], Any]]] = [
            ("passed_exceeds_n", lambda s: s["trials"][2].__setitem__("passed", 301)),
            ("negative_passed", lambda s: s["trials"][2].__setitem__("passed", -1)),
            ("bool_passed", lambda s: s["trials"][2].__setitem__("passed", True)),
            ("float_passed", lambda s: s["trials"][2].__setitem__("passed", 156.0)),
            ("mismatched_trial_n", lambda s: s["trials"][2].__setitem__("n_prompts", 50)),
            ("zero_study_n", lambda s: s.__setitem__("n_prompts", 0)),
            ("scored_when_not_executed", lambda s: s["trials"][6].__setitem__("scored", True)),
            ("unscored_with_zero_passed", lambda s: s["trials"][0].__setitem__("passed", 0)),
            ("duplicate_trial_id", lambda s: s["trials"][1].__setitem__("trial_id", "t-0001")),
            ("invalid_arm", lambda s: s["trials"][0].__setitem__("arm", "stock")),
            ("invalid_role", lambda s: s["trials"][0].__setitem__("role", "heldout")),
            ("cf_over_one", lambda s: s["trials"][2].__setitem__("mean_constraint_fraction", 1.1)),
            ("cf_nan", lambda s: s["trials"][2].__setitem__("mean_constraint_fraction", float("nan"))),
            ("truncated_over_n", lambda s: s["trials"][2].__setitem__("n_truncated", 301)),
            ("negative_errors", lambda s: s["trials"][2].__setitem__("n_errors", -1)),
            ("heldout_scored_not_exec", lambda s: s["heldout_trials"][3].__setitem__("scored", True)),
            ("bad_stock_n", lambda s: s["stock_context"].__setitem__("n_prompts", 50)),
        ]
        for name, fn in mutations:
            with self.subTest(case=name):
                with self.assertRaises(replay.ReplayDataError):
                    replay.recompute_all(mutated(fn))

    def test_rejects_bad_paired_study_inputs(self) -> None:
        def mutated(fn: Callable[[dict[str, Any]], Any]) -> dict[str, Any]:
            doc = copy.deepcopy(self.base)
            fn(doc["studies"][1])
            return doc

        mutations: list[tuple[str, Callable[[dict[str, Any]], Any]]] = [
            ("empty_pairs", lambda s: s.__setitem__("pairs", [])),
            ("duplicate_seed", lambda s: s["pairs"][1].__setitem__("seed", 4000)),
            ("bool_seed", lambda s: s["pairs"][0].__setitem__("seed", False)),
            ("missing_revised", lambda s: s["pairs"][0].pop("revised")),
            ("passed_over_n", lambda s: s["pairs"][0]["original"].__setitem__("passed", 51)),
            ("mismatched_n", lambda s: s["pairs"][0]["revised"].__setitem__("n_prompts", 300)),
            ("native_with_failed_status", lambda s: s["pairs"][0]["revised"].__setitem__("score_source", "native")),
            (
                "diag_with_completed_status",
                lambda s: s["pairs"][1]["original"].__setitem__("score_source", "operator_diagnostic"),
            ),
            (
                "discordant_wrong_orig_margin",
                lambda s: s["pairs"][0]["discordant_counts"].__setitem__("original_only", 5),
            ),
            (
                "discordant_wrong_rev_margin",
                lambda s: s["pairs"][0]["discordant_counts"].__setitem__("revised_only", 1),
            ),
            ("discordant_wrong_total", lambda s: s["pairs"][0]["discordant_counts"].__setitem__("both_failed", 16)),
            ("discordant_negative", lambda s: s["pairs"][0]["discordant_counts"].__setitem__("both_failed", -1)),
            ("negative_heldout_pairs", lambda s: s.__setitem__("heldout_valid_pairs", -1)),
        ]
        for name, fn in mutations:
            with self.subTest(case=name):
                with self.assertRaises(replay.ReplayDataError):
                    replay.recompute_all(mutated(fn))

    def test_adversarial_strings_are_treated_as_data_never_executed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            canary = Path(tmp) / "should_not_exist"
            payload_str = f"$(touch {canary}); rm -rf /; `id`"

            # Safe text fields keep adversarial strings as inert data.
            benign_field = copy.deepcopy(self.base)
            benign_field["studies"][0]["title"] = payload_str
            result = replay.recompute_all(benign_field)
            self.assertEqual(result["studies"][0]["title"], payload_str)
            self.assertFalse(canary.exists())

            # Constrained fields reject adversarial strings cleanly.
            for field in ("date", "design"):
                with self.subTest(field=field):
                    bad = copy.deepcopy(self.base)
                    bad["studies"][0][field] = payload_str
                    with self.assertRaises(replay.ReplayDataError):
                        replay.recompute_all(bad)
                    self.assertFalse(canary.exists())

            # Control characters in string fields are rejected.
            for bad_str in ("t-0001\x00", "line1\nline2", "   "):
                with self.subTest(bad_str=repr(bad_str)):
                    bad = copy.deepcopy(self.base)
                    bad["studies"][0]["title"] = bad_str
                    with self.assertRaises(replay.ReplayDataError):
                        replay.recompute_all(bad)

    def test_cli_returns_nonzero_on_invalid_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bad_file = Path(tmp) / "bad.json"
            bad_file.write_text('{"schema_version": 99, "studies": []}', encoding="utf-8")
            out_buf = io.StringIO()
            err_buf = io.StringIO()
            with contextlib.redirect_stdout(out_buf), contextlib.redirect_stderr(err_buf):
                rc = replay.main([str(bad_file)])
            self.assertEqual(rc, 1)
            self.assertEqual(out_buf.getvalue(), "")
            self.assertIn("error:", err_buf.getvalue())


if __name__ == "__main__":
    unittest.main()
