import pytest

from src.s4 import (
    INF, S4Result, has_loop, loop_rounds, run_s4, triangle_with_tail, write_round_log,
)
from src.topology import chain


def costs(result: S4Result, node_id: str) -> list[int]:
    return [cost for _, node, cost, _ in result.log if node == node_id]


def test_triangle_with_tail_shape() -> None:
    assert triangle_with_tail() == {
        "A": {"B": 1, "C": 1},
        "B": {"A": 1, "C": 1},
        "C": {"A": 1, "B": 1, "D": 1},
        "D": {"C": 1},
    }


def test_has_loop() -> None:
    assert has_loop({"A": "B", "B": "A"})
    assert has_loop({"A": "B", "B": "C", "C": "A"})
    assert not has_loop({"A": "B", "B": "C"})
    assert not has_loop({"A": None, "B": None})


@pytest.mark.parametrize(
    "cut, dest", [(("A", "C"), "C"), (("B", "C"), "D")]
)
def test_bad_cut_or_dest_is_rejected(cut: tuple[str, str], dest: str) -> None:
    with pytest.raises(ValueError):
        run_s4(chain(), cut, dest, "ls")


@pytest.mark.parametrize("phases", [{"A": 3}, {"A": -1}, {"X": 0}])
def test_bad_phase_is_rejected(phases: dict[str, int]) -> None:
    with pytest.raises(ValueError):
        run_s4(chain(), ("B", "C"), "C", "ls", T=3, phases=phases)


def test_unknown_variant_is_rejected() -> None:
    with pytest.raises(ValueError):
        run_s4(chain(), ("B", "C"), "C", "sh")


def test_ls_has_no_loop_on_chain() -> None:
    result = run_s4(chain(), ("B", "C"), "C", "ls")
    assert result.rounds == 1
    assert loop_rounds(result) == []
    assert costs(result, "A")[-1] == costs(result, "B")[-1] == INF


def test_round_log_file(tmp_path) -> None:
    result = run_s4(chain(), ("B", "C"), "C", "ls")
    path = tmp_path / "log.csv"
    write_round_log([result], path, {"": "C"})
    lines = path.read_text(encoding="utf-8").splitlines()
    assert lines[0] == "topology,variant,T,phases,round,node,dest,cost,next_hop"
    assert lines[1] == ",ls,1,,-1,A,C,2,B"
    assert len(lines) == 1 + len(result.log)


def test_plain_dv_counts_to_infinity_on_chain() -> None:
    result = run_s4(chain(), ("B", "C"), "C", "plain")
    a, b = costs(result, "A"), costs(result, "B")
    assert a[0] == 2 and b[0] == 1
    assert a == sorted(a) and b == sorted(b)  # chi tang, khong giam
    assert a[-1] == b[-1] == INF
    assert result.rounds == 14
    assert loop_rounds(result)  # A va B tro vao nhau


@pytest.mark.parametrize("variant", ["split_horizon", "poison_reverse"])
@pytest.mark.parametrize("triggered", ["", "+triggered"])
def test_mitigations_fix_chain(variant: str, triggered: str) -> None:
    result = run_s4(chain(), ("B", "C"), "C", variant + triggered)
    assert result.rounds == 1
    assert loop_rounds(result) == []
    assert costs(result, "A")[-1] == costs(result, "B")[-1] == INF


def test_poison_reverse_sends_more_entries_than_split_horizon() -> None:
    sh = run_s4(chain(), ("B", "C"), "C", "split_horizon")
    pr = run_s4(chain(), ("B", "C"), "C", "poison_reverse")
    assert sh.messages == pr.messages
    assert sh.entries < pr.entries


# voi dv.py hien tai, SH/PR chi that bai tren vong 3 nut khi bat triggered
@pytest.mark.parametrize(
    "variant", ["plain", "split_horizon+triggered", "poison_reverse+triggered"]
)
def test_mitigations_fail_on_three_node_loop(variant: str) -> None:
    result = run_s4(triangle_with_tail(), ("C", "D"), "D", variant)
    assert result.rounds == 14
    for node_id in "ABC":
        assert max(costs(result, node_id)[:-1]) > 3  # da dem len, khong phai INF ngay
        assert costs(result, node_id)[-1] == INF


def test_phases_change_result_with_period() -> None:
    same = run_s4(chain(), ("B", "C"), "C", "plain", T=3)
    shifted = run_s4(chain(), ("B", "C"), "C", "plain", T=3, phases={"A": 0, "B": 1, "C": 2})
    assert same.rounds != shifted.rounds or same.log != shifted.log


def test_same_input_gives_same_log() -> None:
    args = (chain(), ("B", "C"), "C", "plain+triggered")
    assert run_s4(*args, T=3, phases={"B": 1}) == run_s4(*args, T=3, phases={"B": 1})
