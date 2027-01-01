---
type: explanation
title: Security model
description: Who and what Nightshift trusts, how each boundary is enforced, where data goes and what remains exposed.
timestamp: 2027-01-01T20:47:00Z
---

# Security model

Nightshift runs code that a language model may have written. Its controls limit mistakes and make tampering visible. They do not replace a container or virtual machine, so run untrusted work in a disposable one that holds no credentials.

To report a vulnerability, follow the [security policy](../SECURITY.md).

## What leaves your machine

| Activity | Network use | Who receives data |
| --- | --- | --- |
| Cloning the source or fetching changes | HTTPS or SSH to GitHub | GitHub receives repository requests and any account identity you use to authenticate |
| Pull requests and hosted checks | GitHub-hosted runners | GitHub stores the submitted files and workflow logs. The workflow requests read-only repository contents and supplies no provider credentials |
| `scripts/replay_results.py` | None | Nobody |
| Scripted demo and `examples/two_loops.py` | Loopback in the two-loop example | Nobody |
| `bash scripts/check.sh` | Image build only | Docker Hub, Microsoft Artifact Registry, PyPI and npm see the download requests. Tests run with no network. |
| `--backend meta`, `doctor --live` or `audit --judge meta` | HTTPS to the configured model API, `https://api.meta.ai/v1` by default | The model provider receives prompts, the code and run output quoted in them, and any files passed with `--context` |
| `--implementer muse_code` | Muse Code connects with your key | Meta receives the workspace content the agent reads |
| Lab researchers through CORAL | Muse Code or the metered API route, plus general internet access in the Muse container | Meta receives researcher prompts, notes and code. Web access depends on the pack and runtime settings. |
| Lab outer loop | Model API or Muse Code | Meta receives the redacted research history and the current pack |
| Lab training and scoring | Provider API and SSH | Thunder Compute or Vast.ai receives the rental request and a public SSH key. The rented machine holds the recipe, training data, adapter and model. Scoring prompts also reach it. |
| Verifier setup | GitHub or the selected mirrors unless `--verify-only` is set | Git hosts receive clone requests. The script does not fetch NLTK data or Python dependencies. |
| Rental setup | Package and Python distribution hosts and Hugging Face | The rental receives the full GPU input directory. Download hosts see requests and Hugging Face also receives `HF_TOKEN` if set. |

In an isolated Linux check with only the loopback interface, the arithmetic replay, scripted demo with `--no-serve` and ledger verification produced no network traffic. The two-loop example used loopback. This check covered the offline commands only.

Nightshift has no usage reporting. Third-party tools may have their own, and their terms and settings apply. A provider decides what it logs and for how long. The `store=false` setting in the Responses client is a request to the provider.

## Who is trusted

| Party | Trusted with | Not trusted with |
| --- | --- | --- |
| Operator and control host | Keys, private data, budgets, ledgers and the decision rule | |
| Task author | Running a grader and data generator as your user | |
| Experiment code | Its own workspace | Labels, grader, ledger, network and keys |
| Implementer, reviewer and supervisor models | Proposing text and edits | Spending authority, sealed scores and the final verdict |
| CORAL researcher | One trial token and public training and development data | Model API key, GPU provider key, selection data and other trials |
| Rented GPU | Recipe, public data, model and the prompts being scored | Ground truth for private splits, control-host files and provider keys |
| Dashboard reader | Everything the dashboard shows | Changing a run |

Anyone with your user account, root or `CAP_SYS_PTRACE` on the control host can read what the operator can read. Nightshift does not defend against them.

## Local experiments

Each experiment runs in a copy of the task template. Nightshift starts it with a small, explicit environment, applies resource limits, and kills its processes afterwards. It then hashes the workspace and trusted files. [`nightshift/sandbox.py`](../nightshift/sandbox.py) documents the details.

Nightshift probes the machine and uses the strongest mode that works. `NIGHTSHIFT_ISOLATION` can only lower it. Every run records the mode that was applied.

| Experiment code tries to | `userns` | `unshare-net` | `none` |
| --- | --- | --- | --- |
| Read labels, the grader or the ledger | Blocked | Possible and not detected | Possible and not detected |
| Change trusted files | Blocked | Detected afterwards | Detected afterwards |
| Use the network | Blocked | Blocked | Possible and not detected |
| Write elsewhere as your user | Possible and not detected | Possible and not detected | Possible and not detected |
| Leave a process running | Killed | Depends on the available namespace | Usually found and killed, but it can escape |

Two limits deserve attention.

