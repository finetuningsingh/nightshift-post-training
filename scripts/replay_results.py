#!/usr/bin/env python3
"""Recalculate aggregate metrics for the historical Nightshift studies offline.

Run from the repository root with Python 3.12 standard library only:

    python3 scripts/replay_results.py
    python3 scripts/replay_results.py --json
"""

from __future__ import annotations

import argparse
import datetime
from fractions import Fraction
import json
import math
from pathlib import Path
import re
import sys
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DATA_PATH = REPO_ROOT / "results" / "historical_studies.json"
SCHEMA_VERSION = 1

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
VALID_ARMS = frozenset({"original", "revised"})
VALID_ROLES = frozenset({"spread", "screening", "fresh"})
VALID_NATIVE_STATUSES = frozenset({"completed", "no_submission", "failed", "aborted"})
VALID_SCORE_SOURCES = frozenset({"native", "operator_diagnostic"})


class ReplayDataError(ValueError):
    """Raised when an aggregate results file fails structural or numeric validation."""


def _reject_json_constant(token: str) -> Any:
    raise ReplayDataError(f"non-finite JSON constant is not allowed ({token})")


def _require_dict(value: Any, ctx: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ReplayDataError(f"{ctx} must be a JSON object")
    return value


def _require_list(value: Any, ctx: str, *, allow_empty: bool = False) -> list[Any]:
    if not isinstance(value, list):
        raise ReplayDataError(f"{ctx} must be a JSON array")
    if not allow_empty and not value:
        raise ReplayDataError(f"{ctx} must not be empty")
    return value


def _require_str(value: Any, ctx: str) -> str:
    if not isinstance(value, str):
        raise ReplayDataError(f"{ctx} must be a string")
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in value):
        raise ReplayDataError(f"{ctx} must not contain control characters")
    if not value.strip():
        raise ReplayDataError(f"{ctx} must not be empty")
    return value


def _require_bool(value: Any, ctx: str) -> bool:
    if not isinstance(value, bool):
        raise ReplayDataError(f"{ctx} must be a boolean")
    return value


def _require_int(
    value: Any,
    ctx: str,
    *,
    minimum: int | None = None,
    maximum: int | None = None,
) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ReplayDataError(f"{ctx} must be an integer")
    if minimum is not None and value < minimum:
        raise ReplayDataError(f"{ctx} must be at least {minimum}")
    if maximum is not None and value > maximum:
        raise ReplayDataError(f"{ctx} must be at most {maximum}")
    return value


def _require_float(
    value: Any,
    ctx: str,
    *,
    minimum: float | None = None,
    maximum: float | None = None,
) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ReplayDataError(f"{ctx} must be a finite number")
    num = float(value)
    if not math.isfinite(num):
        raise ReplayDataError(f"{ctx} must be finite")
    if minimum is not None and num < minimum:
        raise ReplayDataError(f"{ctx} must be at least {minimum}")
    if maximum is not None and num > maximum:
        raise ReplayDataError(f"{ctx} must be at most {maximum}")
    return num


def _require_date(value: Any, ctx: str) -> str:
    text = _require_str(value, ctx)
    if not DATE_RE.match(text):
        raise ReplayDataError(f"{ctx} must use YYYY-MM-DD format")
    try:
        datetime.date.fromisoformat(text)
    except ValueError as exc:
        raise ReplayDataError(f"{ctx} is not a valid calendar date") from exc
    return text


def _fraction_to_float(value: Fraction) -> float:
    num = float(value)
    return 0.0 if num == 0.0 else num


def _fraction_to_pct(value: Fraction) -> float:
    pct = float(value * 100)
    return 0.0 if pct == 0.0 else pct


def _format_pct(value: float) -> str:
    clean = 0.0 if abs(value) < 1e-12 else value
    return f"{clean:.1f}%"


def _format_diff_pp(value: float) -> str:
    clean = 0.0 if abs(value) < 1e-12 else value
    if clean > 0.0:
        return f"+{clean:.1f} pp"
    if clean < 0.0:
        return f"{clean:.1f} pp"
    return "0.0 pp"


