---
type: guide
title: Development
description: Set up a checkout, run all or part of the test suite offline and prepare a change.
timestamp: 2027-01-01T23:58:42Z
---

# Development

## Requirements

- Linux on x86-64
- CPython 3.12, the supported version. You can also run the checks on 3.11 and 3.13.
- Git
- Docker with BuildKit, for the full checks

The core package has no Python dependencies. NumPy is optional and used by the `spiral-classifier` task.

## First checks

Run the checks locally. GitHub Actions is disabled for this repository.

Read [what leaves your machine](security.md#what-leaves-your-machine) before cloning the repository or building a test image.

```sh
git clone https://github.com/finetuningsingh/nightshift-post-training.git
cd nightshift-post-training
python3 scripts/replay_results.py
bash scripts/check.sh
```

The replay does arithmetic on a JSON file. `check.sh` builds images with pinned tools and then runs the suite. The build downloads its base images and packages. The tests run with no network, a read-only root, no capabilities, an unprivileged user and limited CPU and memory.

`check.sh` copies the files that Git tracks, including your uncommitted edits to them. Run `git add` on a new file first, or the checks will not see it. The checkout’s Git metadata and untracked files stay outside the container. Keep credentials outside the repository. Any secret in a tracked file would be copied with it.

## Choose what to run

| Command | What it covers |
| --- | --- |
| `bash scripts/check.sh` | Python 3.12 with NumPy, the orchestrator integration tests and the Chromium dashboard checks |
| `bash scripts/check.sh browser` | Dashboard in Chromium, using a separate pinned Playwright image |
| `bash scripts/check.sh 3.13 without-numpy` | Another version, or the suite without NumPy. Versions are 3.11, 3.12 and 3.13. |
| `NIGHTSHIFT_INTEGRATION=1 bash scripts/check.sh` | Only the orchestrator tests |

For a focused check, pass the test module name after the image options. This uses the same container restrictions. Files created by the test disappear with the container.

```sh
bash scripts/check.sh 3.12 with-numpy tests.test_ledger_view
```

See [the build inputs](dependencies.md) for image and dependency pins.

Nightshift usually reports isolation mode `none` in this container, because Docker blocks the namespaces it would use. Tests that need a stronger mode skip themselves. If you change [`nightshift/sandbox.py`](../nightshift/sandbox.py), also test in a disposable virtual machine where `python3 -m nightshift doctor` reports `userns`, and say so in the pull request.

## Where things are

| Path | Contents |
| --- | --- |
| `nightshift/` | Task runner, sandbox, ledger, grading and command line |
| `nightshift/workflows/`, `nightshift/agents/`, `nightshift/audit/` | Experiment steps, model roles and auditor |
| `nightshift/models/` | Model API clients and the scripted backend |
| `nightshift/dashboard/` | Read-only web dashboard |
| `nightshift/lab/` | Research loops, budgets, scoring and GPU providers |
| `nightshift/lab/hostkit/`, `nightshift/lab/assets/` | Files sent to a rental or researcher host |
| `tasks/` | Bundled demo tasks |
| `tests/support/` | Fakes for models, researchers and GPUs |
| `results/` | Aggregate results of the historical studies |

The [architecture guide](ARCHITECTURE.md) explains how they fit together, and the [command reference](commands.md) lists the options.

## Recover a run

| What happened | What remains and what to do |
| --- | --- |
| You lost the connection | Files already written stay on the host. Check the process and provider before starting another run. Losing a connection does not stop billing. |
| The task process died | Keep a copy of the whole run directory and the task. Check the ledger with `nightshift verify RUN_DIR`. A writable reopen backs up and removes a torn final line. Investigate other damage before trying to resume. |
| You stopped the task with Ctrl-C | The runner records a halt. Finished and halted runs cannot resume. Start a separate run. |
| You cloned the source on another machine | Run directories, operator inputs and credentials are separate. A fresh checkout cannot reconstruct them. |

For a finished run, keep its printed head anchor separately. Check the unchanged copy with `nightshift verify RUN_DIR --expect-head ANCHOR`. Without a trusted anchor, a consistent but shortened ledger can look valid. For an interrupted task use the same code, task and backend with [`resume`](commands.md). The research lab has a [separate recovery process](harness-design.md#failure-and-recovery).

## Upgrade or remove a checkout

Keep the previous source revision and back up the run directories. Check the [changelog](../CHANGELOG.md) for compatibility, use a new checkout and run `bash scripts/check.sh`. Verify a copy of an old ledger before working with it. Keep the original intact if the format changes.

The source checks install no system service. To remove the checkout, first stop any processes, check active rentals at the provider and preserve the run files you need, including any under `runs/`. Remove only your checkout and any dedicated environment or test image you no longer use. Docker caches, operator data and provider resources have separate lifetimes.

## Write a test

Tests use `unittest`. Add yours to the `tests/test_*.py` module for that area. For a fix, run the new test against the old code and watch it fail, then run it again with the fix.

- Use the fakes in `tests/support` in place of a live service.
- Invent fixture data. Use reserved domains such as `worker.example` and documentation IP addresses.
- Write only to a temporary directory.
- Pass hostile strings to the function under test as Python values. Never build a shell command from them.

A passing test with a fake shows that our side follows the expected protocol. It says nothing about the live service.

## Change a dependency

The locks in `docker/ci` pin the test tools and NumPy by version and hash. Edit `tools.in` or `numpy.in`, regenerate every affected lock for all three Python versions with hashes, and run the checks on each. Base images are pinned by digest in the [Dockerfile](../docker/ci/Dockerfile). Explain in the pull request why the new version is needed.

Do not add a runtime dependency to the core package without opening an issue first.

## Documentation

Pages under `docs/` start with `type`, `title`, `description` and a `timestamp` with a timezone. Add a new page to [the index](index.md) and note it in [the documentation log](log.md). Index pages and the log have no frontmatter. Use relative links.
