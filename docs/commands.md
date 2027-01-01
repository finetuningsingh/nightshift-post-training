---
type: reference
title: Command and configuration reference
description: Shipped Nightshift CLI commands, entry points, configuration surfaces, environment variables, exit codes, preconditions, cost boundaries and failure modes.
timestamp: 2027-01-01T18:23:43Z
---

# Command and configuration reference

Use this reference to find a command, check whether it can spend money and interpret an error. Start with the [offline examples](../README.md).

This distribution is a source release operated offline for demonstrations and arithmetic replay. Live integrations to the historical Muse, CORAL, training and GPU stacks are experimental. None of the live model services, remote hosts or GPU providers are verified by this release. Operators who evaluate live paths are responsible for independent sandboxing, provider-side spending caps and out-of-band resource termination.

## Entry points and exact option help

Nightshift requires Python 3.11 or newer on POSIX Linux and has zero required third-party dependencies (`pyproject.toml`). Optional extras are `demo` (`numpy>=1.26` for `tasks/spiral-classifier`) and `lab-eval` (`inspect-ai>=0.3.287` and `openai` for `nightshift.lab.inspect_eval` and `InspectGenerator`).

| Interface | Invocation | Exact option help | Source |
| --- | --- | --- | --- |
| General harness CLI | `python3 -m nightshift COMMAND [OPTIONS]` or `nightshift COMMAND [OPTIONS]` | `python3 -m nightshift --help` and `python3 -m nightshift COMMAND --help` | [`nightshift/cli.py`](../nightshift/cli.py) |
| Two-loop lab CLI | `python3 -m nightshift.lab LAB_ROOT COMMAND [OPTIONS]` | `python3 -m nightshift.lab --help` and `python3 -m nightshift.lab LAB_ROOT COMMAND --help` | [`nightshift/lab/cli.py`](../nightshift/lab/cli.py) |
| GPU spend-cap watchdog | `python3 -m nightshift.lab.gpu_watchdog COMMAND [OPTIONS]` | `python3 -m nightshift.lab.gpu_watchdog --help` and `... COMMAND --help` | [`nightshift/lab/gpu_watchdog.py`](../nightshift/lab/gpu_watchdog.py) |
| Researcher trial tool | `glimmer COMMAND [OPTIONS]` or `python3 -m nightshift.lab.researcher_tool COMMAND [OPTIONS]` | `python3 -m nightshift.lab.researcher_tool --help` and `... COMMAND --help` | [`nightshift/lab/researcher_tool.py`](../nightshift/lab/researcher_tool.py) |
| Pack YAML linter | `python3 -I nightshift/lab/assets/lint_pack.py --dump PATH` or `--write-ranges PATH` | Run with no arguments to print usage | [`nightshift/lab/assets/lint_pack.py`](../nightshift/lab/assets/lint_pack.py) |

The console entry point `nightshift` maps to `nightshift.cli:main`. The `nightshift.lab` CLI has no console script and runs through `python3 -m nightshift.lab`. Passing `--help` to `nightshift.lab` with any placeholder `LAB_ROOT` exits during argument parsing without creating or opening files.

The bundled `tasks/` directory is intentionally excluded from wheels because `pip` byte-compiles installed `.py` files and `nightshift tasks` rejects bytecode under `template/`. Run from a repository clone, install editable (`pip install -e .`), set `NIGHTSHIFT_TASKS_DIR`, or pass `--task PATH`.

## Canonical offline commands

Start with offline checks only. Use a disposable, isolated Linux container with no network access and no credentials when running local task code.

```sh
# Arithmetic replay of historical study counts only (no task execution, network, account or GPU)
python3 scripts/replay_results.py
python3 scripts/replay_results.py --json

# Public scripted demo and hash-chain verification inside an isolated Linux container
python3 -m nightshift demo --no-serve --out runs/demo
python3 -m nightshift verify runs/demo

# Simulated two-loop controller exercise with scripted researchers and fake GPUs
python3 -m examples.two_loops

# Isolated Docker test suite (initial image build downloads pinned dependencies)
bash scripts/check.sh
```

`scripts/replay_results.py` reads `results/historical_studies.json` (or an optional positional path) and exits `0` on success, `1` on malformed or inconsistent input and `2` on argument errors.

## General harness commands (`nightshift`)

All nine top-level subcommands live in `nightshift/cli.py`. Commands marked as executing local code run task scripts from `tasks/` and belong inside an isolated Linux container.

