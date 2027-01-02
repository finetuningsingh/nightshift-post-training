# Documentation history

## 2027-01-01

- Updated the [development](development.md) and [release](releasing.md) guides for manual checks and removed hosted runs from the [security model](security.md) and [build inputs](dependencies.md).
- Explained how the [runner](security.md) handles job errors and preserves claims across a restart.
- Clarified what the [experiments](experiment.md) could establish and which controller checks we would add before another study.
- Added the [experiment report](experiment.md) with counts, failed trials and the proposed follow-up design.
- Added the [architecture](ARCHITECTURE.md), [lab protocol](harness-design.md), [command reference](commands.md) and [model notes](META_API_NOTES.md).
- Documented [development](development.md), [build inputs](dependencies.md), [operation](RUNNING_LIVE.md), [security](security.md) and [release preparation](releasing.md).
- Added the separate pinned Chromium check for the dashboard.
- Recorded the offline network check and the requirements for operator-supplied [GPU, CORAL and verifier inputs](RUNNING_LIVE.md).
- Distinguished [attached scoring](commands.md) from starting a new rental and documented the offline settings inherited by Muse.
- Clarified which [training recipe requires FlashAttention](RUNNING_LIVE.md) and how the CORAL install helper works.
- Documented the [Vast image pin](dependencies.md) and the limits of provider verification.
- Defined [lab terms](harness-design.md#terms) and documented [run recovery and upgrades](development.md#recover-a-run).
- Included the scripted [dashboard examples](img/index.md), [audit rules](INVARIANTS.md) and [simulation benchmark](NULL_BENCHMARK.md).
