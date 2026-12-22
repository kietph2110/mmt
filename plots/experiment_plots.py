from __future__ import annotations

from argparse import ArgumentParser
from pathlib import Path

import numpy as np
import pandas as pd
from matplotlib import rc_context
from matplotlib.figure import Figure


def summarize(df: pd.DataFrame, group_cols: list[str]) -> pd.DataFrame:
    return df.groupby(group_cols, as_index=False, dropna=False).agg(
        rounds_mean=("rounds", "mean"),
        rounds_std=("rounds", "std"),
        messages_mean=("messages", "mean"),
        messages_std=("messages", "std"),
        entries_mean=("entries", "mean"),
        entries_std=("entries", "std"),
        correct_mean=("correct_ratio", "mean"),
        cost_mean=("avg_cost", "mean"),
        cost_std=("avg_cost", "std"),
        hops_mean=("avg_hops", "mean"),
        hops_std=("avg_hops", "std"),
    )


def save_figure(figure: Figure, stem: Path) -> None:
    title = figure.get_suptitle()
    with rc_context({"pdf.fonttype": 42}):
        figure.savefig(stem.with_suffix(".pdf"), metadata={"Title": title, "CreationDate": None})
        figure.savefig(stem.with_suffix(".png"), dpi=300)


def plot_s1(df: pd.DataFrame, out_dir: Path) -> None:
    sub = df[(df["scenario"] == "S1") & (df["cost_mode"] == "1-10")]
    stats = summarize(sub, ["n", "protocol"])
    n_vals = sorted(stats["n"].unique())
    x = np.arange(len(n_vals))
    width = 0.35

    dv = stats[stats["protocol"] == "DV"].sort_values("n")
    ls = stats[stats["protocol"] == "LS"].sort_values("n")

    fig = Figure(figsize=(10.5, 4.2), facecolor="white", layout="constrained")
    ax_r, ax_m = fig.subplots(1, 2)

    ax_r.bar(x - width / 2, dv["rounds_mean"], width, yerr=dv["rounds_std"], capsize=4,
             color="#34445A", label="DV (SH + Triggered)")
    ax_r.bar(x + width / 2, ls["rounds_mean"], width, yerr=ls["rounds_std"], capsize=4,
             color="#0072B2", label="Link State (LS)")
    ax_r.set_title("Số vòng hội tụ ban đầu")
    ax_r.set_xlabel("Số node n")
    ax_r.set_ylabel("Số vòng hội tụ (vòng)")
    ax_r.set_xticks(x, [str(v) for v in n_vals])
    ax_r.grid(axis="y", alpha=0.3)
    ax_r.legend(fontsize=8)

    ax_m.bar(x - width / 2, dv["messages_mean"], width, yerr=dv["messages_std"], capsize=4,
             color="#34445A", label="DV (SH + Triggered)")
    ax_m.bar(x + width / 2, ls["messages_mean"], width, yerr=ls["messages_std"], capsize=4,
             color="#0072B2", label="Link State (LS)")
    ax_m.set_title("Tổng số message khởi tạo")
    ax_m.set_xlabel("Số node n")
    ax_m.set_ylabel("Số lượng message (bản tin)")
    ax_m.set_xticks(x, [str(v) for v in n_vals])
    ax_m.grid(axis="y", alpha=0.3)
    ax_m.legend(fontsize=8)

    fig.suptitle("S1: Hội tụ ban đầu theo kích thước mạng (chi phí 1–10, 20 seed)",
                 fontsize=12, fontweight="bold")
    save_figure(fig, out_dir / "s1-convergence-messages")