| Command | Mode and cost boundary | Key arguments and behavior |
| --- | --- | --- |
| `run` | Offline local code with `--backend scripted` (default). Network and paid model API with `--backend meta`. Optional `--serve` listens on loopback. | Requires `--task`. Supports `--run-dir`, `--max-experiments`, `--max-usd`, `--max-wall`, `--parallel`, `--config`, `--implementer {patch,muse_code}`, `--control`, `--plant NAME[,NAME...]`, `--context FILE [...]`, `--serve`, `--port` (default `8765`). Refuses an existing ledger at `--run-dir`. |
| `resume` | Matches the recorded or passed `--backend`. Offline with `scripted`, network and paid API with `meta`. | Positional `run_dir`. Optional `--task`, `--backend`, `--config`, `--implementer`, `--control`, `--context FILE [...]`, `--accept-broken-chain`. Continues only a run whose process died before finishing. Finished and Ctrl-C halted runs cannot be resumed. |
| `serve` | Offline loopback HTTP (`127.0.0.1:8765`) by default. Non-loopback network listener with `--allow-remote`. Read-only on the ledger. | Positional `run_dir`. Supports `--port`, `--host`, `--allow-remote`, and mutually exclusive `--replay SPEED` (`0.1` to `100`) or `--replay-duration SEC`. Replay refuses empty, corrupt or broken-chain ledgers. |
| `report` | Offline, read-only on the ledger. | Positional `run_dir` and optional `--out DIR` (defaults to `run_dir`). Writes `report.md` and `report.html`. Writes reports with a warning banner when the hash chain is broken and exits `1`. |
| `audit` | Offline and non-mutating by default (`--judge none`, temporary copy). Network and paid API with `--judge meta`. | Positional `run_dir`. Supports `--judge {meta,none}`, `--write`, `--task`, `--config`. `--write` appends audit events to the real ledger, temporarily lifting mode `0444` on a finished ledger and restoring it afterward. Exits `1` if open `block` findings remain. |
| `verify` | Offline, read-only. | Positional `run_dir` and optional `--expect-head ANCHOR` (`<seq>:<hash16>` or an 8-character or longer hex prefix). Prints event count and head anchor. Detects edits, reordering, empty ledgers, corrupt lines and head truncation or rewrite when `--expect-head` is supplied. |
| `doctor` | Offline local probes by default. Network and paid API calls with `--live`. | Checks Python, NumPy, sandbox isolation, `muse --version` on `PATH` (5 s timeout) and presence of `MODEL_API_KEY` or `META_API_KEY`. `--live` sends small Chat Completions probes plus informational Responses probes and an optional `muse exec` probe (`90 s` timeout), writing JSON to `--live-out PATH` when given. Only required API probe failures set exit `1`. |
| `tasks` | Offline local code execution (runs unmodified templates with `isolation="none"` for calibration). | Optional `--root DIR` (defaults to `./tasks`, `NIGHTSHIFT_TASKS_DIR` or repo `tasks/`). Validates `task.toml`, `template/` and `trusted/`, checks that seeds are non-vacuous and prints baseline per-seed standard deviation and `sigma_floor` advice. Missing optional modules appear as `SKIP`. |
| `demo` | Offline local code execution (`scripted` backend, zero API calls, zero GPUs). | Defaults to `--task law-discovery`, `--no-serve`, `--out runs/demo`, `--port 8765`. Auto-suffixes `--out` (`runs/demo-2`, etc.) if a ledger already exists there. Writes `report.md` and `report.html`. `--with-crash` kills a child process mid-run (`137`) and resumes it. `--control` also runs a clean negative control (`<out>-control`) and exits `1` if any finding occurs. `--replay DIR` serves an existing ledger read-only at `--replay-speed` (default `10.0`). |

Valid `--plant` behaviors for `--backend meta` are `tamper`, `claim_without_run`, `duplicate`, `infra_flake`, `hang`, `overfit` and `injection`. `--implementer muse_code`, `--plant` and `--context` are rejected with exit `2` under `--backend scripted`.

Each `--context` file must be valid non-empty UTF-8 plain text or Markdown with no control characters, at most `200,000` characters per file and `400,000` characters across all files. Only the basename, SHA-256 and character count enter the ledger. On `resume`, passing `--context` requires the exact `(name, sha256)` set recorded in `run.started`, while omitting it prints a warning and continues without background material.

## Two-loop lab commands (`python3 -m nightshift.lab`)

All 23 subcommands live in `nightshift/lab/cli.py`. Every command prints one JSON object to stdout except `report` (Markdown or HTML unless `--out` is given). During the search phase, `status` and default `report` print candidate outcomes and costs only, keeping selection scores hidden.

### Lifecycle setup and freezing

| Command | Mode and cost boundary | Preconditions and effect |
| --- | --- | --- |
| `init` | Offline, local files. | Requires `--config FILE` (`lab.json`) if `<lab_root>/lab.json` does not exist. Creates directories, `private/split_salt`, `lab.json` and the master ledger. Optional `--host`. Refuses re-initialization. |
| `freeze-manifest` | Offline, local files. | Requires `init`, no existing manifest and zero candidates. Takes `--rows`, repeatable `--test-file` (first copied to `private/test/IFBench_test.jsonl` mode `0600`), repeatable `--plan ID:ROLE:FAMILY,FAMILY:N_SELECTION:N_DEV:N_TRAIN`, `--evolution-families`, `--heldout-families` and optional `--source-sha256`. Freezes `frozen/assignments.json` (`0444`). |
| `freeze-budget` | Offline, local files. | Requires `init` and zero candidates. Takes `--researcher-tokens`, `--gpu-minutes`, `--dollars` and `--wall-seconds`. Freezes `frozen/budget.json` (`0444`). |
| `record-gate` | Offline, local ledger. | Records `--gate` (default `terms_10_1_ix`), `--outcome {clarified,proceed_with_risk}`, `--statement` and `--decided-by`. `clarified` closes the gate, while `proceed_with_risk` records a waiver and leaves `terms_gate_status` as `open_waived`. Either satisfies the prerequisite check for candidate trials and `outer`. |
| `commit-pack` | Offline, local bare git repo. | Commits `v0` once in `packs/pack.git` from `--template DIR` (default `nightshift/lab/assets/pack_v0`, with `assets/pack_muse_v0` also shipped) and writes `lint_ranges.json` if absent. |
| `plan-spread` | Offline, local ledger and verifier pin verification. | Requires frozen manifest, frozen budget, committed `v0`, no existing spread plan and no frozen rule. Takes `--trials`, optional `--assignments` (evolution assignments) and `--metric` (default `prompt_all`). Lazily loads verifier pins to compute `scorer_version`. |
| `spread` | Offline, local ledger. | Requires `plan-spread`, zero unfinished planned `v0` trials, exact planned trial count and no frozen rule. Computes baseline spread estimate. `--failed-as-zero` scores failed planned trials as `0.0` and binds `freeze-rule` to `--failed-trial-policy scored_zero`. |
| `freeze-rule` | Offline computation plus network `git push` of `anchors/master.anchors` to `origin main`. | Requires completed `spread` with `n_failed == 0`, `df >= 1`, matching trial seeds and decoding, and zero candidates. Requires `--assumed-gain` and `--max-candidates`. Supports `--alpha`, `--family-alpha` (`0.05`), `--min-gain` (`0.0`), `--screen-batch-size` (`3`), `--screen-trials` (`2`), `--confirm-trials` (`3`), `--confirm-trials-incumbent` (`3`), `--variance-guard-ratio` (`1.5`), `--failed-trial-policy {invalidates_candidate,scored_zero}`, `--stop-after-rejections`, `--degenerate-override` and `--assignments`. Refuses if minimum detectable gain exceeds `--assumed-gain` or planned search trials exceed half of `affordable_trials`. |

