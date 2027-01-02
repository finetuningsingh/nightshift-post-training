---
type: guide
title: Releasing
description: Version promises and the steps for preparing, publishing, checking and withdrawing a release.
timestamp: 2027-01-01T23:58:42Z
---

# Releasing

No version has been released yet. These are the steps for the first release and later ones. The maintainer does them by hand. There is no publishing workflow and no package on PyPI.

## Version numbers

Nightshift uses `0.x.y`.

- A patch release, such as `0.1.1`, fixes problems. Check compatibility with documented commands, options, exit codes, task formats and existing ledgers before designating a change as a patch.
- A minor release, such as `0.2.0`, may change any of these. The changelog describes the change and what to do about it.
- Where possible, a removal is announced under "Deprecated" one release before it happens.
- The live integrations and everything under `nightshift/lab` are experimental and may change in any release.

Only the latest release is supported.

## Before you start

1. Turn on [immutable releases](https://docs.github.com/en/code-security/supply-chain-security/understanding-your-software-supply-chain/immutable-releases) in the repository settings. The setting applies only to releases published after it is turned on.
2. Check that no open security advisory or dependency alert of medium severity or higher affects the release. Nothing publicly known should stay open for more than 60 days.
3. Read [the security model](security.md), [NOTICE](../NOTICE) and the README against the code. Remove any claim without a test or a recorded result behind it.

## Prepare

1. Start from a clean checkout of `main`.
2. Set the version in `pyproject.toml`. Move the "Unreleased" entries in [CHANGELOG.md](../CHANGELOG.md) under the version and today's date. List breaking changes and security fixes.
3. After merging, run [the local checks](development.md#choose-what-to-run) with `bash scripts/check.sh` on the merged commit. Release that exact commit only if the checks pass.
4. Confirm that the version in `pyproject.toml`, the changelog heading and the planned tag `vX.Y.Z` agree.

## Build

Build from a fresh clone of that commit, in a container with no credentials. Use the tools pinned in `docker/ci`.

```sh
python -m build --wheel --sdist --no-isolation
```

Then check the finished files.

1. Open the wheel and the source archive. Both must contain `LICENSE`, `NOTICE` and the Apache 2.0 text. Neither may contain run output, credentials or ignored files.
2. Install the wheel in a clean container without network access. Run `nightshift --help`, then run the demo with `--task` pointing at a task from the source archive. The wheel leaves out the bundled tasks on purpose.
3. Run `python3 scripts/replay_results.py` from the unpacked source archive.
4. Create a software bill of materials in SPDX or CycloneDX format from the finished wheel, and name it after the wheel.
5. Create the checksums from inside `dist`.

```sh
sha256sum -- * > SHA256SUMS
```

## Publish

1. Create the tag on the tested commit.
2. Create a draft GitHub release for the tag. Attach the wheel, the source archive, the bill of materials and `SHA256SUMS`.
3. Copy the changelog entry into the notes. State what was tested, on which Python versions, and that live integrations were not part of the release checks.
4. Download the draft files to another machine and verify them as described below.
5. Publish the draft, and confirm that GitHub marks the release as immutable.

Files built by hand carry no signed build provenance. Before promising provenance, add a release workflow that builds from the tag, uses short-lived credentials in a protected environment and creates GitHub attestations.

## Verify a download

Put the files and `SHA256SUMS` in one directory.

```sh
sha256sum --check SHA256SUMS
```

This detects a damaged or mismatched file. It does not prove who built it, because the checksums come from the same page as the files.

## Withdraw or roll back

Never replace a file or move a tag. If a release is broken, mark it in its notes, tell users which version to go back to, and publish a new patch version. Before someone goes back a version, they should copy their run directories, since an older version may not read a newer ledger.

For a vulnerability, prepare the fix in a private advisory, release it, then publish the advisory with the affected and fixed versions filled in. Link it from the changelog.
