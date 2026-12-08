from argparse import ArgumentParser
from math import cos, hypot, pi, sin, tau
from pathlib import Path

from matplotlib import rc_context
from matplotlib.figure import Figure
from matplotlib.lines import Line2D

from src.topology import Topology, chain, random_connected_graph, triangle


def _draw_topology(
    topology: Topology,
    positions: dict[str, tuple[float, float]],
    failed_link: tuple[str, str],
    title: str,
    destination: Path,
    *,
    height: float,
    parameters: str = "",
    label_fractions: dict[tuple[str, str], float] | None = None,
) -> None:
    active_color = "#34445A"
    failed_color = "#A02128"
    dash_pattern = (0, (4, 3))
    label_fractions = label_fractions or {}

    figure = Figure(figsize=(6.2, height), facecolor="white")
    ax = figure.subplots()
    top_margin = 0.89 if parameters else 0.72
    figure.subplots_adjust(left=0.08, right=0.92, bottom=0.47 / height, top=1 - top_margin / height)
    ax.set_aspect("equal")
    ax.set_axis_off()

    for u, neighbors in topology.items():
        for v, cost in neighbors.items():
            if u >= v:
                continue
            failed = (u, v) == failed_link
            color = failed_color if failed else active_color
            x1, y1 = positions[u]
            x2, y2 = positions[v]
            ax.plot(
                (x1, x2), (y1, y2), color=color, lw=1.7,
                linestyle=dash_pattern if failed else "-", zorder=1,
            )
            dx, dy = x2 - x1, y2 - y1
            length = hypot(dx, dy)
            fraction = label_fractions.get((u, v), 0.5)
            ax.annotate(
                str(cost), (x1 + fraction * dx, y1 + fraction * dy),
                xytext=(-8 * dy / length, 8 * dx / length), textcoords="offset points",
                ha="center", va="center", fontsize=10, color=color,
                bbox={"boxstyle": "round,pad=0.16", "fc": "white", "ec": "none"},
                zorder=3,
            )

    xs, ys = zip(*positions.values())
    ax.scatter(xs, ys, s=390, facecolor="#EFF4F8", edgecolor=active_color, lw=1.3, zorder=4)
    for node_id, (x, y) in positions.items():
        ax.text(x, y, node_id, ha="center", va="center", fontsize=11,
                fontweight="semibold", color="#1F2B39", zorder=5)
    ax.set_xlim(min(xs) - 0.27, max(xs) + 0.27)
    ax.set_ylim(min(ys) - 0.27, max(ys) + 0.27)

    u, v = failed_link
    failure = f"Liên kết {u}–{v} bị đứt (chi phí ban đầu {topology[u][v]})"
    caption = f"{parameters}\n{failure}" if parameters else failure
    figure.suptitle(title, y=1 - 0.12 / height, va="top", fontsize=15, fontweight="semibold")
    figure.text(0.5, 1 - 0.41 / height, caption, ha="center", va="top", fontsize=10)
    figure.legend(
        handles=[
            Line2D([0], [0], color=active_color, lw=1.7, label="Liên kết hoạt động"),
            Line2D([0], [0], color=failed_color, lw=1.7,
                   linestyle=dash_pattern, label="Liên kết bị đứt"),
        ],
        loc="lower center", bbox_to_anchor=(0.5, 0.09 / height),
        ncol=2, frameon=False, fontsize=9, handlelength=2.5,
    )

    with rc_context({"pdf.fonttype": 42}):
        figure.savefig(destination, metadata={"Title": title, "CreationDate": None})


def main() -> None:
    parser = ArgumentParser(description="Draw the three topology figures for report section 3.5.")
    parser.add_argument("--output-dir", type=Path, default=Path("plots/figures"))
    output = parser.parse_args().output_dir
    output.mkdir(parents=True, exist_ok=True)

    _draw_topology(
        chain(), {"A": (-1.0, 0.0), "B": (0.0, 0.0), "C": (1.0, 0.0)},
        ("B", "C"), "Chuỗi A–B–C", output / "chain.pdf", height=2.1,
    )
    _draw_topology(
        triangle(), {"A": (0.0, 0.88), "B": (-1.0, -0.65), "C": (1.0, -0.65)},
        ("B", "C"), "Vòng ba nút", output / "triangle.pdf", height=3.0,
    )

    seed = 7
    topology = random_connected_graph(n=8, average_degree=3, cost_mode="1-10", seed=seed)
    order = ("0", "3", "1", "6", "2", "4", "5", "7")
    angles = [pi / 2 - tau * index / len(order) for index in range(len(order))]
    positions = {node: (cos(angle), sin(angle)) for node, angle in zip(order, angles)}
    failed_link = min((u, v) for u, neighbors in topology.items() for v in neighbors if u < v)
    _draw_topology(
        topology, positions, failed_link, "Đồ thị ngẫu nhiên liên thông",
        output / "random-seed-7.pdf", height=4.6,
        parameters=f"8 nút · Bậc trung bình 3 · Chi phí 1–10 · Seed {seed}",
        label_fractions={("2", "7"): 0.68, ("3", "6"): 0.65},
    )


if __name__ == "__main__":
    main()