- Under `none`, and sometimes under `unshare-net`, a run started as root can expose the API key to experiment code. Run Nightshift as an ordinary user.
- Change detection compares file metadata and hashes. A file created and deleted within one kernel clock tick can go unnoticed in the modes that rely on detection.

The task's grader is trusted code. It gets a clean environment and resource limits, and it runs outside the experiment's namespaces. Read a task before you run it.

Containers often block user namespaces. The project's own test container reports `none`, and the container supplies the isolation there.

## Model output

Model replies, diffs and run output are marked as data when they are placed in a prompt, and the auditor looks for agents that follow instructions found there. Prompt injection can still influence a model. For that reason, code enforces budgets, protected paths, replication and the finish gate.

The Muse Code worker asks Muse Code to restrict shell network access and copies back only permitted files. It cannot limit what Muse Code reads. This worker has been tested only against a fake executable.

## Keys and logs

- The runner reads model keys from the environment and sends them in an `Authorization` header. The Chat and Responses clients require HTTPS except on loopback, and they refuse redirects.
- The [filter](../nightshift/secrets.py) replaces registered values and recognizable bearer tokens before writing to the ledger or engine logs. The trainer and control API also filter job errors before shortening them for researchers. Values shorter than eight characters, encoded credentials and values split before the excerpt is filtered can escape detection.
- The metering proxy keeps the model key on the control host and gives the researcher a token for one trial. It requires HTTPS to reach a remote model. Plain HTTP is allowed only for `localhost`, `127.0.0.1` and `::1`.
- A Hugging Face download token is passed only to the setup script on a rental. The training recipe does not receive it.

Keep keys out of the repository. `.env` is ignored by Git, and Nightshift does not load it.

## Dashboard

The dashboard accepts only GET and HEAD, serves a fixed list of routes and checks the `Host` and `Origin` headers. It binds to loopback by default. It has no login. `--allow-remote` exposes task details, change summaries and results to anyone who can reach the port, so prefer an SSH tunnel.

## Ledger

Each event includes the hash of the previous one. `nightshift verify` finds edits, reordering and removal from the middle. It cannot detect a truncated or fully rewritten ledger by itself. Store the printed head anchor somewhere else and pass it to `--expect-head`.

If an implementation or repair stops after recording a claim, a restart can replay it. The runner matches the claim type and filtered text within that interrupted call and reuses each matching ID once. The ledger keeps the original claim even if the researcher changes or omits it on restart. A later repair gets its own records.

## Research lab

These integrations are experimental. The release checks exercise them with fakes and contact no live service.

**CORAL setup.** The Muse install helper requires a local image, runs the install container with `--network none` and refuses to pull an image. Both setup and the researcher container set `UV_OFFLINE=1` and `UV_PYTHON_DOWNLOADS=never`. The Muse child process inherits both variables. These settings constrain uv. They cannot keep other programs offline.

**CORAL researchers.** The Muse runtime uses a container with no added capabilities and no home directory. The agent runs without approval prompts or Muse's own sandbox, so the container is the boundary. It uses the host's network by default and can reach services on that host's loopback interface. It also holds a copy of one Muse login, which the agent could use or send elsewhere. Use a dedicated host and a login you can revoke. The older OpenCode runtime does not add a container.

**Rented GPUs.** Use a dedicated [GPU input directory](../nightshift/lab/hostkit/README.md#inputs-you-must-supply) with no private data or credentials. Verify the source of each file before pinning its hash. Check the host image and installed tools separately. The Vast adapter requests a digest, but we cannot attest to what the provider runs. A recipe runs with the login user's full access on the rental, which may be root. Treat everything that comes back as untrusted. The control host checks archive entries and sizes, writes fetched files itself and refuses links. SSH accepts the host key on first use, so an attacker in the network path of that first connection could impersonate the rental.

**Spending.** The rental ledger reserves the worst-case cost before it asks for a machine. A separate watchdog deletes the rental at its deadline. Both depend on the control host and the provider API. Set a limit at the provider, arrange a second way to stop rentals from another machine, and check the provider's console afterwards.

**Private evaluation data.** Selection and final evaluation rows stay on the control host, apart from the prompts sent to the model being scored. Inspect logs of those splits contain prompts and answers. The context for the outer loop is checked for known private values before it is sent, and this check cannot recognize a paraphrase.

## Stored data

A task run keeps its ledger, diffs, logs, memory and reports in its run directory until you delete it. Lab directories also contain training data, adapters, evaluation logs and rental records. Nothing expires automatically. The Muse runtime deletes its copied login when a trial closes normally. After a crash, check the trial directory on the research host and remove the copy.

Ledgers and logs can contain prompts and generated code. Review them before sharing.
