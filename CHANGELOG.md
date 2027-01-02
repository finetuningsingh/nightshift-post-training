# Changelog

This file lists notable changes, newest first. It follows [Keep a Changelog 1.1.0](https://keepachangelog.com/en/1.1.0/), and versions follow [Semantic Versioning 2.0.0](https://semver.org/spec/v2.0.0.html). [The release guide](docs/releasing.md) says what a `0.x` version promises.

## [Unreleased]

Version 0.1.0 is in preparation. Nothing has been released yet.

### Added

- The Nightshift task runner, with a hash-chained ledger, sealed replication, an auditor and a read-only dashboard.
- The research lab under `nightshift/lab`, with the inner and outer loops, budgets, GPU rental controls and scoring. Live integrations are experimental.
- Fixes made during and after the historical studies. They include a check that the served researcher model matches the requested one, a bounded review of outer-loop proposals, and a record of the training steps and examples used.
- Aggregate counts from both studies, and `scripts/replay_results.py` to recalculate the scores and differences.
- An offline simulation of the two loops in `examples/two_loops.py`.
- An isolated test command, `scripts/check.sh`.

### Changed

- Removed the GitHub Actions workflow. Run the checks locally with `bash scripts/check.sh`.
- `LAB_MUSE_HOME` is required when `LAB_RESEARCHER_RUNTIME=coral_muse`. It has no default.
- Paths on a rented GPU default to `/opt/lab`, `/work` and `/models`. `LAB_RENTAL_HOME` moves them for a machine without root access.

### Fixed

- When a run restarts during an implementation or repair, replaying the same claim keeps its original ID. The auditor can still see changed claims and claims from later repairs.
- When the trial budget runs out at the rental cap, the trainer now records budget exhaustion even if the metering thread has yet to book the final minute.

### Security

- The control API filters registered secrets and recognizable bearer tokens from trainer errors and job status messages. The trainer also filters the log excerpts it receives from the rental before saving or shortening them.
- The lab metering proxy requires HTTPS for remote model calls. Local simulators can still use HTTP.
- Provider and researcher fixtures are synthetic.
- Scoring an existing endpoint keeps the scoring checks and skips the inputs for a new rental. The model server refuses unlisted checkpoint files.
- The Vast adapter requests a digest-pinned image. Rental setup preserves parent directory permissions.
- GPU training and scoring require operator-supplied locks and hashes. The offline tests use synthetic inputs.
- The CORAL installer for Muse uses a local image and existing dependencies. Verifier setup checks local NLTK resources without downloading them.
