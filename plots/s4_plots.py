"""Vẽ hình S4 từ các CSV do `python -m src.s4` ghi ra."""

from argparse import ArgumentParser
from pathlib import Path

from matplotlib import rc_context
from matplotlib.figure import Figure

from src.s4 import CASES, LOG_FILE, LS_VARIANT, S4Result, read_results

# Khóa (topology, T) -> {biến thể: kết quả}
Runs = dict[tuple[str, int], dict[str, S4Result]]

MITIGATIONS = ("plain", "split_horizon", "poison_reverse")
STAGGERED = "plain T=3"  # DV thường với T = 3 và pha gửi lệch nhau

COLORS = {
    "plain": "#34445A",
    "split_horizon": "#E69F00",
    "poison_reverse": "#0072B2",
    LS_VARIANT: "#009E73",
    STAGGERED: "#A02128",
}
LABELS = {
    "plain": "DV thường",
    "split_horizon": "Split horizon",
    "poison_reverse": "Poison reverse",
    LS_VARIANT: "Link State",
    STAGGERED: "DV thường, T=3 lệch pha",
}
STYLES = {
    "split_horizon": (0, (5, 2)),
    "poison_reverse": (0, (1, 1.5)),
    LS_VARIANT: (0, (3, 1, 1, 1)),
}
SHORT = {
    "plain": "DV",
    "split_horizon": "SH",
    "poison_reverse": "PR",
    "plain+triggered": "DV+trig",
    "split_horizon+triggered": "SH+trig",
    "poison_reverse+triggered": "PR+trig",
    LS_VARIANT: "LS",
}
CASE_STYLES = {
    "chain": ("#34445A", "Chuỗi A–B–C"),
    "triangle_with_tail": ("#0072B2", "Vòng 3 nút + nút đuôi"),
}
INF_BY_TOPOLOGY = {case.name: case.inf for case in CASES}


def group_runs(results: list[S4Result]) -> Runs:
    runs: Runs = {}
    for result in results:
        runs.setdefault((result.topology, result.T), {})[result.variant] = result
    return runs


def series(result: S4Result, node_id: str) -> tuple[list[int], list[int]]:
    rows = [(r, cost) for r, node, cost, _ in result.log if node == node_id]
    return [r for r, _ in rows], [cost for _, cost in rows]


def cost_figure(panels: dict[str, dict[str, S4Result]], nodes: str, title: str) -> Figure:
    # Mỗi cột là một panel, mỗi hàng là chi phí của một node đến đích theo round.
    first = next(iter(next(iter(panels.values())).values()))
    dest, inf = first.dest, INF_BY_TOPOLOGY[first.topology]

    width = 6.2 if len(panels) == 1 else 10.5
    figure = Figure(figsize=(width, 2.4 * len(nodes)), facecolor="white", layout="constrained")
    axes = figure.subplots(len(nodes), len(panels), sharex=True, sharey=True, squeeze=False)
    for column, (heading, runs) in enumerate(panels.items()):
        for row, node_id in enumerate(nodes):
            ax = axes[row, column]
            for key, result in runs.items():
                x, y = series(result, node_id)
                ax.step(x, y, where="post", color=COLORS[key], lw=1.6, label=LABELS[key],
                        linestyle=STYLES.get(key, "-"))
            ax.axhline(inf, color="#888888", lw=0.8, linestyle="--")
            ax.axvline(0, color="#A02128", lw=0.8, linestyle=":")
            ax.set_ylim(0, inf + 1)
            ax.grid(alpha=0.3)
            if column == 0:
                ax.set_ylabel(f"Chi phí {node_id} → {dest}")
        axes[0, column].set_title(heading)
        axes[0, column].legend(fontsize=8, loc="lower right")
        axes[-1, column].set_xlabel("Round (0 = round liên kết bị đứt)")
    figure.suptitle(title, fontsize=13, fontweight="bold")
    return figure


def chain_figure(runs: Runs) -> Figure:
    chain = runs["chain", 1]
    off = {v: chain[v] for v in (*MITIGATIONS, LS_VARIANT)}
    off[STAGGERED] = runs["chain", 3]["plain"]
    on = {v: chain[v + "+triggered"] for v in MITIGATIONS}
    on[LS_VARIANT] = chain[LS_VARIANT]
    panels = {"Tắt triggered update": off, "Bật triggered update": on}
    return cost_figure(panels, "AB", "Chuỗi A–B–C, đứt B–C (T = 1 nếu không ghi khác)")


def loop_figure(runs: Runs) -> Figure:
    triangle = runs["triangle_with_tail", 1]
    panel = {v: triangle[v + "+triggered"] for v in MITIGATIONS}
    panel[LS_VARIANT] = triangle[LS_VARIANT]
    title = "Vòng A–B–C (chi phí A–C = 3), đứt C–D, bật triggered (T = 1)"
    return cost_figure({"": panel}, "ABC", title)


def summary_figure(runs: Runs, period: int = 3) -> Figure:
    figure = Figure(figsize=(7.2, 5.0), facecolor="white", layout="constrained")
    rounds_ax, messages_ax = figure.subplots(2, 1, sharex=True)
    width = 0.8 / len(CASES)
    for i, case in enumerate(CASES):
        results = [runs[case.name, period][variant] for variant in SHORT]
        xs = [k + (i - (len(CASES) - 1) / 2) * width for k in range(len(results))]
        color, label = CASE_STYLES[case.name]
        rounds_ax.bar(xs, [r.rounds for r in results], width, color=color, label=label)
        messages_ax.bar(xs, [r.messages for r in results], width, color=color, label=label)
    rounds_ax.set_ylabel("Số round hội tụ")
    messages_ax.set_ylabel("Số message")
    messages_ax.set_xticks(range(len(SHORT)), list(SHORT.values()))
    rounds_ax.legend(fontsize=8)
    for ax in (rounds_ax, messages_ax):
        ax.grid(axis="y", alpha=0.3)
    title = f"S4: số round và số message sau khi đứt liên kết (T = {period})"
    figure.suptitle(title, fontsize=12, fontweight="bold")
    return figure


def save(figure: Figure, path: Path) -> None:
    title = figure.get_suptitle()
    with rc_context({"pdf.fonttype": 42}):
        figure.savefig(path, metadata={"Title": title, "CreationDate": None})


def main() -> None:
    parser = ArgumentParser(description="Draw the S4 count-to-infinity figures.")
    parser.add_argument("--input-dir", type=Path, default=Path("results"))
    parser.add_argument("--output-dir", type=Path, default=Path("plots/figures"))
    args = parser.parse_args()
    if not (args.input_dir / LOG_FILE).exists():
        parser.error(f"Missing {args.input_dir / LOG_FILE}; run `python -m src.s4` first")
    args.output_dir.mkdir(parents=True, exist_ok=True)

    runs = group_runs(read_results(args.input_dir))
    save(chain_figure(runs), args.output_dir / "s4-chain-cost.pdf")
    save(loop_figure(runs), args.output_dir / "s4-loop-cost.pdf")
    save(summary_figure(runs), args.output_dir / "s4-summary.pdf")


if __name__ == "__main__":
    main()
