---
type: experiment
title: Did a better research procedure produce a better model?
description: Results from two November 2026 experiments, how training and scoring differed across trials, and a design for a stronger follow-up.
timestamp: 2027-01-01T19:43:00Z
---

# Did a better research procedure produce a better model?

We paused Nightshift because **neither revision gave us a consistent quality gain**. In the first study the revised team produced more scorable models, but its two measured scores fell below the one measured baseline. In the second study it lost by two prompts on one seed and won by two on the other. Both teams averaged **63%**.

## What we wanted to improve

We started Nightshift as a post-training experiment for the Meta hackathon. The question was whether an agent could improve the way a team of agents fine-tunes a language model. We continued testing after the event.

Our plan called for three models starting from the same weights. Comparing untrained Glimmer against a model trained by the original team would measure what fine-tuning added. Comparing the original and revised teams’ models would measure whether the outer loop helped. We wanted the second comparison to hold on an unseen assignment at the same budget. Neither study completed that final comparison.

Each trial started with the same Muse Glimmer 30B weights. Inside the trial, researchers collaborated through [CORAL](https://github.com/Human-Agent-Society/CORAL). They wrote code to sample answers from Glimmer, kept answers that passed every training constraint, and trained a QLoRA adapter on those examples. The hosted researchers did not supply the target answers.

Outside the trial, a reviser inspired by [WeCo's AIDE²](https://www.weco.ai/blog/first-evidence-of-recursive-self-improvement) could change the team's starting instructions, tools or recipe. We called this bundle a **pack**. The [controller](ARCHITECTURE.md) decided which submitted adapter to evaluate and kept the selection prompts private.

A prompt passed only if the response met **all** its constraints. We used a private selection set called E1 to explore revisions. We reserved a different assignment, H1, for testing transfer. Looking at E1 repeatedly makes it unsuitable as independent evidence of generalization.

## November 4, 2026 · Can the team finish in time?

Muse Spark 1.3 researchers had 72 GPU minutes and an 80-minute wall limit per trial. After two unsuccessful baseline trials, Muse Wonder Full proposed one change. It cut the default answer-generation window from 45 minutes to 12, leaving more time to train. The two revised scores below came from **the same proposal**.

| Pack and trial role | Researcher seed | Generation limit used | Verified rows | Optimizer steps | Passed on E1 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Original, fresh | 3 | 480 s | 89 | 160 | 165/300 (55%) |
| Revised, screen | 0 | 900 s | 168 | 84 | 156/300 (52%) |
| Revised, fresh | 1 | 450 s | 72 | 36 | 141/300 (47%) |

**Completion improved in this sample.** On E1, one of four original trials and both revised trials that ran produced scores. The other original trials timed out, lost their scoring connection or encountered a runtime failure. We canceled a third revised E1 trial before training. The initial screen counted two failed baseline trials as zero under its operational rule. Neither zero measured model accuracy.

**The scored models received different training.** Researchers rewrote the generation limits in all three successful trials. The original team's `max_steps=160` overrode its two-epoch setting, so that run made nearly seven passes through its training data. The revised runs each made two. The revised mean was 49.5%, or 47% using only the fresh trial. No seed produced a measured score in both arms. We cannot attribute the gap to the change in generation time.

For context, the untrained model passed 189/300 prompts (63%) on this evaluation, with 29 truncated responses. This is a separate baseline from the original research team's fine-tuned model.

**The transfer test never yielded a valid pair.** Confirmation stopped before the controller accepted a revision. We tried an exploratory H1 comparison anyway. Neither original trial produced a valid score. A scoring guard rejected development scoring too early, then an overlap check flagged shared boilerplate in legitimate training prompts. That same overlap issue led us to stop one revised H1 trial before scoring and leave the second unstarted. There is no held-out improvement or IFBench result to report.

## November 5, 2026 · Would broader training coverage help?

We ran a new experiment with Wonder Full as the researcher, reviser and independent critic in separate roles. The revised starting recipe raised default training-prompt coverage from 250 to 600. After a critique, it capped retained examples at 500 to keep the planned ceiling at 250 optimizer steps. Each trial had a budget of 180 GPU minutes.

We trained four adapters and scored each once, using the same decoding settings, scoring seed and **same 50 prompts** drawn from E1. The two rows reuse those prompts. They give us two pairs of training runs on 50 distinct questions.

| Researcher seed | Original | Revised | Difference | Optimizer steps, original / revised |
| --- | ---: | ---: | ---: | ---: |
| 4000 | 33/50 (66%) | 31/50 (62%) | −4 points | 250 / 193 |
| 4001 | 30/50 (60%) | 32/50 (64%) | +4 points | 174 / 80 |
| Mean | **63%** | **63%** | **0 points** | |

The teams agreed on most prompts. On seed 4000 the original alone passed four and the revision alone passed two. On seed 4001 the original alone passed one and the revision alone passed three. All four evaluations finished without a truncated answer or scoring error.

### Which runs needed help?

- **Seed 4000, original.** An older 72-minute researcher deadline expired before submission. We recovered the trained adapter and scored it separately. The trial still counts as `no_submission`.
- **Seed 4000, revised.** The team submitted an adapter, but both attempts to obtain scoring capacity failed. We scored the saved adapter separately. The original trial status remains `failed`. This trial and both later runs used a 240-minute researcher deadline.
- **Seed 4001.** Both runs finished through the normal controller under the same time allowance.

The tie describes all four recovered or completed models. Only the second pair finished without intervention. Two pairs, different update counts and a reused selection set leave substantial uncertainty. The tie does not establish that the two procedures are equivalent.

## How we would run it again

We still don't know whether an outer agent can improve the team's research process. Finishing more runs is useful, but it did not lead to higher scores here. Before spending more GPU time, we would implement and test two checks in the controller. One would compare the training that actually ran with the planned budget. The other would exercise the entire path from submitting an adapter to scoring it on a separate, synthetic assignment.

1. **Separate finishing from learning.** Track the rate of valid submissions, infrastructure failures and timeouts across every attempt. Report quality on scored adapters separately and preserve the original status of every recovered trial.
2. **Measure the change that actually ran.** Save the rendered training configuration and verify the effective batch size, update count, learning rate, wall time and compute budget before comparing arms. Include one experiment where only prompt coverage changes. Compare intermediate checkpoints at equal steps.
3. **Plan enough paired trials.** Estimate variability from a pilot, choose the smallest gain worth keeping, and use those to size a new study. Pair the seeds, alternate execution order and fix failure handling in advance. More prompts on one adapter cannot replace fresh training runs.
4. **Protect a final evaluation.** Test the scoring guard and overlap rules before any paid runs. Freeze the winning pack and baseline, then run fresh trials on unseen task families. Reveal scores only after all planned trials have recorded outcomes.

## Check the arithmetic

From a checkout, run `python3 scripts/replay_results.py`. Add `--json` to get the calculated summaries. The [counts and trial statuses](../results/historical_studies.json), [calculation](../scripts/replay_results.py) and [tests](../tests/test_replay_results.py) are public. The replay recalculates the comparisons. It cannot independently verify the underlying prompts, model responses or weights.

The two studies used different researchers, budgets, pack changes and evaluation sets. Compare the arms **within** each study. The current source includes later changes to time limits, scoring and provider handling. The November 5 study allowed 180 GPU minutes per trial and used extended rentals. The [published CLI](../nightshift/lab/cli.py) caps each new rental at 105 minutes. A trial budget and the limit on a single rental are different controls.
