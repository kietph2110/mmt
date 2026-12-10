from pathlib import Path

import pytest

from src.s4 import (
    CHAIN_CASE, INF, SETTINGS, TRIANGLE_INF, S4Case, S4Result, has_loop, loop_rounds,
    read_results, run_all, run_s4, triangle_with_tail, write_results,
)
from src.topology import chain


def costs(result: S4Result, node_id: str) -> list[int]:
    return [cost for _, node, cost, _ in result.log if node == node_id]


@pytest.fixture(scope="module")
def all_runs() -> list[S4Result]:
    return run_all(SETTINGS)


@pytest.fixture(scope="module")
def triangle_runs(all_runs: list[S4Result]) -> dict[tuple[str, int], S4Result]:
    return {(run.variant, run.T): run for run in all_runs if run.topology == "triangle_with_tail"}


def test_triangle_with_tail_shape() -> None:
    assert triangle_with_tail() == {
        "A": {"B": 1, "C": 3},
        "B": {"A": 1, "C": 1},
        "C": {"A": 3, "B": 1, "D": 1},
        "D": {"C": 1},
    }


def test_has_loop() -> None:
    assert has_loop({"A": "B", "B": "A"})
    assert has_loop({"A": "B", "B": "C", "C": "A"})
    assert not has_loop({"A": "B", "B": "C"})
    assert not has_loop({"A": None, "B": None})


@pytest.mark.parametrize("cut, dest", [(("A", "C"), "C"), (("B", "C"), "D")])
def test_bad_cut_or_dest_is_rejected(cut: tuple[str, str], dest: str) -> None:
    with pytest.raises(ValueError):
        S4Case("chain", chain(), cut, dest, INF)


@pytest.mark.parametrize("phases", [{"A": 3}, {"A": -1}, {"X": 0}])
def test_bad_phase_is_rejected(phases: dict[str, int]) -> None:
    with pytest.raises(ValueError):
        run_s4(CHAIN_CASE, "ls", T=3, phases=phases)


def test_unknown_variant_is_rejected() -> None:
    with pytest.raises(ValueError):
        run_s4(CHAIN_CASE, "sh")


def test_ls_has_no_loop_on_chain() -> None:
    result = run_s4(CHAIN_CASE, "ls")
    assert result.rounds == 1
    assert loop_rounds(result) == []
    assert costs(result, "A")[-1] == costs(result, "B")[-1] == INF


def test_result_files(tmp_path: Path) -> None:
    result = run_s4(CHAIN_CASE, "ls")
    write_results([result], tmp_path)
    log = (tmp_path / "s4_rounds.csv").read_text(encoding="utf-8").splitlines()
    assert log[0] == "topology,variant,T,phases,round,node,dest,cost,next_hop"
    assert log[1] == "chain,ls,1,,-1,A,C,2,B"
    assert len(log) == 1 + len(result.log)
    summary = (tmp_path / "s4_summary.csv").read_text(encoding="utf-8").splitlines()
    assert summary == [
        "topology,variant,T,phases,rounds,messages,entries,loop_rounds",
        "chain,ls,1,,1,1,1,0",
    ]


def test_results_round_trip_through_csv(all_runs: list[S4Result], tmp_path: Path) -> None:
    write_results(all_runs, tmp_path)
    assert read_results(tmp_path) == all_runs


@pytest.mark.parametrize("settings", [SETTINGS, [*SETTINGS, (3, {"A": 2})]])
def test_run_all_pairs_one_phase_free_ls_baseline_per_period(
    settings: list[tuple[int, dict[str, int]]],
) -> None:
    results = run_all(settings)
    baselines = [result for result in results if result.variant == "ls"]
    assert [(result.topology, result.T, result.log[-1][0]) for result in baselines] == [
        ("chain", 1, 3),
        ("chain", 3, 7),
        ("triangle_with_tail", 1, 3),
        ("triangle_with_tail", 3, 7),
    ]
    assert all(result.phases == {} for result in baselines)
    assert len(results) == 2 * 6 * len(settings) + len(baselines)


def test_plain_dv_counts_to_infinity_on_chain() -> None:
    result = run_s4(CHAIN_CASE, "plain")
    a, b = costs(result, "A"), costs(result, "B")
    assert a[0] == 2 and b[0] == 1
    assert a == sorted(a) and b == sorted(b)  # chỉ tăng, không giảm
    assert a[-1] == b[-1] == INF
    assert result.rounds == 14
    assert loop_rounds(result)  # A và B trỏ vào nhau


@pytest.mark.parametrize("variant", ["split_horizon", "poison_reverse"])
@pytest.mark.parametrize("triggered", ["", "+triggered"])
def test_mitigations_fix_chain(variant: str, triggered: str) -> None:
    result = run_s4(CHAIN_CASE, variant + triggered)
    assert result.rounds == 1
    assert loop_rounds(result) == []
    assert costs(result, "A")[-1] == costs(result, "B")[-1] == INF


def test_poison_reverse_sends_more_entries_than_split_horizon() -> None:
    sh = run_s4(CHAIN_CASE, "split_horizon")
    pr = run_s4(CHAIN_CASE, "poison_reverse")
    assert sh.messages == pr.messages
    assert sh.entries < pr.entries


@pytest.mark.parametrize("variant", ["split_horizon", "poison_reverse"])
@pytest.mark.parametrize("triggered", ["", "+triggered"])
@pytest.mark.parametrize("period", [1, 3])
def test_mitigations_leave_three_router_loop(
    triangle_runs: dict[tuple[str, int], S4Result],
    variant: str,
    triggered: str,
    period: int,
) -> None:
    result = triangle_runs[variant + triggered, period]
    at_cut = {node: (cost, hop) for r, node, cost, hop in result.log if r == 0}
    assert at_cut == {"A": (3, "B"), "B": (2, "C"), "C": (6, "A")}
    last_round = result.log[-1][0]
    for node, (cost_at_cut, _) in at_cut.items():
        later_costs = [cost for r, router, cost, _ in result.log if r > 0 and router == node]
        assert any(cost_at_cut < cost < TRIANGLE_INF for cost in later_costs)
        assert (last_round, node, TRIANGLE_INF, None) in result.log


def test_plain_dv_counts_to_infinity_on_triangle(
    triangle_runs: dict[tuple[str, int], S4Result],
) -> None:
    result = triangle_runs["plain", 1]
    assert loop_rounds(result)
    for node in "ABC":
        observed = costs(result, node)
        assert any(observed[0] < cost < TRIANGLE_INF for cost in observed[1:])
        assert observed[-1] == TRIANGLE_INF


def test_ls_reaches_unreachable_state_without_a_loop_on_triangle(
    triangle_runs: dict[tuple[str, int], S4Result],
) -> None:
    result = triangle_runs["ls", 1]
    assert loop_rounds(result) == []
    last_round = result.log[-1][0]
    assert {node: (cost, hop) for r, node, cost, hop in result.log if r == last_round} == {
        node: (TRIANGLE_INF, None) for node in "ABC"
    }


def test_phases_change_result_with_period() -> None:
    same = run_s4(CHAIN_CASE, "plain", T=3)
    shifted = run_s4(CHAIN_CASE, "plain", T=3, phases={"A": 0, "B": 1, "C": 2})
    assert same.log != shifted.log


def test_same_input_gives_same_log() -> None:
    args = (CHAIN_CASE, "plain+triggered")
    assert run_s4(*args, T=3, phases={"B": 1}) == run_s4(*args, T=3, phases={"B": 1})