def load_dataset(path: Path | str) -> dict[str, Any]:
    """Load and parse an aggregate results JSON file."""
    if not isinstance(path, (str, Path)):
        raise ReplayDataError("input path must be a string or Path")
    path_str = str(path)
    if "\x00" in path_str:
        raise ReplayDataError("input path must not contain NUL bytes")
    file_path = Path(path_str)
    try:
        if not file_path.exists():
            raise ReplayDataError(f"results file not found ({file_path})")
        if not file_path.is_file():
            raise ReplayDataError(f"results path is not a regular file ({file_path})")
        raw_text = file_path.read_text(encoding="utf-8")
    except ReplayDataError:
        raise
    except (OSError, UnicodeDecodeError, ValueError) as exc:
        raise ReplayDataError(f"unable to read results file ({exc})") from exc

    try:
        parsed = json.loads(raw_text, parse_constant=_reject_json_constant)
    except json.JSONDecodeError as exc:
        raise ReplayDataError(f"invalid JSON ({exc.msg})") from exc

    return _require_dict(parsed, "root")


def _recompute_unpaired_study(study: dict[str, Any], ctx: str) -> dict[str, Any]:
    study_id = _require_str(study.get("study_id"), f"{ctx}.study_id")
    date = _require_date(study.get("date"), f"{ctx}.date")
    title = _require_str(study.get("title"), f"{ctx}.title")
    study_n = _require_int(study.get("n_prompts"), f"{ctx}.n_prompts", minimum=1)
    trials_raw = _require_list(study.get("trials"), f"{ctx}.trials", allow_empty=False)

    seen_trial_ids: set[str] = set()
    trial_records: list[dict[str, Any]] = []
    arm_trials: dict[str, list[dict[str, Any]]] = {"original": [], "revised": []}
    scored_seeds_by_arm: dict[str, set[int]] = {"original": set(), "revised": set()}

    for idx, raw_trial in enumerate(trials_raw):
        tctx = f"{ctx}.trials[{idx}]"
        trial = _require_dict(raw_trial, tctx)
        trial_id = _require_str(trial.get("trial_id"), f"{tctx}.trial_id")
        if trial_id in seen_trial_ids:
            raise ReplayDataError(f"duplicate trial_id '{trial_id}' in {ctx}")
        seen_trial_ids.add(trial_id)

        arm = _require_str(trial.get("arm"), f"{tctx}.arm")
        if arm not in VALID_ARMS:
            raise ReplayDataError(f"{tctx}.arm must be 'original' or 'revised'")
        pack = _require_str(trial.get("pack"), f"{tctx}.pack")
        seed = _require_int(trial.get("seed"), f"{tctx}.seed")
        role = _require_str(trial.get("role"), f"{tctx}.role")
        if role not in VALID_ROLES:
            raise ReplayDataError(f"{tctx}.role must be 'spread', 'screening' or 'fresh'")
        executed = _require_bool(trial.get("executed"), f"{tctx}.executed")
        scored = _require_bool(trial.get("scored"), f"{tctx}.scored")
        status = _require_str(trial.get("status"), f"{tctx}.status")

        if scored and not executed:
            raise ReplayDataError(f"{tctx} cannot be scored when executed is false")

        if scored:
            trial_n = _require_int(trial.get("n_prompts"), f"{tctx}.n_prompts", minimum=1)
            if trial_n != study_n:
                raise ReplayDataError(f"{tctx}.n_prompts ({trial_n}) must match study n_prompts ({study_n})")
            passed = _require_int(trial.get("passed"), f"{tctx}.passed", minimum=0, maximum=trial_n)
            n_errors = _require_int(trial.get("n_errors"), f"{tctx}.n_errors", minimum=0)
            n_truncated = _require_int(trial.get("n_truncated"), f"{tctx}.n_truncated", minimum=0, maximum=trial_n)
            pass_frac = Fraction(passed, trial_n)
            mean_cf: float | None = None
            if trial.get("mean_constraint_fraction") is not None:
                mean_cf = _require_float(
                    trial.get("mean_constraint_fraction"),
                    f"{tctx}.mean_constraint_fraction",
                    minimum=0.0,
                    maximum=1.0,
                )
            scored_seeds_by_arm[arm].add(seed)
            rec: dict[str, Any] = {
                "trial_id": trial_id,
                "arm": arm,
                "pack": pack,
                "seed": seed,
                "role": role,
                "executed": executed,
                "scored": True,
                "status": status,
                "passed": passed,
                "n_prompts": trial_n,
                "n_errors": n_errors,
                "n_truncated": n_truncated,
                "pass_all": _fraction_to_float(pass_frac),
                "pass_all_pct": _fraction_to_pct(pass_frac),
                "mean_constraint_fraction": mean_cf,
                "_pass_frac": pass_frac,
            }
        else:
            if trial.get("passed") is not None:
                raise ReplayDataError(f"{tctx} is unscored and must not carry a passed count")
            if trial.get("mean_constraint_fraction") is not None:
                raise ReplayDataError(f"{tctx} is unscored and must not carry a mean_constraint_fraction")
            rec = {
                "trial_id": trial_id,
                "arm": arm,
                "pack": pack,
                "seed": seed,
                "role": role,
                "executed": executed,
                "scored": False,
                "status": status,
                "passed": None,
                "n_prompts": None,
                "n_errors": None,
                "n_truncated": None,
                "pass_all": None,
                "pass_all_pct": None,
                "mean_constraint_fraction": None,
                "_pass_frac": None,
            }

        trial_records.append(rec)
        arm_trials[arm].append(rec)

    arm_summaries: dict[str, dict[str, Any]] = {}
    arm_mean_fracs: dict[str, Fraction | None] = {}
    arm_fresh_mean_fracs: dict[str, Fraction | None] = {}

    for arm in ("original", "revised"):
        items = arm_trials[arm]
        executed_items = [item for item in items if item["executed"]]
        scored_items = [item for item in items if item["scored"]]
        not_run_items = [item for item in items if not item["executed"]]
        fresh_scored = [item for item in scored_items if item["role"] == "fresh"]

        comp_rate: float | None = None
        comp_rate_pct: float | None = None
        if executed_items:
            comp_frac = Fraction(len(scored_items), len(executed_items))
            comp_rate = _fraction_to_float(comp_frac)
            comp_rate_pct = _fraction_to_pct(comp_frac)

        mean_frac: Fraction | None = None
        mean_pass: float | None = None
        mean_pass_pct: float | None = None
        if scored_items:
            computed_mean = sum((item["_pass_frac"] for item in scored_items), Fraction(0, 1)) / len(scored_items)
            mean_frac = computed_mean
            mean_pass = _fraction_to_float(computed_mean)
            mean_pass_pct = _fraction_to_pct(computed_mean)

        fresh_frac: Fraction | None = None
        fresh_mean: float | None = None
        fresh_mean_pct: float | None = None
        if fresh_scored:
            computed_fresh = sum((item["_pass_frac"] for item in fresh_scored), Fraction(0, 1)) / len(fresh_scored)
            fresh_frac = computed_fresh
            fresh_mean = _fraction_to_float(computed_fresh)
            fresh_mean_pct = _fraction_to_pct(computed_fresh)

        cf_values = [
            item["mean_constraint_fraction"] for item in scored_items if item["mean_constraint_fraction"] is not None
        ]
        if scored_items and len(cf_values) == len(scored_items):
            arm_mean_cf: float | None = sum(cf_values) / len(cf_values)
        else:
            arm_mean_cf = None

        arm_mean_fracs[arm] = mean_frac
        arm_fresh_mean_fracs[arm] = fresh_frac
        arm_summaries[arm] = {
            "executed_count": len(executed_items),
            "scored_count": len(scored_items),
            "not_run_count": len(not_run_items),
            "completion_rate": comp_rate,
            "completion_rate_pct": comp_rate_pct,
            "mean_pass_all": mean_pass,
            "mean_pass_all_pct": mean_pass_pct,
            "fresh_scored_count": len(fresh_scored),
            "fresh_mean_pass_all": fresh_mean,
            "fresh_mean_pass_all_pct": fresh_mean_pct,
            "mean_constraint_fraction": arm_mean_cf,
        }

    orig_mean_frac = arm_mean_fracs["original"]
    rev_mean_frac = arm_mean_fracs["revised"]
    if orig_mean_frac is not None and rev_mean_frac is not None:
        all_diff_frac = rev_mean_frac - orig_mean_frac
        all_scored_diff: float | None = _fraction_to_float(all_diff_frac)
        all_scored_diff_pp: float | None = _fraction_to_pct(all_diff_frac)
    else:
        all_scored_diff = None
        all_scored_diff_pp = None

    orig_fresh_frac = arm_fresh_mean_fracs["original"]
    rev_fresh_frac = arm_fresh_mean_fracs["revised"]
    if orig_fresh_frac is not None and rev_fresh_frac is not None:
        fresh_diff_frac = rev_fresh_frac - orig_fresh_frac
        fresh_only_diff: float | None = _fraction_to_float(fresh_diff_frac)
        fresh_only_diff_pp: float | None = _fraction_to_pct(fresh_diff_frac)
    else:
        fresh_only_diff = None
        fresh_only_diff_pp = None

    matched_seeds = sorted(scored_seeds_by_arm["original"] & scored_seeds_by_arm["revised"])

    stock_summary: dict[str, Any] | None = None
    if study.get("stock_context") is not None:
        sctx = f"{ctx}.stock_context"
        stock = _require_dict(study.get("stock_context"), sctx)
        score_id = _require_str(stock.get("score_id"), f"{sctx}.score_id")
        stock_n = _require_int(stock.get("n_prompts"), f"{sctx}.n_prompts", minimum=1)
        if stock_n != study_n:
            raise ReplayDataError(f"{sctx}.n_prompts ({stock_n}) must match study n_prompts ({study_n})")
        stock_passed = _require_int(stock.get("passed"), f"{sctx}.passed", minimum=0, maximum=stock_n)
        stock_errors = _require_int(stock.get("n_errors"), f"{sctx}.n_errors", minimum=0)
        stock_trunc = _require_int(stock.get("n_truncated"), f"{sctx}.n_truncated", minimum=0, maximum=stock_n)
        stock_cf: float | None = None
        if stock.get("mean_constraint_fraction") is not None:
            stock_cf = _require_float(
                stock.get("mean_constraint_fraction"),
                f"{sctx}.mean_constraint_fraction",
                minimum=0.0,
                maximum=1.0,
            )
        stock_frac = Fraction(stock_passed, stock_n)
        stock_summary = {
            "score_id": score_id,
            "passed": stock_passed,
            "n_prompts": stock_n,
            "n_errors": stock_errors,
            "n_truncated": stock_trunc,
            "pass_all": _fraction_to_float(stock_frac),
            "pass_all_pct": _fraction_to_pct(stock_frac),
            "mean_constraint_fraction": stock_cf,
        }

    heldout_planned = 0
    heldout_executed = 0
    heldout_scored_seeds: dict[str, set[int]] = {"original": set(), "revised": set()}
    if study.get("heldout_trials") is not None:
        hlist = _require_list(study.get("heldout_trials"), f"{ctx}.heldout_trials", allow_empty=True)
        seen_hids: set[str] = set()
        for hidx, raw_h in enumerate(hlist):
            hctx = f"{ctx}.heldout_trials[{hidx}]"
            htrial = _require_dict(raw_h, hctx)
            hid = _require_str(htrial.get("trial_id"), f"{hctx}.trial_id")
            if hid in seen_hids:
                raise ReplayDataError(f"duplicate heldout trial_id '{hid}' in {ctx}")
            seen_hids.add(hid)
            harm = _require_str(htrial.get("arm"), f"{hctx}.arm")
            if harm not in VALID_ARMS:
                raise ReplayDataError(f"{hctx}.arm must be 'original' or 'revised'")
            hseed = _require_int(htrial.get("seed"), f"{hctx}.seed")
            hexec = _require_bool(htrial.get("executed"), f"{hctx}.executed")
            hscored = _require_bool(htrial.get("scored"), f"{hctx}.scored")
            _require_str(htrial.get("status"), f"{hctx}.status")
            if hscored and not hexec:
                raise ReplayDataError(f"{hctx} cannot be scored when executed is false")
            heldout_planned += 1
            if hexec:
                heldout_executed += 1
            if hscored:
                heldout_scored_seeds[harm].add(hseed)

    heldout_valid_pairs = len(heldout_scored_seeds["original"] & heldout_scored_seeds["revised"])

    public_trials = [{k: v for k, v in rec.items() if not k.startswith("_")} for rec in trial_records]

    return {
        "study_id": study_id,
        "date": date,
        "title": title,
        "design": "unpaired_trials",
        "n_prompts": study_n,
        "trials": public_trials,
        "arms": arm_summaries,
        "contrasts": {
            "all_scored_diff": all_scored_diff,
            "all_scored_diff_pp": all_scored_diff_pp,
            "fresh_only_diff": fresh_only_diff,
            "fresh_only_diff_pp": fresh_only_diff_pp,
            "matched_seed_pair_count": len(matched_seeds),
        },
        "stock_context": stock_summary,
        "heldout": {
            "planned_trials": heldout_planned,
            "executed_trials": heldout_executed,
            "valid_pairs": heldout_valid_pairs,
        },
    }