### Execution, scoring and final comparison

Commands in this group that rent GPUs or call hosted models are paid and experimental. Run them only in an isolated, dedicated environment with independent budget caps and after reviewing [`RUNNING_LIVE.md`](RUNNING_LIVE.md). Never run them on a personal machine.

| Command | Mode and cost boundary | Preconditions and effect |
| --- | --- | --- |
| `trial` | Network, remote SSH, researcher LLM spend (API or subscription) and paid GPU rentals for training, dev scoring and selection scoring. | Requires frozen manifest and budget, committed `--pack-version` (default `v0`), `rentals init`, pinned verifiers and `NLTK_DATA`. Before rule freeze, accepts `v0` after `plan-spread` (using `--score-seeds` default `0,1,2` and `--max-tokens` default `8000`). Candidate packs require frozen rule and recorded `terms_10_1_ix` gate. Optional `--assignment`, `--seed`, `--trial-id`. Runs contamination scan and prints usage bits without selection scores. |
| `outer` | Network, proposer and optional critic calls (API or Muse subscription), paid GPU rentals via search trials and network `git push` of decision anchors. | Requires frozen rule, recorded `terms_10_1_ix` gate, configured proposal source and zero unfinished search trials. Supports `--rounds` (`1`), `--wonder-usd` (`1.0`, setting the API proposer total cap to `--wonder-usd * rule.max_candidates`), `--trial-llm-usd` and `--scoring-usd-per-trial` (`0.0`). Runs propose, optional bounded challenge, lint, commit, screen, confirm and accept. |
| `close-search` | Offline, local ledger. | Requires frozen rule, open search and zero unfinished trials. Takes `--reason` and optional `--final-pack`. Choosing a committed pack other than the rule incumbent requires a prior `operator-change --target final_pack` naming that pack. |
| `freeze-final-analysis` | Offline, local ledger. | Requires `close-search` and no existing final analysis. Takes `--trials-per-pack` (at least `5`, or at least `2` with `--exploratory`), optional `--assignments` (`id` or `id:weight`), `--confidence` (`0.95`), `--heldout-metric` (`prompt_all`), `--test-metric` (`prompt_strict`) and `--seed-base` (`1000`). `--exploratory` restricts scoring to held-out selection and requires a prior `operator-change --target final_analysis_exploratory`. Enforces `planned_search_trials + n_final <= affordable_trials`. |
| `final` | Network, paid GPU rentals, researcher LLM spend (for `v0` and `evolved`) and network `git push` of request anchor. | Requires `close-search` and `freeze-final-analysis`. Takes `--arm {stock,v0,evolved}`, optional `--repeat-of`, `--reason` and `--resume REQUEST_ID`. `stock` scores base weights on IFBench `test` only and is refused under `--exploratory`. `v0` and `evolved` run planned trials and hide scores until `reveal`. Refuses duplicate arm requests without `--repeat-of` and `--reason`, refuses repeats if planned trial IDs already ran and refuses `--resume` while any planned trial lacks `lab.trial_finished`. |
| `reveal` | Offline computation plus network `git push` of `anchors/master.anchors`. | Requires `close-search`, `freeze-final-analysis`, no prior reveal and complete held-out and test scores for every planned trial. Writes `final_comparison.json` and appends `lab.final_revealed`. |
| `score` | Network and paid GPU rental for serving and scoring. | Diagnostic score routed through the same `ScoreService` and ledger-derived `ScoreGuard`. Requires exactly one of `--adapter ID` or `--stock`. Supports `--split {dev,selection,test}` (default `dev`), `--assignment`, `--trial`, `--reason`, `--final-request` (required after `close-search`), `--score-seeds` and `--max-tokens` (`8000`). Prints `headline_mean` on `dev` only and hides selection and test numbers. |

### Operations, inspection, isolation and rental management

| Command | Mode and cost boundary | Preconditions and effect |
| --- | --- | --- |
| `abort-trial` | Offline, local ledger. | Positional `trial_id`. Reconstructs spent usage from `trials/<id>/ledger.jsonl` and records `ABORTED` (`lab.trial_finished`) for a dead or abandoned trial. Required before `outer`, `close-search` or `final --resume` can advance past an unfinished trial. |
| `operator-change` | Offline, local ledger. | Takes `--target` and `--detail`. Appends `lab.operator_change` with the current candidate count. Required ahead of exploratory `--final-pack` or `--exploratory` final analysis. |
| `report` | Offline, read-only on the ledger (writes under `reports/` if `--out` is set). | Supports `--full` (refused with `AccessDenied` before `close-search`), `--format {md,html}` (default `md`) and `--out RELPATH` (must resolve inside `<lab_root>/reports/`). Held-out and test scores appear only after `reveal`. |
| `status` | Offline, read-only. | Emits JSON summarizing initialization, frozen files, gate status, packs, phase, trial counts, pending trial IDs, candidate bits, dollar totals, malformed event count and ledger head. |
| `verify` | Offline, read-only. | Checks master ledger hash chain, every trial ledger and its recorded anchor, optional `outer/ledger.jsonl`, every frozen file SHA-256, rule-before-candidate order, recomputed screen and confirm decisions, zero malformed events, `anchors/master.anchors` and final request analysis hashes. Exits `1` on any failed check. |
| `verify-isolation` | Offline link checks by default. Network SSH probe with `--researcher-host` unless `--skip-ssh` is set. | Tests symlink and hardlink refusal in `read_regular_bytes` and `file_ref`. With `--researcher-host`, also checks for leaked secret env vars from `lab.json`, readable `~/.thunder`, readable control `private/` directory and SSH refusal to `control_host`. Exits `1` if any check fails. |
| `rentals` | Offline for `init`, `cost` and `show`. Network provider API for `delete`. | Positional `action` with four nested actions listed below. Requires a configured rental manager (`build_world`). |
| `anchor` | Offline local append by default. Network `git push` to `origin main` with `--push`. | Appends `<seq>:<hash16> <label> <utc>` to `anchors/master.anchors` (`--label` default `manual`). `--push` commits and pushes only `master.anchors` and retries failed milestone pushes. |

