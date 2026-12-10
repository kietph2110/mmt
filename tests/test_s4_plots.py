import os
import subprocess
import sys
from dataclasses import replace
from pathlib import Path

import pytest
from matplotlib.axes import Axes
from matplotlib.lines import Line2D

from plots.s4_plots import Runs, chain_figure, group_runs, loop_figure, summary_figure
from src.s4 import INF, SETTINGS, TRIANGLE_INF, run_all

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def runs() -> Runs:
    return group_runs(run_all(SETTINGS))


def labeled_lines(ax: Axes) -> list[Line2D]:
    # Bỏ các đường phụ (axhline, axvline) không có nhãn trong legend.
    return [line for line in ax.get_lines() if not line.get_label().startswith("_")]


def line_labels(ax: Axes) -> list[str]:
    return [line.get_label() for line in labeled_lines(ax)]


def run_module(module: str, *args: str, tmp_path: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-B", "-m", module, *args],
        cwd=ROOT,
        env={**os.environ, "MPLCONFIGDIR": str(tmp_path / "matplotlib")},
        capture_output=True,
        text=True,
    )


def test_s4_commands_export_csvs_and_three_pdfs(tmp_path: Path) -> None:
    results, figures = tmp_path / "results", tmp_path / "figures"
    simulated = run_module("src.s4", "--output-dir", str(results), tmp_path=tmp_path)
    assert simulated.returncode == 0, simulated.stderr
    assert {path.name for path in results.iterdir()} == {"s4_rounds.csv", "s4_summary.csv"}

    drawn = run_module(
        "plots.s4_plots", "--input-dir", str(results), "--output-dir", str(figures),
        tmp_path=tmp_path,
    )
    assert drawn.returncode == 0, drawn.stderr
    assert {path.name for path in figures.iterdir()} == {
        "s4-chain-cost.pdf",
        "s4-loop-cost.pdf",
        "s4-summary.pdf",
    }
    for path in figures.iterdir():
        assert path.read_bytes().startswith(b"%PDF-")


def test_plot_command_needs_simulation_results(tmp_path: Path) -> None:
    drawn = run_module("plots.s4_plots", "--input-dir", str(tmp_path / "missing"),
                       "--output-dir", str(tmp_path / "figures"), tmp_path=tmp_path)
    assert drawn.returncode != 0
    assert "python -m src.s4" in drawn.stderr


def test_chain_plot_compares_both_triggered_modes(runs: Runs) -> None:
    axes = chain_figure(runs).axes
    assert len(axes) == 4  # 2 node (A, B) x 2 panel
    assert [ax.get_title() for ax in axes[:2]] == ["Tắt triggered update", "Bật triggered update"]
    off = ["DV thường", "Split horizon", "Poison reverse", "Link State", "DV thường, T=3 lệch pha"]
    on = ["DV thường", "Split horizon", "Poison reverse", "Link State"]
    assert [line_labels(ax) for ax in axes] == [off, on, off, on]
    for ax in axes:
        assert all(line.get_ydata()[-1] == INF for line in labeled_lines(ax))


def test_loop_plot_shows_three_routers_reaching_infinity(runs: Runs) -> None:
    axes = loop_figure(runs).axes
    assert [ax.get_ylabel() for ax in axes] == ["Chi phí A → D", "Chi phí B → D", "Chi phí C → D"]
    for ax in axes:
        assert line_labels(ax) == ["DV thường", "Split horizon", "Poison reverse", "Link State"]
        assert ax.get_ylim()[1] == TRIANGLE_INF + 1


def test_summary_uses_paired_ls_rounds_and_messages(runs: Runs) -> None:
    # Đổi số liệu LS của T = 1 để chắc chắn hình T = 3 lấy đúng LS chạy với T = 3.
    patched = {
        key: {
            variant: replace(result, rounds=99, messages=999)
            if variant == "ls" and key[1] == 1 else result
            for variant, result in by_variant.items()
        }
        for key, by_variant in runs.items()
    }
    rounds, messages = summary_figure(patched).axes
    baselines = [patched[name, 3]["ls"] for name in ("chain", "triangle_with_tail")]
    assert [bars[-1].get_height() for bars in rounds.containers] == [ls.rounds for ls in baselines]
    assert [bars[-1].get_height() for bars in messages.containers] == [
        ls.messages for ls in baselines
    ]