def _validate_paired_arm(arm_obj: Any, study_n: int, ctx: str) -> dict[str, Any]:
    arm = _require_dict(arm_obj, ctx)
    arm_n = _require_int(arm.get("n_prompts"), f"{ctx}.n_prompts", minimum=1)
    if arm_n != study_n:
        raise ReplayDataError(f"{ctx}.n_prompts ({arm_n}) must match study n_prompts ({study_n})")
    passed = _require_int(arm.get("passed"), f"{ctx}.passed", minimum=0, maximum=arm_n)
    n_errors = _require_int(arm.get("n_errors"), f"{ctx}.n_errors", minimum=0)
    n_truncated = _require_int(arm.get("n_truncated"), f"{ctx}.n_truncated", minimum=0, maximum=arm_n)
    native_status = _require_str(arm.get("native_status"), f"{ctx}.native_status")
    if native_status not in VALID_NATIVE_STATUSES:
        raise ReplayDataError(f"{ctx}.native_status is invalid ({native_status})")
    score_source = _require_str(arm.get("score_source"), f"{ctx}.score_source")
    if score_source not in VALID_SCORE_SOURCES:
        raise ReplayDataError(f"{ctx}.score_source is invalid ({score_source})")
    if score_source == "native" and native_status != "completed":
        raise ReplayDataError(f"{ctx} cannot use score_source 'native' with native_status '{native_status}'")
    if score_source == "operator_diagnostic" and native_status == "completed":
        raise ReplayDataError(f"{ctx} cannot use score_source 'operator_diagnostic' when native_status is 'completed'")
    pass_frac = Fraction(passed, arm_n)
    return {
        "passed": passed,
        "n_prompts": arm_n,
        "n_errors": n_errors,
        "n_truncated": n_truncated,
        "native_status": native_status,
        "score_source": score_source,
        "pass_all": _fraction_to_float(pass_frac),
        "pass_all_pct": _fraction_to_pct(pass_frac),
        "_pass_frac": pass_frac,
    }


