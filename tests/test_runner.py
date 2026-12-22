import csv
import subprocess
import sys
from pathlib import Path

from src.core import Simulator
from src.dv import DVNode
from src.ls import LinkStateNode
from src.runner import CSV_HEADER, ExperimentSpec, run_spec, write_csv
from src.topology import chain
from src.truth import evaluate_routing


def test_truth_detects_loop_and_disconnected_pairs() -> None:
    topo = chain(("A", "B", "C"), cost=1)
    nodes = [DVNode(nid, topo, inf=16) for nid in topo]
    sim = Simulator(topo, nodes)
    # Cố tình tạo vòng lặp A <-> B tới C
    sim.nodes["A"].table = {"B": (1, "B"), "C": (2, "B")}
    sim.nodes["B"].table = {"A": (1, "A"), "C": (3, "A")}
    sim.nodes["C"].table = {"A": (2, "B"), "B": (1, "B")}

    metrics = evaluate_routing(sim.nodes, inf=16)
    assert metrics.correct_ratio < 1.0

    # Đồ thị mất liên thông sau khi đứt B-C
    sim.schedule_event(1, "down", "B", "C")
    while sim.convergence_rounds is None:
        sim.step()
    ls_nodes = [LinkStateNode(nid, inf=16, node_ids=topo) for nid in topo]
    ls_sim = Simulator(topo, ls_nodes)
    ls_sim.schedule_event(1, "down", "B", "C")
    while ls_sim.convergence_rounds is None:
        ls_sim.step()

    ls_metrics = evaluate_routing(ls_sim.nodes, inf=16)
    assert ls_metrics.correct_ratio == 1.0
    assert ls_metrics.avg_cost == 1.0
    assert ls_metrics.avg_hops == 1.0


def test_runner_csv_schema_and_determinism(tmp_path: Path) -> None:
    spec_dv = ExperimentSpec("S1", "DV", "split_horizon+triggered", 8, None, 1, "1-10", [0, 1], [])
    spec_ls = ExperimentSpec("S1", "LS", "ls", 8, None, 1, "1-10", [0, 1], [])
    spec_s2 = ExperimentSpec("S2", "DV", "split_horizon+triggered", 8, 2, 1, "1-10", [0], [])

    rows1 = run_spec(spec_dv) + run_spec(spec_ls) + run_spec(spec_s2)
    rows2 = run_spec(spec_dv) + run_spec(spec_ls) + run_spec(spec_s2)

    out1 = tmp_path / "run1.csv"
    out2 = tmp_path / "run2.csv"
    write_csv(rows1, out1)
    write_csv(rows2, out2)

    assert out1.read_bytes() == out2.read_bytes()
    with out1.open(encoding="utf-8") as f:
        reader = list(csv.reader(f))
    assert reader[0] == CSV_HEADER
    # Dòng LS (index 3, 4) phải để trống cột T (index 5)
    assert reader[3][1] == "LS" and reader[3][5] == ""
    assert all(float(r[11]) == 1.0 for r in reader[1:])


def test_experiment_plots_cli(tmp_path: Path) -> None:
    csv_path = tmp_path / "exp.csv"
    rows = []
    for n in (8, 10):
        for proto, var in (("DV", "split_horizon+triggered"), ("LS", "ls")):
            rows.extend(run_spec(ExperimentSpec("S1", proto, var, n, None, 1, "1-10", [0, 1], [])))
    for k in (1, 2):
        for proto, var in (("DV", "split_horizon+triggered"), ("LS", "ls")):
            rows.extend(run_spec(ExperimentSpec("S2", proto, var, 8, k, 1, "1-10", [0, 1], [])))
    for period in (1, 3):
        for var in ("split_horizon", "split_horizon+triggered"):
            rows.extend(run_spec(ExperimentSpec("S3_down", "DV", var, 8, 1, period, "1-10", [0, 1], [])))
    write_csv(rows, csv_path)

    fig_dir = tmp_path / "figures"
    proc = subprocess.run(
        [sys.executable, "-m", "plots.experiment_plots", "--input", str(csv_path), "--output-dir", str(fig_dir)],
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, proc.stderr
    expected = {
        "s1-convergence-messages.pdf", "s1-convergence-messages.png",
        "s2-topology-changes.pdf", "s2-topology-changes.png",
        "s3-update-period.pdf", "s3-update-period.png",
        "s1-cost-hops.pdf", "s1-cost-hops.png",
        "s2-cost-hops.pdf", "s2-cost-hops.png",
    }
    assert expected <= {p.name for p in fig_dir.iterdir()}
