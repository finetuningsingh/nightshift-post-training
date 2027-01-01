---
type: guide
title: Before a live run
description: Where the offline example ends and the operator's responsibilities begin.
timestamp: 2027-01-01T18:18:56Z
---

# Before a live run

Start with the [offline checks](../README.md). The demo uses scripted decisions and invented task data. It opens no model account and allocates no GPU. The historical scores are available offline as [aggregate data](../results/historical_studies.json).

## What a live experiment needs

1. Pick a separate, disposable execution environment for generated code. Keep the controller, credentials, grading service and private examples outside that environment. Use a dedicated account with limited permissions.
2. Review each provider's data terms, quota and costs. Set a spending cap outside the application as well as inside it, with an independent means of stopping any resources. A timeout in the controller does not guarantee cancellation at the provider.
3. Obtain licenses for your chosen weights, data and verifiers. Pin the exact versions you use. Keep training, development, selection and final evaluation data separate. Record the split before looking at any new scores.
4. Start from your own task and configuration. Confirm the model actually served, the training recipe executed, the evaluation policy and the stopping rule. Log infrastructure failures independently of model scores.
5. Check account-side usage and resource deletion after the run. Audit the event log before sharing a result.

The [lab CLI](../nightshift/lab/cli.py) limits a new rental to 105 minutes. The [rental manager](../nightshift/lab/gpu_rentals.py) refuses a higher initial cap. A larger trial budget does not override that limit. The November 5 [study](experiment.md) used extended rentals.

When selecting `LAB_RESEARCHER_RUNTIME=coral_muse`, set `LAB_MUSE_HOME` to an absolute directory on the research host for a dedicated, scoped login. This exposes that login to its runtime. If the GPU rental runs as a non-root user, give `LAB_RENTAL_HOME` a writable absolute path on the rental. The defaults use `/opt/lab`, `/work` and `/models`.

## Inputs to prepare before spending money

- **GPU setup.** Set `LAB_GPU_INPUTS` on the control host to a dedicated directory containing the [required locks and manifests](../nightshift/lab/hostkit/README.md#inputs-you-must-supply). It holds exact package versions and wheel hashes, a manifest of the base checkpoint at the selected revision, NLTK resources and a manifest of the inputs themselves. Prepare and test these on a machine you control. Never include credentials or unrelated files in this directory. The control host sends it to the rental.
- **Recipe requirements.** The [Muse recipe](../nightshift/lab/assets/pack_muse_v0/seed/recipe/config.yaml) requires `flash-attn==2.8.3`. Include a matching wheel and hash in `axolotl.txt`. The SDPA recipe in `pack_v0` can omit it, so passing the general input check alone does not establish that the Muse recipe will run.
- **Verifier setup.** [The setup script](../scripts/lab_setup_verifiers.sh) gets specific revisions of IFBench and IFEvalG and checks the files against [the pins](../scripts/lab_pins.json). Provision Python dependencies and NLTK data separately. `--verify-only` skips the clone. `--nltk-data DIR` checks for local resources. It does not verify their versions or hashes.
- **CORAL setup for Muse.** Prepare a local image and a disposable copy of the pinned CORAL sources in `$LAB_CORAL_HOME/src`. Create `$LAB_CORAL_HOME/.venv` through the same image with the locked dependencies and `hatchling` already installed. [`render_install_script`](../nightshift/lab/runtime_coral_cli.py) is a library helper. It returns shell script text for you to review before use on the research host. Running that script modifies the copy's build metadata and performs an offline editable install. Make the grader's dependencies, build tools and any required cache available offline too. Check the external CORAL version's grader environment before starting.

The November studies used an earlier setup. The current GPU scripts require operator-supplied pins, and the CORAL installer expects a prepared environment. We test the checks with local fixtures. We have not repeated the studies or verified this setup against a live provider.

See the [command reference](commands.md), [model protocols](META_API_NOTES.md) and [trust boundaries](security.md). Historical deployment scripts, accounts, private prompts and model files are outside this distribution.