def _recompute_paired_study(study: dict[str, Any], ctx: str) -> dict[str, Any]:
    study_id = _require_str(study.get("study_id"), f"{ctx}.study_id")
    date = _require_date(study.get("date"), f"{ctx}.date")
    title = _require_str(study.get("title"), f"{ctx}.title")
    study_n = _require_int(study.get("n_prompts"), f"{ctx}.n_prompts", minimum=1)
    pairs_raw = _require_list(study.get("pairs"), f"{ctx}.pairs", allow_empty=False)
    heldout_valid_pairs = _require_int(study.get("heldout_valid_pairs", 0), f"{ctx}.heldout_valid_pairs", minimum=0)

    seen_seeds: set[int] = set()
    pair_records: list[dict[str, Any]] = []
    orig_fracs: list[Fraction] = []
    rev_fracs: list[Fraction] = []
    diff_fracs: list[Fraction] = []
    native_completed_models = 0
    operator_recovered_models = 0

    for idx, raw_pair in enumerate(pairs_raw):
        pctx = f"{ctx}.pairs[{idx}]"
        pair = _require_dict(raw_pair, pctx)
        seed = _require_int(pair.get("seed"), f"{pctx}.seed")
        if seed in seen_seeds:
            raise ReplayDataError(f"duplicate seed {seed} in {ctx}")
        seen_seeds.add(seed)

        orig = _validate_paired_arm(pair.get("original"), study_n, f"{pctx}.original")
        rev = _validate_paired_arm(pair.get("revised"), study_n, f"{pctx}.revised")

        discordant: dict[str, int] | None = None
        if pair.get("discordant_counts") is not None:
            dctx = f"{pctx}.discordant_counts"
            dc = _require_dict(pair.get("discordant_counts"), dctx)
            both_passed = _require_int(dc.get("both_passed"), f"{dctx}.both_passed", minimum=0)
            original_only = _require_int(dc.get("original_only"), f"{dctx}.original_only", minimum=0)
            revised_only = _require_int(dc.get("revised_only"), f"{dctx}.revised_only", minimum=0)
            both_failed = _require_int(dc.get("both_failed"), f"{dctx}.both_failed", minimum=0)
            if both_passed + original_only != orig["passed"]:
                raise ReplayDataError(f"{dctx} both_passed + original_only must equal original.passed")
            if both_passed + revised_only != rev["passed"]:
                raise ReplayDataError(f"{dctx} both_passed + revised_only must equal revised.passed")
            if both_passed + original_only + revised_only + both_failed != study_n:
                raise ReplayDataError(f"{dctx} counts must sum to n_prompts ({study_n})")
            discordant = {
                "both_passed": both_passed,
                "original_only": original_only,
                "revised_only": revised_only,
                "both_failed": both_failed,
            }

        for arm_data in (orig, rev):
            if arm_data["score_source"] == "native":
                native_completed_models += 1
            else:
                operator_recovered_models += 1

        orig_f = orig["_pass_frac"]
        rev_f = rev["_pass_frac"]
        diff_f = rev_f - orig_f
        orig_fracs.append(orig_f)
        rev_fracs.append(rev_f)
        diff_fracs.append(diff_f)

        pair_records.append(
            {
                "seed": seed,
                "original": {k: v for k, v in orig.items() if not k.startswith("_")},
                "revised": {k: v for k, v in rev.items() if not k.startswith("_")},
                "paired_diff": _fraction_to_float(diff_f),
                "paired_diff_pp": _fraction_to_pct(diff_f),
                "paired_diff_prompts": rev["passed"] - orig["passed"],
                "discordant_counts": discordant,
            }
        )

    n_pairs = len(pair_records)
    orig_mean_f = sum(orig_fracs, Fraction(0, 1)) / n_pairs
    rev_mean_f = sum(rev_fracs, Fraction(0, 1)) / n_pairs
    mean_diff_f = sum(diff_fracs, Fraction(0, 1)) / n_pairs
    total_models = 2 * n_pairs

    return {
        "study_id": study_id,
        "date": date,
        "title": title,
        "design": "paired_seeds",
        "n_prompts": study_n,
        "pairs": pair_records,
        "summary": {
            "pair_count": n_pairs,
            "original_mean_pass_all": _fraction_to_float(orig_mean_f),
            "original_mean_pass_all_pct": _fraction_to_pct(orig_mean_f),
            "revised_mean_pass_all": _fraction_to_float(rev_mean_f),
            "revised_mean_pass_all_pct": _fraction_to_pct(rev_mean_f),
            "mean_paired_diff": _fraction_to_float(mean_diff_f),
            "mean_paired_diff_pp": _fraction_to_pct(mean_diff_f),
            "total_models": total_models,
            "native_completed_models": native_completed_models,
            "operator_recovered_models": operator_recovered_models,
            "all_models_scored": True,
            "all_native_trials_scored": native_completed_models == total_models,
            "heldout_valid_pairs": heldout_valid_pairs,
        },
    }


