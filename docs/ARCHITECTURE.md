---
type: architecture
title: Nightshift architecture
description: How the controller separates research, training, scoring and decisions in the two-loop experiment.
timestamp: 2027-01-01T17:25:00Z
---

# What can improve itself?

Nightshift gives the outer agent one thing to change, the **researcher pack**. This is a versioned directory with instructions, a starting recipe and tools for a team of researchers. The controller keeps the student checkpoint, budgets, verifier and decision rule outside that directory. A researcher can try a better way to teach the same student. It cannot award itself a better score through the submission API.

```text
                     proposals, critiques, edits
              ┌────────────────────────────────────┐
              ▼                                    │
       researcher pack                      outer reviser
              │                                    ▲
              │ versioned checkout                 │ public notes and
              ▼                                    │ decision outcomes
       CORAL researchers ──recipe──► controller ────┘
              ▲                      │        ▲
              │ dev feedback         │ job    │ adapter
              └──────────────────────┤        │
                                     ▼        │
                                 fresh student
                                     │
                               private scoring
                                     │
                            decision and ledger
```

The [experiment report](experiment.md) says how far the trials got. In particular, the full confirmation and held-out protocol described here did not finish in either historical study.

## One trial

1. [The trial runner](../nightshift/lab/trial.py) checks the frozen inputs, pack version and budget. Researchers get a clean checkout for each trial. Starting from the same model prevents the previous trial's trained weights from carrying an advantage into the next one.
2. [The CORAL runtime](../nightshift/lab/runtime_coral_cli.py) coordinates researchers in separate workspaces. They share public notes and development results. The [control API](../nightshift/lab/control_api.py) accepts a recipe and lets the team check the budget, job status and development score.
3. In the [starter recipe](../nightshift/lab/assets/pack_muse_v0/seed/recipe/), the student generates answers. A verifier checks each constraint. Only approved answers become targets for supervised fine-tuning. QLoRA updates a small adapter while keeping the underlying model fixed. A change in the number of verified answers can change the number of optimizer steps.
4. [The trainer](../nightshift/lab/trainer.py) retrieves and validates the adapter. The controller checks the submitted ID against the trial's own jobs and uses its own development scores to select an eligible attempt. The [overlap scanner](../nightshift/lab/contamination.py) can stop an evaluation if training data resembles protected examples. It can also flag legitimate boilerplate.
5. [The score service](../nightshift/lab/scorer.py) enforces which split can be used and [the scoring session](../nightshift/lab/score_session.py) manages model serving. A trial without a score has a failure status. Counting it as zero accuracy would mix up operational reliability with model quality.

## One outer round

[The pack store](../nightshift/lab/packs.py) versions proposals. A [critic and configuration check](../nightshift/lab/outer_challenge.py) can challenge a proposal before training. [The reviser context](../nightshift/lab/outer_context.py) is built from allowed fields. Earlier decisions are visible as outcomes. The exact selection scores and hidden examples stay inside the controller.

[The search controller](../nightshift/lab/outer_loop.py) screens candidates against the current version. The strongest positive screen can advance to confirmation using new trials on both sides. [The statistical rule](../nightshift/lab/stats.py) accounts for variation between training trials. A thousand prompts scored on a single adapter are still one training run.

The [lab ledger](../nightshift/lab/ledger.py) records the decision before the accepted pack advances. [Folding those events](../nightshift/lab/fold.py) reconstructs the current state after interruption. The controller can reconcile an interrupted update without treating an unfinished trial as a win. Its hash chain detects edits relative to a trusted copy. An operator who controls storage could replace an entire chain.

## What the reader can run

| Entry point | What it demonstrates | Where the numbers come from |
| --- | --- | --- |
| [Replay](../scripts/replay_results.py) | Recalculates both historical comparisons | [Published aggregate counts](../results/historical_studies.json) |
| [Two-loop example](../examples/two_loops.py) | Exercises screening, confirmation, reveal and verification through the lab CLI | [Scripted lab](../tests/support/lab_world.py) with simulated researchers and jobs |
| [Audit dashboard](../nightshift/dashboard/) | Shows how a separate general-purpose task runner checks experimental claims | Scripted attempts on a [synthetic curve-fitting task](../tasks/law-discovery/) |

The general-purpose [orchestrator](../nightshift/orchestrator.py) uses the event [ledger](../nightshift/ledger.py), [grader](../nightshift/grading.py) and [auditor](../nightshift/audit/). Its [null benchmark](NULL_BENCHMARK.md) studies false promotions under simulated noise. Those rates do not estimate the probability that a Glimmer revision succeeds.

For more detail, see the [lab protocol](harness-design.md), [command reference](commands.md) and [trust boundaries](security.md).