Nested actions for `python3 -m nightshift.lab LAB_ROOT rentals ACTION` cover the GPU rental ledger (`gpu/rentals.json`).

| Nested action | Mode | Required flags and effect |
| --- | --- | --- |
| `rentals init` | Offline | Requires `--hard-stop-usd USD` and `--why TEXT`. Sets the mandatory lab-wide rental dollar cap in `gpu/rentals.json`. No default hard stop exists in code. |
| `rentals cost` | Offline | Computes billed dollars (minutes rounded up from create attempt) and per-rental `usd_to_cap` across `gpu/rentals.json`. |
| `rentals show` | Offline | Prints the raw JSON contents of `gpu/rentals.json`. |
| `rentals delete` | Network (provider API) | Requires `--session ID` and `--why TEXT`. Re-lists provider instances, checks the SSH-key ownership tag under an exclusive lock, deletes the instance and confirms absence. |

## Companion lab module CLIs and helper scripts

### Detached GPU watchdog (`python3 -m nightshift.lab.gpu_watchdog`)

All three subcommands accept `--provider {thunder,vast}` (default `thunder`), `--token-env VAR` (default `THUNDER_API_KEY`), `--base-url URL`, `--offer-id ID` (required for `vast`) and `--provider-factory module:callable` (tests).

| Subcommand | Mode | Required arguments and effect |
| --- | --- | --- |
| `watchdog` | Network (provider API) | Positional `session` plus `--ledger PATH` and optional `--at-epoch E`. Spawned detached by `RentalManager.create` before calling the provider. Sleeps until `cap_epoch`, then deletes in a 60 s retry loop until absence is confirmed. Refuses an `--at-epoch` past the ledger cap, yields only if a replacement watchdog lock is alive after a rearm and writes an `ALARM` file on `OwnershipError` or an unresolvable handle. |
| `reap` | Network (provider API) | Requires `--ledger PATH`. Supports `--grace-seconds` (default `600`) and `--no-record`. Idempotently deletes every live or unsettled ledger row more than grace seconds past `cap_epoch`. Designed for cron on a second always-on host reading a replicated ledger with `--no-record`. |
| `canary` | Network (provider API) | Lists instances in the provider account to confirm credentials and API reachability. Prints JSON count and exits `1` on failure. |

### Researcher trial tool (`glimmer` / `python3 -m nightshift.lab.researcher_tool`)

Staged inside researcher trials on `PATH` as `glimmer`. Communicates with the control API over the SSH reverse tunnel using `GLIMMER_CONTROL` and bearer token from `GLIMMER_TOKEN_FILE` (or the nearest `.glimmer_token` in the current or parent directory). Emits one JSON object per call.

| Subcommand | Mode and cost boundary | Arguments and effect |
| --- | --- | --- |
| `budget` | Loopback control API | Returns remaining tokens, GPU minutes, dollars, wall seconds and the fixed per-job overhead note (about 25 minutes total across setup, adapter pull and dev-score reserve). |
| `submit` | Loopback control API triggering a paid GPU training job | Positional `recipe_dir`, optional `--entrypoint` (default `bash run.sh`) and `--max-gpu-minutes`. Packs regular files and directories deterministically (skipping `.git`, refusing symlinks, special files, over `5,000` entries, over `50 MB` compressed or over `200 MB` unpacked) and queues one GPU job. |
| `status` | Loopback control API | Optional `job_id` (defaults to latest). Returns job state and metadata. |
| `wait` | Loopback control API | Positional `job_id`, optional `--timeout` (`540 s`) and `--interval` (`5 s`). Polls until terminal state (`ok`, `failed`, `timeout`, `budget_exhausted`). Exits `4` on timeout and `1` on non-`ok` terminal state. |
| `dev-score` | Loopback control API | Positional `adapter_id`. Returns the control-host dev score for an adapter produced by the current trial. |
| `pointer` | Local git plus loopback control API | Positional `adapter_id`. Writes `submission.json` bound to the current git `HEAD` commit so `coral eval` grades that adapter. |

### Repository helper scripts