def plot_s2(df: pd.DataFrame, out_dir: Path) -> None:
    sub = df[df["scenario"] == "S2"]
    stats = summarize(sub, ["k", "protocol"])
    dv = stats[stats["protocol"] == "DV"].sort_values("k")
    ls = stats[stats["protocol"] == "LS"].sort_values("k")

    fig = Figure(figsize=(10.5, 4.2), facecolor="white", layout="constrained")
    ax_r, ax_m = fig.subplots(1, 2)

    ax_r.errorbar(dv["k"], dv["rounds_mean"], yerr=dv["rounds_std"], marker="o", capsize=4,
                  color="#34445A", label="DV (SH + Triggered)")
    ax_r.errorbar(ls["k"], ls["rounds_mean"], yerr=ls["rounds_std"], marker="s", capsize=4,
                  color="#0072B2", label="Link State (LS)")
    ax_r.set_title("Tổng số vòng hội tụ tích lũy")
    ax_r.set_xlabel("Số lần thay đổi liên kết k (lần)")
    ax_r.set_ylabel("Số vòng hội tụ (vòng)")
    ax_r.set_xticks(dv["k"])
    ax_r.grid(alpha=0.3)
    ax_r.legend(fontsize=8)

    ax_m.errorbar(dv["k"], dv["messages_mean"], yerr=dv["messages_std"], marker="o", capsize=4,
                  color="#34445A", label="DV (SH + Triggered)")
    ax_m.errorbar(ls["k"], ls["messages_mean"], yerr=ls["messages_std"], marker="s", capsize=4,
                  color="#0072B2", label="Link State (LS)")
    ax_m.set_title("Tổng số message tích lũy")
    ax_m.set_xlabel("Số lần thay đổi liên kết k (lần)")
    ax_m.set_ylabel("Số lượng message (bản tin)")
    ax_m.set_xticks(dv["k"])
    ax_m.grid(alpha=0.3)
    ax_m.legend(fontsize=8)

    fig.suptitle("S2: Thích nghi khi đứt và nối k liên kết (n = 20, chi phí 1–10, 20 seed)",
                 fontsize=12, fontweight="bold")
    save_figure(fig, out_dir / "s2-topology-changes")


def plot_s3(df: pd.DataFrame, out_dir: Path) -> None:
    sub = df[(df["scenario"] == "S3_down") & (df["protocol"] == "DV")].copy()
    sub["T_int"] = sub["T"].astype(int)
    stats = summarize(sub, ["T_int", "variant"])

    dv_per = stats[stats["variant"] == "split_horizon"].sort_values("T_int")
    dv_trg = stats[stats["variant"] == "split_horizon+triggered"].sort_values("T_int")

    fig = Figure(figsize=(10.5, 4.2), facecolor="white", layout="constrained")
    ax_r, ax_m = fig.subplots(1, 2)

    ax_r.errorbar(dv_per["T_int"], dv_per["rounds_mean"], yerr=dv_per["rounds_std"],
                  marker="o", capsize=4, color="#E69F00", label="DV định kỳ (SH)")
    ax_r.errorbar(dv_trg["T_int"], dv_trg["rounds_mean"], yerr=dv_trg["rounds_std"],
                  marker="^", capsize=4, color="#34445A", label="DV + Triggered (SH)")
    ax_r.set_title("Số vòng hội tụ khi đứt 1 liên kết")
    ax_r.set_xlabel("Chu kỳ cập nhật T (vòng)")
    ax_r.set_ylabel("Số vòng hội tụ (vòng)")
    ax_r.set_xticks(dv_per["T_int"])
    ax_r.grid(alpha=0.3)
    ax_r.legend(fontsize=8)

    ax_m.errorbar(dv_per["T_int"], dv_per["messages_mean"], yerr=dv_per["messages_std"],
                  marker="o", capsize=4, color="#E69F00", label="DV định kỳ (SH)")
    ax_m.errorbar(dv_trg["T_int"], dv_trg["messages_mean"], yerr=dv_trg["messages_std"],
                  marker="^", capsize=4, color="#34445A", label="DV + Triggered (SH)")
    ax_m.set_title("Số message phát sinh khi đứt 1 liên kết")
    ax_m.set_xlabel("Chu kỳ cập nhật T (vòng)")
    ax_m.set_ylabel("Số lượng message (bản tin)")
    ax_m.set_xticks(dv_per["T_int"])
    ax_m.grid(alpha=0.3)
    ax_m.legend(fontsize=8)

    fig.suptitle("S3: Ảnh hưởng chu kỳ cập nhật T của DV (n = 20, chi phí 1–10, 20 seed)",
                 fontsize=12, fontweight="bold")
    save_figure(fig, out_dir / "s3-update-period")