def recompute_all(dataset: Any) -> dict[str, Any]:
    """Validate an aggregate dataset and recalculate every score, mean and difference."""
    root = _require_dict(dataset, "root")
    version = _require_int(root.get("schema_version"), "schema_version")
    if version != SCHEMA_VERSION:
        raise ReplayDataError(f"unsupported schema_version {version} (expected {SCHEMA_VERSION})")

    studies_raw = _require_list(root.get("studies"), "studies", allow_empty=False)
    seen_ids: set[str] = set()
    seen_dates: set[str] = set()
    computed: list[dict[str, Any]] = []

    for idx, raw_study in enumerate(studies_raw):
        sctx = f"studies[{idx}]"
        study = _require_dict(raw_study, sctx)
        design = _require_str(study.get("design"), f"{sctx}.design")
        if design == "unpaired_trials":
            result = _recompute_unpaired_study(study, sctx)
        elif design == "paired_seeds":
            result = _recompute_paired_study(study, sctx)
        else:
            raise ReplayDataError(f"{sctx}.design must be 'unpaired_trials' or 'paired_seeds'")

        if result["study_id"] in seen_ids:
            raise ReplayDataError(f"duplicate study_id '{result['study_id']}'")
        if result["date"] in seen_dates:
            raise ReplayDataError(f"duplicate study date '{result['date']}'")
        seen_ids.add(result["study_id"])
        seen_dates.add(result["date"])
        computed.append(result)

    return {
        "schema_version": SCHEMA_VERSION,
        "study_count": len(computed),
        "studies": computed,
    }


