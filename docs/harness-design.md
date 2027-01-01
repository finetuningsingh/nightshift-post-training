---
type: reference
title: The lab protocol
description: Which evidence a researcher can see, how a revision can advance and when the final comparison can be revealed.
timestamp: 2027-01-01T18:12:24Z
---

# The lab protocol

The [architecture](ARCHITECTURE.md) follows an adapter through one training trial. This page follows a decision through the controller. For an example with scripted outcomes, run `python3 -m examples.two_loops` from an isolated source checkout.

## Terms

| Term | Meaning |
| --- | --- |
| Pack | The versioned instructions, tools and starting recipe a research team receives. |
| Trial | One attempt by that team on a particular assignment, starting from the base model. A trial may finish without a score. |
| Incumbent | The pack that a proposed revision has to beat. It starts as the original pack. |
| Selection | Evaluation used to choose a pack during search. Repeated choices can reflect the particular prompts in this set. |
| Held-out assignment | An assignment reserved for the final comparison. It stays outside the search process. |
| Sealed replication | A separate check in the task runner where a submitted result is retested on hidden seeds. It does not establish transfer of a lab pack to a new assignment. |

## Who sees which results?

| Split | Purpose | Who receives feedback |
| --- | --- | --- |
| Training | Generate and filter examples | Research team |
| Development | Choose among the team's own attempts | Research team, through the control API |
| Selection | Compare research procedures during search | Controller and scorer. The reviser sees decisions and approved public notes |
| Held-out assignment | Check whether a procedure transfers | Controller and scorer under a frozen final plan |
| Test | Optional final evaluation under that plan | Report reader after reveal |

See [the scoring access policy](../nightshift/lab/scorer.py), [context filtering](../nightshift/lab/outer_context.py) and [report visibility](../nightshift/lab/report.py). A decision still carries information about the selection set. This is why the controller uses a separate final plan.

## How a pack advances

1. **Calibrate.** Run the initial pack on each search assignment. Estimate variation across training trials within assignments. Freeze a decision rule and a budget before the first proposal.
2. **Screen.** Score a small group of proposed packs. Give each assignment equal weight and advance at most one proposal, the one with the largest positive mean difference over the incumbent. Break a tie by candidate ID.
3. **Confirm.** Interleave new trials for this candidate and the incumbent. The gain must exceed a margin determined by the frozen minimum gain, trial variability, sample sizes and error threshold. A guard can invalidate an unusually variable candidate. Read [the rule](../nightshift/lab/stats.py) alongside [its tests](../tests/test_lab_stats.py).
4. **Record.** Write the outcome to the ledger before advancing the accepted pack. An invalid or interrupted candidate remains visible in the history. A rejected proposal does not change the incumbent.
5. **Close and reveal.** Close search, freeze the final analysis and run the planned trials. The final score guard checks the requested assignment, trial and adapter against recorded evidence. [The lab CLI](../nightshift/lab/cli.py) controls when the comparison can be revealed.

A policy may assign a failed trial a numeric penalty. The penalty measures a combined objective that includes failure. When reporting model quality, label those cases separately from evaluations with observed answers. The [historical studies](experiment.md) show why this matters.

## Failure and recovery

[The budget meter](../nightshift/lab/budget.py) tracks resource limits. [The rental manager](../nightshift/lab/gpu_rentals.py) records its intent before a provider call and uses a per-rental ownership tag. A creation with an uncertain outcome can block new allocations. Check the provider directly before attempting reconciliation. The [security guide](security.md) covers the limits of those protections.

The [lab contracts](../nightshift/lab/contracts.py) define event payloads, statuses and access checks. The [verification command](commands.md) checks ledger consistency and frozen files. Consistency cannot establish how well a model generalizes, or prove that an external provider stopped billing.