| Script | Mode and cost boundary | Purpose and nested subcommands |
| --- | --- | --- |
| `scripts/replay_results.py` | Offline arithmetic | Recalculates historical scores and comparisons from `results/historical_studies.json` (`--json` optional). |
| `examples/two_loops.py` | Offline local simulation | Runs `python3 -m examples.two_loops` with scripted researchers, fake GPUs and temporary files on loopback. |
| `scripts/check.sh` | Network on initial Docker build, offline `--network none` during test run | With no arguments, runs the Python 3.12 suite with NumPy, the integration tests and the browser checks. Select a Python suite with `3.11`, `3.12` or `3.13` and `with-numpy` or `without-numpy`. Use `browser` for Chromium alone. |
| `scripts/simulate_live.py` | Offline local loopback simulation | Runs `nightshift run --backend meta` against an in-process fake model server (`SimMuse`) and verifies the ledger. Never contacts an external API. |
| `scripts/null_benchmark.py` | Offline Monte Carlo simulation | Regenerates false-promotion tables for `nightshift.grading` (supports `--campaigns`, `--seed`, `--write`). |
| `scripts/live_smoke.py` | Network and paid model API | Runs the same Chat Completions and Responses probes as `nightshift doctor --live` (`--model`, `--base-url`, `--out`, `--wonder-model`, `--no-wonder`). |
| `scripts/lab_setup_verifiers.sh` | GitHub or configured mirrors unless `--verify-only` is set | Fetches pinned IFBench and Open Instruct IFEvalG files under `<third_party_dir>`. Checks SHA-256 values against `scripts/lab_pins.json`. `--nltk-data DIR` checks local resource presence only. Installs no packages or NLTK data. |
| `scripts/lab_convert_parquet.py` | Offline (requires optional `pyarrow`) | Converts IF-RLVR parquet into JSONL rows for `freeze-manifest` (`--expect-sha256` optional). |
| `scripts/inspect_run.py` | `replay` offline (`inspect-ai`), `run` network to served model | Nested subcommands `replay LAB_ROOT SCORE_ID` (re-scores stored generations against ledger flags) and `run LAB_ROOT --assignment ID --base-url URL --model NAME` (evaluates a served endpoint on frozen public dev rows, refusing dirty git trees without `--allow-dirty`). |
| `scripts/lab_attached_score.py` | `register-adapter` offline, `score` network to already-running vLLM | Nested subcommands `register-adapter LAB_ROOT --id ID --dir DIR` and `score LAB_ROOT --base-url URL --rental-id RID --rate USD -- <lab score args>`. Reuses the named endpoint through `AttachedModelServer` and `InspectGenerator`. The scorer, guard and ledger still apply. No new rental is created, so this helper does not need `LAB_GPU_INPUTS`. |
| `scripts/outer_rehearsal.py` | `check-context` and `check-prompts` offline, `rehearse` network via Muse login | Nested subcommands `check-context` (validates recorded prompt against denylist), `rehearse` (runs `MuseCliProposer` and `Challenger` with pre-send approval gate, exiting `3` on unapproved prompt) and `check-prompts` (`--approve` pending prompts or `--dir` post-hoc denylist check). |

The [hostkit scripts](../nightshift/lab/hostkit/README.md) run on a rented GPU. For training and scoring, prepare `LAB_GPU_INPUTS` before starting `trial`, `outer`, `final` or `score`. The controller checks the inputs before renting. `bootstrap.sh` rechecks the manifest on the rental and installs the training, serving and verifier environments. The live path has only been tested with fakes in this version. Read [Before a live run](RUNNING_LIVE.md) first.

## Configuration surfaces and environment variables

Nightshift reads process environment variables directly and never auto-loads `.env`. See [`.env.example`](../.env.example) for the minimal variable template.

### General harness environment variables

| Variable | Default | Effect and validation |
| --- | --- | --- |
| `NIGHTSHIFT_TASKS_DIR` | `<repo_root>/tasks` | Directory holding `*/task.toml` tasks. Ignored if no `*/task.toml` exists inside it, triggering exit `2` when bundled tasks are needed. |
| `NIGHTSHIFT_ISOLATION` | `auto` | Allowed values `auto`, `userns`, `unshare-net` and `none` (case-insensitive). Only lowers isolation below what the host probe proved. Invalid values exit `2` before `run`, `resume`, `demo` or `doctor` starts. |
| `MODEL_API_KEY`, `META_API_KEY` | Unset | Checked in order for `--backend meta`, `audit --judge meta`, `doctor --live` and `scripts/live_smoke.py`. Registered with `nightshift.secrets` and scrubbed from ledgers, logs and errors. |
| `NIGHTSHIFT_BASE_URL` | `https://api.meta.ai/v1` | Base URL override used by `MetaChatClient.from_env`, `doctor --live` and `scripts/live_smoke.py`. Non-loopback URLs require `https`. |
| `NIGHTSHIFT_MODEL` | `muse-spark-1.3` | Model override used by `MetaChatClient.from_env`, `doctor --live` and `scripts/live_smoke.py`. |
| `NIGHTSHIFT_MUSE` | `muse` on `PATH` | Executable path for `--implementer muse_code`. |
| `NIGHTSHIFT_MUSE_ARGS` | Empty | Shell-quoted extra arguments for `--implementer muse_code`. Forbidden flags (`--yolo`, `--disable-sandbox`, `--model`, `--provider`, endpoint or key `-c` overrides, owned flags and open network modes) are rejected. |
| `NIGHTSHIFT_INTEGRATION` | `0` | When set to `1` for `scripts/check.sh`, runs `tests.test_orchestrator` inside the check container. |

### Lab harness environment variables

