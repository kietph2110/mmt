import pytest

from src.core import Simulator
from src.dv import DVNode
from src.ls import LinkStateNode
from src.runner import ExperimentSpec, compute_inf, run_spec, settle
from src.topology import random_connected_graph
from src.truth import evaluate_routing


@pytest.mark.parametrize("seed", range(100))
def test_dv_and_ls_integrated_on_100_random_topologies(seed: int) -> None:
    n = 6 + (seed % 5)
    mode = ("unit", "1-10", "1-100")[seed % 3]
    topo = random_connected_graph(n, 3.5, mode, seed)
    inf = compute_inf(n, mode)

    dv_sim = Simulator(
        topo,
        [DVNode(nid, topo, inf, period=1, split_horizon=True, triggered=True) for nid in topo],
        T=1,
    )
    ls_sim = Simulator(
        topo,
        [LinkStateNode(nid, inf=inf, node_ids=topo) for nid in topo],
        T=1,
    )

    settle(dv_sim)
    settle(ls_sim)

    dv_m = evaluate_routing(dv_sim.nodes, inf=inf)
    ls_m = evaluate_routing(ls_sim.nodes, inf=inf)
    assert dv_m.correct_ratio == 1.0
    assert ls_m.correct_ratio == 1.0
    assert dv_m.avg_cost == ls_m.avg_cost
    assert dv_m.stretch == ls_m.stretch == 1.0


def test_dv_and_ls_integrated_disconnected_and_link_events() -> None:
    topo = {
        "0": {"1": 2},
        "1": {"0": 2, "2": 3},
        "2": {"1": 3},
        "3": {"4": 1},
        "4": {"3": 1},
    }
    inf = 50
    for proto in ("DV", "LS"):
        nodes = (
            [DVNode(nid, topo, inf, split_horizon=True, triggered=True) for nid in topo]
            if proto == "DV"
            else [LinkStateNode(nid, inf=inf, node_ids=topo) for nid in topo]
        )
        sim = Simulator(topo, nodes, T=1)
        settle(sim)
        assert evaluate_routing(sim.nodes, inf=inf).correct_ratio == 1.0

        # Nối hai thành phần, đổi chi phí rồi ngắt lại
        for action, u, v, cost in (
            ("up", "2", "3", 4),
            ("cost", "1", "2", 1),
            ("down", "2", "3", None),
        ):
            t = sim.round + 1
            sim.schedule_event(t, action, u, v, cost)
            settle(sim, min_round=t)
            assert evaluate_routing(sim.nodes, inf=inf).correct_ratio == 1.0


def test_paired_reproducibility_with_same_seed() -> None:
    spec_dv = ExperimentSpec("S2", "DV", "split_horizon+triggered", 10, 3, 1, "1-10", [7], [])
    spec_ls = ExperimentSpec("S2", "LS", "ls", 10, 3, 1, "1-10", [7], [])
    assert run_spec(spec_dv) == run_spec(spec_dv)
    assert run_spec(spec_ls) == run_spec(spec_ls)
