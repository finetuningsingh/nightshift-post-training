"""Run the real decision path on invented trial outcomes, without a GPU or model."""

from pathlib import Path
from tempfile import TemporaryDirectory

from tests.support.lab_world import LabDriver


def main() -> None:
    print("SIMULATION | The researchers, training jobs and model scores are scripted.")
    with TemporaryDirectory() as tmp:
        lab = LabDriver(Path(tmp))
        lab.stage("rule")
        print(f"1. Estimated baseline variation over {len(lab.state().trials)} simulated trials.")
        print("2. Locked the promotion rule before testing any changes.")
        lab.stage("search")
        state = lab.state()
        for name, decision in sorted(state.decisions.items()):
            print(f"   {name}  {decision.stage.value:8s}  {decision.outcome.value}")
        selected = lab.world.state_reader.incumbent_version(state)
        print(f"3. Selected {selected}. Closed search and ran the frozen evaluation plan.")
        lab.stage("final_stock")
        if lab.layout.final_comparison_path.is_file():
            raise RuntimeError("Scores were revealed before the end of the protocol.")
        lab.stage("revealed")
        checks = lab.ok("verify")["checks"]
        failures = [check["name"] for check in checks if not check["ok"]]
        if not checks or failures:
            raise RuntimeError(f"Ledger verification failed: {failures}")
        print(f"4. Revealed simulated scores. Passed {len(checks)} verification checks.")
        print("This exercises the controller. For measured results, run scripts/replay_results.py.")


if __name__ == "__main__":
    main()