def plot_cost_hops(df: pd.DataFrame, out_dir: Path) -> None:
    """Vẽ chi phí và số chặng trung bình của tuyến sau khi hội tụ (S1 theo n, S2 theo k)."""
    configs = [
        ("S1", "n", "Số node n", "s1-cost-hops",
         "S1: Chi phí và số chặng của tuyến sau hội tụ (chi phí 1–10, 20 seed)", "1-10"),
        ("S2", "k", "Số lần thay đổi liên kết k (lần)", "s2-cost-hops",
         "S2: Chi phí và số chặng của tuyến sau k thay đổi (n = 20, chi phí 1–10, 20 seed)", None),
    ]
    for scenario, key, xlabel, stem, title, cost_mode in configs:
        sub = df[df["scenario"] == scenario]
        if cost_mode is not None:
            sub = sub[sub["cost_mode"] == cost_mode]
        if sub.empty:
            continue
        stats = summarize(sub, [key, "protocol"])
        dv = stats[stats["protocol"] == "DV"].sort_values(key)
        ls = stats[stats["protocol"] == "LS"].sort_values(key)
        xs = sorted(stats[key].unique())
        x = np.arange(len(xs))
        width = 0.35

        fig = Figure(figsize=(10.5, 4.2), facecolor="white", layout="constrained")
        ax_c, ax_h = fig.subplots(1, 2)
        for ax, col, ylabel, heading in (
            (ax_c, "cost", "Chi phí tuyến trung bình (đơn vị chi phí)", "Chi phí tuyến trung bình"),
            (ax_h, "hops", "Số chặng trung bình (chặng)", "Số chặng trung bình"),
        ):
            ax.bar(x - width / 2, dv[col + "_mean"], width, yerr=dv[col + "_std"], capsize=4,
                   color="#34445A", label="DV (SH + Triggered)")
            ax.bar(x + width / 2, ls[col + "_mean"], width, yerr=ls[col + "_std"], capsize=4,
                   color="#0072B2", label="Link State (LS)")
            ax.set_title(heading)
            ax.set_xlabel(xlabel)
            ax.set_ylabel(ylabel)
            ax.set_xticks(x, [str(int(v)) for v in xs])
            ax.grid(axis="y", alpha=0.3)
            ax.legend(fontsize=8)
        fig.suptitle(title, fontsize=12, fontweight="bold")
        save_figure(fig, out_dir / stem)


def main() -> None:
    parser = ArgumentParser(description="Plot S1–S3 results and print summary tables.")
    parser.add_argument("--input", type=Path, default=Path("results/experiments_s1_s3.csv"))
    parser.add_argument("--output-dir", type=Path, default=Path("plots/figures"))
    args = parser.parse_args()

    df = pd.read_csv(args.input)
    args.output_dir.mkdir(parents=True, exist_ok=True)

    plot_s1(df, args.output_dir)
    plot_s2(df, args.output_dir)
    plot_s3(df, args.output_dir)
    plot_cost_hops(df, args.output_dir)

    summary = summarize(df, ["scenario", "protocol", "variant", "n", "k", "T", "cost_mode"])
    summary_path = args.input.parent / "summary_s1_s3.csv"
    summary.to_csv(summary_path, index=False)
    print(summary.to_string(index=False))


if __name__ == "__main__":
    main()