def format_report(summary: dict[str, Any]) -> str:
    """Format recalculated historical study tables as plain text."""
    lines: list[str] = []
    for idx, study in enumerate(summary["studies"]):
        if idx > 0:
            lines.append("")
        lines.append(f"Study {study['date']} - {study['title']}")
        lines.append(f"Design {study['design']} on {study['n_prompts']} prompts")

        if study["design"] == "unpaired_trials":
            lines.append(
                "Trial   Arm       Pack      Seed  Role       Status                Pass-all        Constraint"
            )
            for trial in study["trials"]:
                if trial["scored"]:
                    pass_str = f"{trial['passed']}/{trial['n_prompts']} ({_format_pct(trial['pass_all_pct'])})"
                else:
                    pass_str = "-"
                cf_str = (
                    _format_pct(trial["mean_constraint_fraction"] * 100.0)
                    if trial["mean_constraint_fraction"] is not None
                    else "-"
                )
                lines.append(
                    f"{trial['trial_id']:<7} {trial['arm']:<9} {trial['pack']:<9} "
                    f"{trial['seed']:<5} {trial['role']:<10} {trial['status']:<21} "
                    f"{pass_str:<15} {cf_str}"
                )

            orig = study["arms"]["original"]
            rev = study["arms"]["revised"]
            orig_rel = (
                f"{orig['scored_count']}/{orig['executed_count']} ({_format_pct(orig['completion_rate_pct'])})"
                if orig["completion_rate_pct"] is not None
                else "0/0"
            )
            rev_rel = (
                f"{rev['scored_count']}/{rev['executed_count']} ({_format_pct(rev['completion_rate_pct'])})"
                if rev["completion_rate_pct"] is not None
                else "0/0"
            )
            orig_mean = _format_pct(orig["mean_pass_all_pct"]) if orig["mean_pass_all_pct"] is not None else "none"
            rev_mean = _format_pct(rev["mean_pass_all_pct"]) if rev["mean_pass_all_pct"] is not None else "none"
            rev_fresh = (
                _format_pct(rev["fresh_mean_pass_all_pct"]) if rev["fresh_mean_pass_all_pct"] is not None else "none"
            )
            contrasts = study["contrasts"]
            all_diff = (
                _format_diff_pp(contrasts["all_scored_diff_pp"])
                if contrasts["all_scored_diff_pp"] is not None
                else "unavailable"
            )
            fresh_diff = (
                _format_diff_pp(contrasts["fresh_only_diff_pp"])
                if contrasts["fresh_only_diff_pp"] is not None
                else "unavailable"
            )

            lines.append(f"Reliability original {orig_rel}, revised {rev_rel}")
            lines.append(
                f"Scored mean original {orig_mean}, revised all-scored {rev_mean}, revised fresh-only {rev_fresh}"
            )
            lines.append(
                f"Unpaired difference (revised minus original) all-scored {all_diff}, "
                f"fresh-only {fresh_diff}, matched seed pairs {contrasts['matched_seed_pair_count']}"
            )
            stock = study["stock_context"]
            if stock is not None:
                stock_cf = (
                    _format_pct(stock["mean_constraint_fraction"] * 100.0)
                    if stock["mean_constraint_fraction"] is not None
                    else "-"
                )
                lines.append(
                    f"Stock context (untrained, not SFT) {stock['score_id']} "
                    f"{stock['passed']}/{stock['n_prompts']} ({_format_pct(stock['pass_all_pct'])}), "
                    f"constraint {stock_cf}, truncated {stock['n_truncated']}/{stock['n_prompts']}"
                )
            heldout = study["heldout"]
            lines.append(
                f"Held-out H1 valid pairs {heldout['valid_pairs']} "
                f"(planned {heldout['planned_trials']}, executed {heldout['executed_trials']})"
            )

        else:
            lines.append("Seed  Original         Revised          Diff       Native status (orig / rev)")
            for pair in study["pairs"]:
                orig = pair["original"]
                rev = pair["revised"]
                orig_str = f"{orig['passed']}/{orig['n_prompts']} ({_format_pct(orig['pass_all_pct'])})"
                rev_str = f"{rev['passed']}/{rev['n_prompts']} ({_format_pct(rev['pass_all_pct'])})"
                diff_str = _format_diff_pp(pair["paired_diff_pp"])
                status_str = f"{orig['native_status']} / {rev['native_status']}"
                lines.append(f"{pair['seed']:<5} {orig_str:<16} {rev_str:<16} {diff_str:<10} {status_str}")
                dc = pair["discordant_counts"]
                if dc is not None:
                    lines.append(
                        f"      discordant original-only {dc['original_only']}, "
                        f"revised-only {dc['revised_only']}, "
                        f"both-passed {dc['both_passed']}, both-failed {dc['both_failed']}"
                    )
            s = study["summary"]
            lines.append(
                f"Mean  {_format_pct(s['original_mean_pass_all_pct']):<16} "
                f"{_format_pct(s['revised_mean_pass_all_pct']):<16} "
                f"{_format_diff_pp(s['mean_paired_diff_pp'])}"
            )
            lines.append(
                f"Native completion {s['native_completed_models']}/{s['total_models']}, "
                f"operator-recovered {s['operator_recovered_models']}/{s['total_models']}, "
                f"all_native_trials_scored={str(s['all_native_trials_scored']).lower()}, "
                f"held-out H1 valid pairs {s['heldout_valid_pairs']}"
            )

    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Recalculate aggregate scores, means and paired differences for historical Nightshift studies."
    )
    parser.add_argument(
        "path",
        nargs="?",
        default=str(DEFAULT_DATA_PATH),
        help="Path to the aggregate studies JSON file.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        dest="as_json",
        help="Emit recalculated summary as JSON.",
    )
    args = parser.parse_args(argv)

    try:
        dataset = load_dataset(args.path)
        summary = recompute_all(dataset)
    except ReplayDataError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    if args.as_json:
        print(json.dumps(summary, indent=2, sort_keys=True))
    else:
        sys.stdout.write(format_report(summary))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
