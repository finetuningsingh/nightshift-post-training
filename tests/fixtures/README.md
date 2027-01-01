# What the fixtures represent

These files exercise the software offline. The [study counts](../../results/historical_studies.json) are separate.

- `state_*_sample.json` contains constructed dashboard states. In `state_live_sample.json` the labels `live` and `meta` and the example endpoint tell the interface which badges to show. No provider run supplied those results.
- `state_scripted_real.json` and `state_simulated_real.json` capture the output of the offline runner using scripts or a local simulator. Here `real` means that the runner produced the state.
- `state_redteam_*.json` exercises the display of deliberately planted mistakes.
- `mini_task/` supplies a small test task. The lab fixtures under `lab/` use invented provider responses, events and evaluation examples to exercise the parsers and verifiers.