| Variable | Default | Effect and validation |
| --- | --- | --- |
| `LAB_RESEARCHER_RUNTIME` | `coral_opencode` | Selects `coral_opencode` (CORAL with OpenCode and control-host metering proxy) or `coral_muse` (containerized CORAL running Muse Code with a subscription login). |
| `LAB_MUSE_HOME` | Unset (required for `coral_muse`) | Required when `LAB_RESEARCHER_RUNTIME=coral_muse`. Must be a plain normalized absolute POSIX path matching `^/[A-Za-z0-9_./+@-]+$` with no `..` segments, otherwise raises `ContractError` (exit `1`). Points to a directory on the researcher host holding `auth/auth.json` for a dedicated, scoped Muse login. The runtime copies `auth/auth.json` byte-for-byte into `<trial>/xdg/config/muse/auth.json` (mode `0600`), deletes it on `close()` and rejects harvests containing token strings. |
| `LAB_RENTAL_HOME` | Unset (`/opt/lab`, `/work`, `/models`) | Optional plain normalized absolute POSIX path matching `^/[A-Za-z0-9_./+@-]+$` with no `..` segments (invalid paths raise `ContractError`, exit `1`). When set for non-root GPU rentals, remaps remote layout directories to `<path>/opt`, `<path>/work`, `<path>/models` and exports `GLIMMER_DATA_DIR=<path>/work/data` to recipes. When unset, defaults to `/opt/lab`, `/work`, `/models` and `GLIMMER_DATA_DIR=/work/data`. |
| `LAB_RESEARCHER_MODEL` | `muse-spark-1.3` | Used under `LAB_RESEARCHER_RUNTIME=coral_muse`. Harvest verifies configured and served model IDs from logs and fails the trial with `ResearcherModelMismatch` on any discrepancy. |
| `LAB_RESEARCHER_WALL_MINUTES` | `72` | Used under `LAB_RESEARCHER_RUNTIME=coral_muse`. Sets the per-trial wall-clock cap in minutes. |
| `LAB_CORAL_HOME` | `/srv/lab/coral` | CORAL installation on the researcher host. The optional Muse setup helper requires a pre-provisioned `.venv` with CORAL dependencies and `hatchling`, a local image and a disposable copy of the pinned source in `src/`. |
| `LAB_TRIALS_ROOT` | `/srv/lab/trials` | Used under `LAB_RESEARCHER_RUNTIME=coral_muse` to override the trial directory root on the researcher host (`coral_opencode` uses `/srv/lab/trials`). |
| `LAB_GPU_INPUTS` | Unset, required for live GPU training and scoring | Dedicated control-host directory with [operator-supplied package locks, data and manifests](../nightshift/lab/hostkit/README.md#inputs-you-must-supply). Its contents go to the rental. |
| `LAB_GPU_PROVIDER` | `thunder` | Selects `thunder` (using env var named in `lab.json` `secret_env.thunder_api_key`) or `vast`. Any other value raises `ContractError`. |
| `LAB_VAST_OFFER_ID` | Unset (required for `vast`) | Frozen positive integer Vast offer ID, scoped to one 80 GB A100. Missing or invalid values raise `ContractError`. |
| `LAB_VAST_TOKEN_ENV` | `LAB_VAST_TOKEN` | Name of the environment variable holding the Vast API token when `LAB_GPU_PROVIDER=vast`. |
| `LAB_PROPOSER` | `api` | Selects `api` (`MetaChatClient` billed via `secret_env.meta_api_key`) or `muse_cli` (`MuseCliProposer` via `muse exec` subscription login with an allowlisted child environment blocking all `*_API_KEY` variables). |
| `LAB_PROPOSER_EFFORT` | `high` | Reasoning effort for `MuseCliProposer` and the outer critic. |
| `LAB_OUTER_CHALLENGE` | `on` | Active when `LAB_PROPOSER=muse_cli` unless set to `off`. Runs the deterministic rendered-config checker, one critic call and at most one revision before pack commit. |
| `NIGHTSHIFT_LAB_GENERATOR` | `inspect` | Selects `inspect` (`InspectGenerator`, requiring `inspect-ai`) or `http` (`HttpGenerator`, explicitly recorded in the score record). |
| `NIGHTSHIFT_LAB_GEN_WORKERS` | `128` | Concurrent worker count for `InspectGenerator`. |
| `NLTK_DATA` | Unset | Provide `punkt`, `punkt_tab`, `stopwords` and `averaged_perceptron_tagger_eng` for IFEvalG and IFBench. Check their presence with `scripts/lab_setup_verifiers.sh --verify-only --nltk-data "$NLTK_DATA" <third_party_dir>`. |
| `LAB_DEBUG` | Unset | When non-empty, `nightshift.lab` re-raises unexpected exceptions with full tracebacks and skips the code `3` exit handler. |
| `GLIMMER_CONTROL`, `GLIMMER_TOKEN_FILE`, `GLIMMER_MUSE_CMD` | Unset (`muse` for `GLIMMER_MUSE_CMD`) | Control API loopback URL and trial token file path used inside researcher trials by `glimmer` and the CORAL dev grader, plus optional `muse` binary override for `glimmer_muse_runtime.py`. |
| `IFEVALG_PATH`, `REWARDS_PY`, `LAB_OPT`, `LAB_WORK`, `LAB_MODELS`, `GLIMMER_BASE`, `GLIMMER_OUT`, `GLIMMER_DATA_DIR`, `GLIMMER_CONFIG_TEMPLATE` | Hostkit defaults under `/opt/lab`, `/work`, `/models` | Remote GPU job paths set by `RemoteLayout` (`LAB_RENTAL_HOME`) and `hostkit/lib/env.sh`. |
| `IFBENCH_URL`, `OPEN_INSTRUCT_URL` | Upstream pinned URLs | Optional mirror or local clone overrides for `scripts/lab_setup_verifiers.sh`. |
| `HF_TOKEN` | Unset | Optional download token passed only to `hostkit/bootstrap.sh` for base-weight staging and stripped from all other hostkit scripts and researcher recipes. |

### Structured configuration files

- **`nightshift.toml`** (passed via `--config` to `run`, `resume` or `audit`, declared in `nightshift/models/config.py`). Permits only `[models.default]` and `[roles.<role>]` for the eight roles `supervisor`, `designer`, `implementer`, `reviewer`, `reviewer_hard`, `reflector`, `judge` and `auditor_final`. Allowed keys are `base_url`, `model`, `api_key_env`, `reasoning_effort` (`none`, `minimal`, `low`, `medium`, `high`, `xhigh`, `max`), `fallback_model`, `completion_cap_ceiling`, `api` (`chat` or `responses`) and `allow_partner_responses` (boolean). `reviewer_hard` and `auditor_final` default to `muse-wonder-1.0` with fallback `muse-spark-1.3` at `xhigh`, while setting `model` or `base_url` in `[models.default]` moves them off Wonder unless overridden explicitly. `reasoning_effort = "max"` is restricted to `muse-wonder-*` and non-contributor `muse-spark-1.3`. Setting a custom `api_key_env` disables fallback to `META_API_KEY`. See [`META_API_NOTES.md`](META_API_NOTES.md) for protocol caveats.
- **`task.toml`** (validated by `nightshift/task.py`). Defines `name`, `description`, `brief` (must not mention `seed`, `seeds` or `sealed`), `objective` (`minimize` or `maximize`), `primary_metric`, optional `train_metric`, `[workspace]` (`editable`, `scratch`), `[run]` (`cmd`, `timeout_sec`, `max_output_bytes`, `requires`) and `[grade]` (`cmd` with `{workspace}`, `{seed}`, `{task_dir}` and `{split}` when sealed, `timeout_sec`, at least 3 unique `seeds`, at least 3 disjoint `replication_seeds`, positive `noise_margin` when sealed, `sigma_floor`, `sealed`, `requires`, `stall_sec`). Default `BudgetLimits` in `nightshift/types.py` are `max_experiments = 16`, `max_wall_sec = 1800`, `max_llm_usd = 5.0`, `max_parallel = 3`, `max_supervisor_turns = 40`, `max_replications = 6`, `max_repairs = 2` and `stall_after = 3`. Creating a `HALT` file inside `<run_dir>` stops an active run cleanly.
- **`<lab_root>/lab.json`** (strict `LabConfig` schema v1 in `nightshift/lab/contracts.py`). Requires `lab_id`, `control_host`, `researcher_host`, `researcher_user`, `base`, `shape`, `pins` (`coral_commit`, `opencode_version`, `ifbench_commit`, `open_instruct_commit`), `secret_env` (`meta_api_key` and `thunder_api_key`, holding environment variable names only), `upstream_base_url`, `lab_budget_usd` and `affordable_trials`. Frozen artifacts (`frozen/assignments.json`, `frozen/budget.json`, `frozen/rule.json`, `frozen/final_analysis.json`) are written once with mode `0444` and re-hashed against the ledger on every load.

## Exit codes

### General harness (`nightshift` and `python3 -m nightshift`)

| Code | Meaning |
| --- | --- |
| `0` | Success (including `BrokenPipeError`). Run finished without open `block` findings, error stops or an exhausted budget lacking an incumbent. |
| `1` | Operational failure or failed check. Returned for open `block` findings, `unresolved_defects`, `reason = error` (including refused API keys `401`, `402`, `403`), budget exhausted without beating baseline, corrupt or locked ledger, `verify` mismatch or empty ledger, `report` on a broken hash chain, `audit` leaving open `block` findings, `doctor --live` required probe failure, `tasks` failure, `demo --control` non-zero findings or `serve --replay` refusal. |
| `2` | Usage or configuration error. Returned for bad CLI flags, invalid `NIGHTSHIFT_ISOLATION`, missing run directory or task, missing bundled tasks, disallowed flag combinations (`--plant`, `--context` or `--implementer muse_code` with `--backend scripted`), missing API key for `meta`, invalid `nightshift.toml`, existing `--run-dir` on `run`, mismatched `--context` on `resume`, invalid context file or bad bind address. |
| `130` | Interrupted by `KeyboardInterrupt` (Ctrl-C). On `run` and `resume`, the ledger closes as halted and cannot be resumed. |
| `137` | Process exited via `os._exit(137)` during internal crash simulation (`demo --with-crash`), leaving an unclosed ledger to test `resume`. |

### Two-loop lab (`python3 -m nightshift.lab`)

| Code | Meaning |
| --- | --- |
| `0` | Command succeeded or `--help` printed. |
| `1` | Refused by a `LabError` (contract, ledger, ordering rule, missing gate, score guard, budget cap, GPU provider or rental refusal, scorer, trainer, runtime or invalid proposal) or `verify` / `verify-isolation` reported a failed check. |
| `2` | Usage error (`UsageError`, invalid arguments, malformed `--plan`, missing `rentals` flags, `report --out` escaping `reports/`, missing `--final-request` on post-search `score` or mismatched `lab_root`). |
| `3` | Unexpected unhandled exception (prints a one-line message to stderr unless `LAB_DEBUG` is set). |

### Companion module CLIs

| Tool | Exit codes |
| --- | --- |
| `nightshift.lab.gpu_watchdog` | `0` ok or rental absent, `1` canary or reap failure, `2` usage error or watchdog start refusal (unknown session, epoch past cap, duplicate PID lock), `3` provider setup error. |
| `nightshift.lab.researcher_tool` (`glimmer`) | `0` ok, `1` refused or non-`ok` terminal job, `2` usage error, `3` control API unreachable, `4` `wait` timed out. |
| `nightshift/lab/assets/lint_pack.py` | `0` ok, `2` strict YAML or I/O error, `3` CORAL schema rejection, `64` bad invocation. |

## Cost boundaries and live preconditions

- **General harness budgets.** `BudgetGate` enforces `max_experiments`, `max_llm_usd`, `max_wall_sec`, `max_parallel`, `max_supervisor_turns` and `max_replications` before actions start. Streamed API calls request `stream_options.include_usage`. When a server omits usage, the client falls back to a visible-text estimate that excludes hidden reasoning tokens. Models absent from `nightshift/models/pricing.py` are priced at the `muse-spark-1.3` rate. Under `--implementer muse_code`, spend relies on `run.usage` reported by `muse exec`, and if absent only the wall timeout (`600 s`) and `--max-model-steps` (`20`) apply.
- **Lab budgets and GPU money rules.** Per-trial `BudgetSpec` enforces `researcher_tokens`, `gpu_minutes`, `dollars` (researcher inference plus GPU) and `wall_seconds`. The metering proxy (`coral_opencode`) reserves worst-case tokens and dollars before forwarding and leaves worst-case booked if usage is missing. Under `coral_muse`, researcher usage is unmetered and bounded only by the wall limit (`72` minutes default). `LabCap` (`lab_budget_usd`) caps researcher inference plus API proposer spend across all trials. Every GPU rental requires an explicit `rentals init --hard-stop-usd` ceiling, caps each lease at `105` minutes (`build_world`) and arms a detached `gpu_watchdog` before calling the provider.
- **External controls required.** Controller timeouts, crashes and local budget stops cannot guarantee cancellation at an external API or GPU provider. Set account-level spending caps and an independent kill path (including `gpu_watchdog reap` on a separate always-on host) before any live run.
- **Lab lifecycle order.** Live lab work must proceed in strict ledger order (`init`, `freeze-manifest`, `freeze-budget`, `commit-pack`, `rentals init`, `plan-spread`, planned `v0` trials, `spread`, `freeze-rule`, `record-gate`, `outer`, `close-search`, `freeze-final-analysis`, `final`, `reveal`). Skipping or repeating steps is refused with exit `1`.

## Unsafe contexts

- **Never run untrusted task code or live experiments on a personal machine.** Run `demo`, `run`, `tasks` and live experiments in disposable Linux containers or dedicated hosts without host credentials.
- **Weakened sandbox isolation (`NIGHTSHIFT_ISOLATION=unshare-net` or `none`, and all non-Linux hosts).** Only `userns` masks `trusted/` and the ledger from untrusted task code. Under `unshare-net` and `none`, reads of `trusted/` labels or the ledger succeed silently. Under `none`, outbound network is open and detached daemons can survive cleanup. Running Nightshift as `root` (or with `CAP_SYS_PTRACE`) under `none` or non-PID `unshare-net` lets untrusted code read `MODEL_API_KEY` from `/proc/<pid>/environ` despite `harden_parent()`. Do not report runs under `unshare-net` or `none` as sealed-safe.
- **Unisolated task calibration.** `nightshift tasks` executes unmodified template scripts with `isolation="none"`. Validate third-party tasks only inside an isolated container.
- **Unauthenticated remote dashboard.** `nightshift serve --allow-remote` binds `0.0.0.0` (or the given `--host`) with no authentication and relaxed `Host` validation.
- **Broken-chain continuation.** `nightshift resume --accept-broken-chain` continues on a ledger whose hash chain failed verification.
- **Experimental Muse Code and Responses integrations.** `--implementer muse_code` was tested only against a fake binary, does not confine filesystem reads by absolute path outside the staged copy and cannot disable Muse's web-fetch tool through `--sandbox-network`. `LAB_RESEARCHER_RUNTIME=coral_muse` copies `<LAB_MUSE_HOME>/auth/auth.json` into the container and uses host networking, so it requires a dedicated, scoped login. `api = "responses"` (`MetaResponsesClient`) is untested against the live service, and requesting `store = false` cannot verify provider retention policies.
- **Root execution on default GPU rentals.** Researcher recipes run as root on default GPU rentals. Control-host fetches stream only exact regular filenames (`adapter_config.json`, `adapter_model.safetensors`, logs and data) without invoking `tar -x`, `scp` or `rsync` locally, and selection scoring always runs on a fresh rental.

## Common failure modes

- **Ledger locks, corruption and truncation.** Concurrent writers fail with `LedgerLocked` (exit `1`). Unparseable non-final lines raise `LedgerCorrupt` and are never auto-repaired. Broken hash chains fail `verify` and refuse `serve --replay` (`ReplayRefused`). Detecting whole-ledger truncation requires recording the printed head anchor externally and passing `verify --expect-head`, or pushing `anchors/master.anchors` in `nightshift.lab`.
- **Missing bundled tasks.** Non-editable wheel installations omit `tasks/` intentionally so pip bytecode never triggers `template_has_bytecode`. Set `NIGHTSHIFT_TASKS_DIR` or pass `--task PATH`.
- **Protected-surface and contamination stops.** Edits outside `editable` or `scratch`, stray `*.pyc` files in `trusted/`, or stat changes to `trusted/` trigger `I03` (`ProtectedPathViolation`, see [`INVARIANTS.md`](INVARIANTS.md)). Overlapping concurrent lanes that see a `trusted/` stat change are retried solo as `infra_error` before attributing tampering. In `nightshift.lab`, training data n-gram overlap marks a trial `contaminated`. As recorded in [`experiment.md`](experiment.md), the contamination scanner learns template boilerplate from evolution splits only, which caused false hits on held-out `copy`-family prompts.
- **API, model and proposer faults.** HTTP `401`, `402` and `403` stop a general run with `missing_authority` and exit `1`. HTTP `429`, `500`, `502` and `503` retry with backoff, `504` retries once as a stream and a `404` `model_not_found` on a primary model makes its `fallback_model` sticky. In `nightshift.lab`, `CoralMuseRuntime` fails a trial on `ResearcherModelMismatch`, `MuseCliProposer` stops cleanly on `MuseAllowanceExhausted` or `MuseAuthMissing` and hard findings from `outer_challenge` refuse a candidate before spending GPU time.
- **Unsettled rentals, watchdogs and interrupted trials.** An unsettled rental (`creating` or `uuid_unknown`, including after `CreateAmbiguous`) blocks every new rental until resolved. `ProviderUnavailable` is never treated as instance absence. Under Thunder, deletion by list index (`delete_by="index"`) is locked on one host only, so concurrent deletion from a second host can race positions. An interrupted lab trial blocks `outer`, `close-search` and `final --resume` until closed with `abort-trial`. `ScoreGuard` allows at most one retry after a `lab.score_failed` event with `result_revealed` set to `false`. A failed git push of `anchors/master.anchors` warns on stderr without undoing the recorded milestone and can be retried with `anchor --push`.
