from argparse import ArgumentParser
from pathlib import Path

from matplotlib import rc_context
from matplotlib.figure import Figure

from src.s4 import CASES, INF, S4Result, run_s4

COLORS = {
    "plain": "#34445A",
    "split_horizon": "#E69F00",
    "poison_reverse": "#0072B2",
    "ls": "#009E73",
    "plain T=3": "#A02128",
}
LABELS = {
    "plain": "DV thường",
    "split_horizon": "Split horizon",
    "poison_reverse": "Poison reverse",
    "ls": "Link State",
    "plain T=3": "DV thường, T=3 lệch pha",
}
STYLES = {"split_horizon": (0, (5, 2)), "poison_reverse": (0, (1, 1.5)), "ls": (0, (3, 1, 1, 1))}
PHASES = {"A": 0, "B": 1, "C": 2, "D": 0}


def run_case(index: int, variant: str, T: int = 1) -> S4Result:
    name, make_topology, cut, dest = CASES[index]
    topology = make_topology()
    phases = {k: p for k, p in PHASES.items() if k in topology} if T > 1 else {}
    return run_s4(topology, cut, dest, variant, T=T, phases=phases, name=name)


def series(result: S4Result, node_id: str) -> tuple[list[int], list[int]]:
    rows = [(r, cost) for r, node, cost, _ in result.log if node == node_id]
    return [r for r, _ in rows], [cost for _, cost in rows]


def save(figure: Figure, path: Path, title: str) -> None:
    with rc_context({"pdf.fonttype": 42}):
        figure.savefig(path, metadata={"Title": title, "CreationDate": None})


def draw_cost(runs: dict[str, S4Result], nodes: str, dest: str, title: str, path: Path) -> None:
    figure = Figure(figsize=(6.2, 2.4 * len(nodes)), facecolor="white", layout="constrained")
    axes = figure.subplots(len(nodes), 1, sharex=True, squeeze=False)[:, 0]
    for ax, node_id in zip(axes, nodes):
        for key, result in runs.items():
            x, y = series(result, node_id)
            ax.step(x, y, where="post", color=COLORS[key], lw=1.6, label=LABELS[key],
                    linestyle=STYLES.get(key, "-"))
        ax.axhline(INF, color="#888888", lw=0.8, linestyle="--")
        ax.axvline(0, color="#A02128", lw=0.8, linestyle=":")
        ax.set_ylabel(f"Chi phí {node_id} → {dest}")
        ax.set_ylim(0, INF + 1)
        ax.grid(alpha=0.3)
    axes[-1].set_xlabel("Round (0 = round liên kết bị đứt)")
    axes[0].legend(fontsize=8, loc="lower right")
    figure.suptitle(title, fontsize=13, fontweight="bold")
    save(figure, path, title)


def draw_summary(path: Path) -> None:
    variants = ["plain", "split_horizon", "poison_reverse",
                "plain+triggered", "split_horizon+triggered", "poison_reverse+triggered"]
    short = ["DV", "SH", "PR", "DV+trig", "SH+trig", "PR+trig", "LS"]
    figure = Figure(figsize=(7.2, 5.0), facecolor="white", layout="constrained")
    axes = figure.subplots(2, 1, sharex=True)
    width = 0.38
    for i in range(len(CASES)):
        results = [run_case(i, v, T=3) for v in variants] + [run_case(i, "ls")]
        xs = [k + (i - 0.5) * width for k in range(len(results))]
        color = ["#34445A", "#0072B2"][i]
        label = ["Chuỗi A–B–C", "Vòng 3 nút + nút đuôi"][i]
        axes[0].bar(xs, [r.rounds for r in results], width, color=color, label=label)
        axes[1].bar(xs, [r.messages for r in results], width, color=color, label=label)
    axes[0].set_ylabel("Số round hội tụ")
    axes[1].set_ylabel("Số message")
    axes[1].set_xticks(range(len(short)), short)
    axes[0].legend(fontsize=8)
    for ax in axes:
        ax.grid(axis="y", alpha=0.3)
    title = "S4: số round và số message sau khi đứt liên kết (T = 3)"
    figure.suptitle(title, fontsize=12, fontweight="bold")
    save(figure, path, title)


def main() -> None:
    parser = ArgumentParser(description="Draw the S4 count-to-infinity figures.")
    parser.add_argument("--output-dir", type=Path, default=Path("plots/figures"))
    output = parser.parse_args().output_dir
    output.mkdir(parents=True, exist_ok=True)

    chain_runs = {v: run_case(0, v) for v in ["plain", "split_horizon", "poison_reverse", "ls"]}
    chain_runs["plain T=3"] = run_case(0, "plain", T=3)
    draw_cost(chain_runs, "AB", "C", "Chuỗi A–B–C, đứt B–C", output / "s4-chain-cost.pdf")

    # tren vong 3 nut, SH/PR chi con dem len vo cung khi bat triggered
    variants = ["plain", "split_horizon", "poison_reverse"]
    loop_runs = {v: run_case(1, v + "+triggered") for v in variants}
    loop_runs["ls"] = run_case(1, "ls")
    draw_cost(loop_runs, "ABC", "D", "Vòng A–B–C có nút đuôi D, đứt C–D (bật triggered)",
              output / "s4-loop-cost.pdf")

    draw_summary(output / "s4-summary.pdf")


if __name__ == "__main__":
    main()
