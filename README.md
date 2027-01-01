# Nightshift post-training experiments

**Can an agent improve how other agents fine-tune a model?**

Nightshift tested a self-improving research harness. A team of [CORAL](https://github.com/Human-Agent-Society/CORAL) agents handled fine-tuning. An outer agent, inspired by [WeCo’s AIDE²](https://www.weco.ai/blog/first-evidence-of-recursive-self-improvement), revised how the team worked.

We gave the team a fixed budget to fine-tune Muse Glimmer 30B. After a change to the team’s instructions, tools or training recipe, we reset the model and measured what the revised team produced.

**We paused Nightshift because we couldn’t show that revising the research process produced better models.** In the follow-up, the original and revised teams both averaged **63%**. The two pairs moved in opposite directions.

| Researcher seed | Original | Revised | Difference |
| --- | ---: | ---: | ---: |
| 4000 | 33/50 | 31/50 | −4 percentage points |
| 4001 | 30/50 | 32/50 | +4 percentage points |
| Mean | **63%** | **63%** | **0 percentage points** |

All four models faced the same 50 prompts from the earlier selection set. The original and revised teams completed 250 and 193 optimizer steps on seed 4000, then 174 and 80 on seed 4001. Both scores for seed 4000 required manual recovery. Two pairs with different amounts of training tell us little about how a revision would perform on new tasks.

On the earlier 300-prompt selection set (E1), **one of four** original trials produced a score (55%). **Both** revised trials that ran on E1 produced scores (52% and 47%). The untrained model did better than all three, passing **189/300 (63%)**. The original checkpoint received 160 optimizer updates, compared with 84 and 36 for the revised trials. No valid held-out pair completed.

Before another experiment, we would make the controller verify the training steps each team actually completed and test the scoring path end to end. Then we would compare more pairs at matched budgets on fresh tasks.

[Read what changed, why we stopped and how we would test it again](docs/experiment.md) · [Inspect the aggregate counts](results/historical_studies.json)

## Check the numbers

Cloning contacts GitHub. Once you have the source, the replay runs offline with Python 3.12, using only the standard library. It needs no model account or GPU. [What connects to the network?](docs/security.md#what-leaves-your-machine)

```sh
git clone https://github.com/finetuningsingh/nightshift-post-training.git
cd nightshift-post-training
python3 scripts/replay_results.py
```

The script recalculates the scores, averages and differences from counts. The raw evaluation examples, trained weights and per-prompt outputs remain private. Reproducing the original training runs would require those inputs and the original provider environments.

## Try the two loops

On Linux with Python 3.12 and Git, run this from the checkout in a disposable environment. The example uses temporary files and a loopback connection. It never rents compute.

```sh
python3 -m examples.two_loops
```

The [example](examples/two_loops.py) exercises the controller with scripted researchers, fake GPUs and invented scores. Watch a candidate pass an initial screen and fail confirmation. The controller checks the recorded decisions against the rule it froze before the search.

1. **Inner loop** — Researchers coordinate through CORAL, generate answers from the student model, keep answers that pass the training verifiers and fit an adapter.
2. **Outer loop** — A reviser edits the versioned research procedure. A separate controller owns the budgets, hidden examples, scoring and decision rules.

The [research engine](nightshift/lab/) includes fixes made during and after the experiments. The [architecture guide](docs/ARCHITECTURE.md) maps each step to source. Live training and provider integrations are experimental. Read the [operating limits](docs/RUNNING_LIVE.md) before using them.

## Explore the audit dashboard

The separate scripted demo fits an invented curve and plants reporting mistakes so you can see which claims the auditor rejects. It runs local task code. Use an isolated Linux environment with no credentials.

```sh
python3 -m nightshift demo --no-serve --out runs/demo
python3 -m nightshift verify runs/demo
```

<details>
<summary>See the dashboard for the scripted exercise</summary>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/img/dashboard-scripted-dark.png">
  <img src="docs/img/dashboard-scripted-light.png" alt="Scripted law-discovery demo with two unreplicated improvements blocked">
</picture>

[Mobile view](docs/img/dashboard-mobile.png)
</details>

## Development and support

- Use `bash scripts/check.sh` for the isolated test suite. It needs Git, Python and Docker. The initial builds download pinned tools and browsers.
- [Command reference](docs/commands.md) · [Development](docs/development.md) · [Documentation](docs/index.md) · [Contributing](CONTRIBUTING.md)
- Ask questions in [GitHub Issues](https://github.com/finetuningsingh/nightshift-post-training/issues). Report security issues [privately](SECURITY.md).

[@finetuningsingh](https://github.com/finetuningsingh) maintains this research archive and decides which changes to merge. Anyone may fork it, including if maintenance ends. Nightshift is [MIT licensed](LICENSE). The [third-party notices](NOTICE) identify adapted portions that retain their Apache 2.0 terms.
