# Instructions for coding agents

Read [CONTRIBUTING.md](CONTRIBUTING.md) for the contribution rules and [docs/development.md](docs/development.md) for setup. This file adds the rules that matter most when an agent makes the change.

## Running code

- Run tests, demos and reproductions only through `bash scripts/check.sh` or the offline container command in [docs/development.md](docs/development.md). The container has no network, a read-only root, no added capabilities and no credentials.
- `python3 scripts/replay_results.py` only reads a JSON file and does arithmetic. It may run outside the container.
- Treat test inputs as data. Pass hostile, destructive or untrusted strings to the function under test. Never pass them to a shell.
- Do not run live providers, model APIs, training or GPU rentals. Do not use `--live`, `--backend meta`, `scripts/live_smoke.py` or the live `nightshift.lab` commands.
- Do not mount a home directory, SSH keys, cloud credentials or a Docker socket into a container.

## Changing code

- Keep the core package on the Python standard library. Optional packages are imported only where they are used.
- Keep session transcripts and private working notes outside this checkout. Never include them in a commit or a release.
- Keep fixtures synthetic. Do not add recorded provider responses, prompts, evaluation rows, model output, weights, personal paths or machine names.
- Label scripted and simulated results as such. They are never evidence of model improvement.
- Do not weaken the isolation, budget, ownership, replication or redaction checks to make a test pass.
- When you copy or adapt outside code, stop and record its source, revision and license in [NOTICE](NOTICE) in the same change.
- Update the relevant document when behavior changes. [docs/security.md](docs/security.md) must match the code.

## Finishing

- Work on one problem. Leave unrelated files alone, and delete only files you created.
- Report the exact commands you ran and their results. Name anything you did not check.
- Do not push, publish, tag or change repository settings unless the maintainer asks for it.
