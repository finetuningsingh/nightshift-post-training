---
type: reference
title: What the offline build downloads
description: Sources of the pinned test environment and the boundary between build dependencies and optional live integrations.
timestamp: 2027-01-01T18:12:24Z
---

# What the offline build downloads

The arithmetic replay uses only Python's standard library. The controller example also uses Git and loopback sockets. The full test suite builds a Linux container with internet access for dependency installation, then runs with networking disabled. The [Python](../docker/ci/Dockerfile) and [browser](../docker/browser/Dockerfile) builds receive only their container recipes and dependency manifests. The source is mounted later, read-only.

## Build inputs

| Input | Purpose | Where the revision is fixed |
| --- | --- | --- |
| GitHub `actions/checkout` | Check out the commit on GitHub-hosted Ubuntu runners | Full commit in [ci.yml](../.github/workflows/ci.yml). The hosted OS and Docker service can change |
| Docker Hub `python:3.11-bookworm`, `3.12-bookworm`, `3.13-bookworm` | CPython, pip, Git, SSH client, Bash and OS tools | Image digests in the Dockerfile |
| Docker Hub `node:24-bookworm-slim` | Node executable for the dashboard syntax checks | Image digest in the Dockerfile |
| Docker Hub `koalaman/shellcheck`, `mvdan/shfmt`, `rhysd/actionlint` | Shell and workflow checks | Image digests in the Dockerfile |
| Microsoft Artifact Registry `playwright:v1.66.1-noble` | Preinstalled browsers and system libraries. The dashboard tests use Chromium | Image digest in the [browser Dockerfile](../docker/browser/Dockerfile) |
| npm `playwright` and `playwright-core` | Browser automation through Node 24. Installation uses `npm ci --ignore-scripts` | Exact versions and SHA-512 integrity values in [package-lock.json](../docker/browser/package-lock.json) |
| PyPI wheels | Python tooling, with NumPy in half of the test matrix | Per-file SHA-256 hashes in the locks below |

The Python tools are Ruff, mypy, PyYAML, build, setuptools, packaging and wheel. Their dependencies include ast-serialize, librt, mypy-extensions, pathspec, pyproject-hooks and typing-extensions. The lockfiles list exact versions and the allowed archive hashes for each package. pip accepts binary wheels only, checks the hashes and refuses unpinned dependencies. The distribution build uses the installed environment with build isolation off.

| Python | Tools | Optional task dependency |
| --- | --- | --- |
| 3.11 | [tools](../docker/ci/tools-3.11.lock) | [NumPy](../docker/ci/numpy-3.11.lock) |
| 3.12 | [tools](../docker/ci/tools-3.12.lock) | [NumPy](../docker/ci/numpy-3.12.lock) |
| 3.13 | [tools](../docker/ci/tools-3.13.lock) | [NumPy](../docker/ci/numpy-3.13.lock) |

## Optional live integrations

The offline build does not install model clients, GPU drivers, weights, datasets, CORAL, Muse or external evaluation suites. The historical adapters are available for inspection. Their environment is outside the reproducibility claim for the offline build.

- [The Vast adapter](../nightshift/lab/gpu_vast.py) requests the Linux amd64 [PyTorch image](https://hub.docker.com/r/pytorch/pytorch/tags?name=2.5.1-cuda12.4-cudnn9-devel) by SHA-256 digest. The [researcher image](../nightshift/lab/assets/researcher_container/Dockerfile) uses the same Python 3.12 base as CI. Operators still have to trust the provider's host, preinstalled tools and runtime. We have not tested digest support on a live rental.
- [The package manifest](../pyproject.toml) lists optional Python clients.
- [Verifier pins](../scripts/lab_pins.json) record revisions and file hashes for IFBench and the IFEvalG subtree of Open Instruct. [The setup script](../scripts/lab_setup_verifiers.sh) checks the files without importing them. It can check local NLTK resource names. Pin the data and dependencies separately.
- The [CORAL installer](../nightshift/lab/runtime_coral_cli.py) and [grader entry point](../nightshift/lab/assets/coral_grader/ENTRYPOINT.json) install local sources with `uv pip install --offline --no-deps --no-build-isolation`. The operator supplies a verified image, tools, source and dependencies.
- [GPU input requirements](../nightshift/lab/hostkit/README.md#inputs-you-must-supply) describe four operator-supplied locks, local data and weight hashes. The [control host](../nightshift/lab/gpu_inputs.py) validates the inputs. The [rental bootstrap](../nightshift/lab/hostkit/bootstrap.sh) rechecks them and installs wheels by hash. These inputs are machine-specific and are outside the repository. An unchanged file can still be unsafe or incompatible.
- [NOTICE](../NOTICE) distinguishes adapted material from external tools. See the [live operating limits](RUNNING_LIVE.md) before handling credentials, private examples or paid resources.
