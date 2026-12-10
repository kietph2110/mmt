"""Kịch bản S4: count-to-infinity.

Cho mạng hội tụ, ngắt một liên kết rồi ghi chi phí và next hop đến đích theo từng
round cho đến khi hội tụ lại. Chạy DV thường, split horizon, poison reverse (tắt và
bật triggered update) và LS trên cùng kịch bản.
"""

import csv
from argparse import ArgumentParser
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from pathlib import Path

from src.core import Node, Simulator
from src.dv import DVNode
from src.ls import LinkStateNode
from src.topology import Topology, chain

INF = 16
TRIANGLE_INF = 20

# Tên biến thể DV -> cờ truyền vào DVNode.
DV_VARIANTS: dict[str, dict[str, bool]] = {
    "plain": {},
    "split_horizon": {"split_horizon": True},
    "poison_reverse": {"poison_reverse": True},
    "plain+triggered": {"triggered": True},
    "split_horizon+triggered": {"split_horizon": True, "triggered": True},
    "poison_reverse+triggered": {"poison_reverse": True, "triggered": True},
}
LS_VARIANT = "ls"
VARIANTS = (*DV_VARIANTS, LS_VARIANT)

# Mỗi phần tử là (T, pha gửi định kỳ của từng node). T = 1 thì không thể lệch pha.
Setting = tuple[int, dict[str, int]]
SETTINGS: list[Setting] = [(1, {}), (3, {"A": 0, "B": 1, "C": 2, "D": 0})]

LOG_HEADER = ["topology", "variant", "T", "phases", "round", "node", "dest", "cost", "next_hop"]
SUMMARY_HEADER = ["topology", "variant", "T", "phases", "rounds", "messages", "entries", "loop_rounds"]
LOG_FILE = "s4_rounds.csv"
SUMMARY_FILE = "s4_summary.csv"

# (round tính từ round đứt liên kết, node, chi phí đến đích, next hop). Round -1 là
# trạng thái đã hội tụ ngay trước khi đứt.
LogRow = tuple[int, str, int, str | None]


def triangle_with_tail(cost: int = 1) -> Topology:
    # A đến D qua B trước khi đứt C–D, để C có thể học lại đường qua A.
    graph = chain(("A", "B", "C", "D"), cost)
    graph["A"]["C"] = graph["C"]["A"] = 3 * cost
    return graph


@dataclass(frozen=True)
class S4Case:
    name: str
    topology: Topology
    cut: tuple[str, str]
    dest: str
    inf: int

    def __post_init__(self) -> None:
        u, v = self.cut
        if v not in self.topology.get(u, {}):
            raise ValueError(f"No link {u!r}-{v!r} in topology")
        if self.dest not in self.topology:
            raise ValueError(f"Unknown destination {self.dest!r}")


CHAIN_CASE = S4Case("chain", chain(), ("B", "C"), "C", INF)
TRIANGLE_CASE = S4Case("triangle_with_tail", triangle_with_tail(), ("C", "D"), "D", TRIANGLE_INF)
CASES = (CHAIN_CASE, TRIANGLE_CASE)


@dataclass
class S4Result:
    topology: str
    variant: str
    T: int
    phases: dict[str, int]
    dest: str
    rounds: int
    messages: int
    entries: int
    log: list[LogRow] = field(default_factory=list)


def make_nodes(case: S4Case, variant: str, *, T: int, phases: dict[str, int]) -> list[Node]:
    node_ids = sorted(case.topology)
    if variant == LS_VARIANT:
        return [LinkStateNode(n, inf=case.inf, node_ids=node_ids) for n in node_ids]
    flags = DV_VARIANTS[variant]
    return [
        DVNode(n, node_ids, case.inf, period=T, phase=phases.get(n, 0), **flags)
        for n in node_ids
    ]


def run_until_converged(
    sim: Simulator, limit: int, after_step: Callable[[], None] = lambda: None
) -> int:
    for _ in range(limit):
        sim.step()
        after_step()
        if sim.convergence_rounds is not None:
            return sim.convergence_rounds
    raise RuntimeError(f"No convergence after {limit} rounds")


def snapshot(sim: Simulator, case: S4Case, round_no: int) -> list[LogRow]:
    rows = []
    for node_id, node in sim.nodes.items():
        if node_id != case.dest:
            cost, next_hop = node.table.get(case.dest, (case.inf, None))
            rows.append((round_no, node_id, min(cost, case.inf), next_hop))
    return rows


def run_s4(
    case: S4Case,
    variant: str,
    *,
    T: int = 1,
    phases: dict[str, int] | None = None,
    limit: int = 500,
) -> S4Result:
    phases = dict(phases or {})
    if variant not in VARIANTS:
        raise ValueError(f"Unknown variant {variant!r}")
    for node_id, phase in phases.items():
        if node_id not in case.topology or type(phase) is not int or not 0 <= phase < T:
            raise ValueError(f"Bad phase for node {node_id!r}")

    sim = Simulator(case.topology, make_nodes(case, variant, T=T, phases=phases), T=T)
    run_until_converged(sim, limit)

    messages_before, entries_before = sim.messages, sim.entries
    event_round = sim.round + 1
    sim.schedule_event(event_round, "down", *case.cut)
    log = snapshot(sim, case, -1)
    rounds = run_until_converged(
        sim, limit, lambda: log.extend(snapshot(sim, case, sim.round - event_round))
    )

    return S4Result(
        topology=case.name,
        variant=variant,
        T=T,
        phases=phases,
        dest=case.dest,
        rounds=rounds,
        messages=sim.messages - messages_before,
        entries=sim.entries - entries_before,
        log=log,
    )


def run_all(settings: Iterable[Setting] = SETTINGS) -> list[S4Result]:
    # LS không có pha gửi định kỳ nên chỉ chạy một lần cho mỗi T, dùng cùng ngưỡng 2T.
    results = []
    for case in CASES:
        ls_periods: set[int] = set()
        for T, phases in settings:
            used = {n: p for n, p in phases.items() if n in case.topology}
            results += [run_s4(case, v, T=T, phases=used) for v in DV_VARIANTS]
            if T not in ls_periods:
                ls_periods.add(T)
                results.append(run_s4(case, LS_VARIANT, T=T))
    return results


def has_loop(next_hops: dict[str, str | None]) -> bool:
    for start in next_hops:
        seen = set()
        node = start
        while node is not None and node in next_hops:
            if node in seen:
                return True
            seen.add(node)
            node = next_hops[node]
    return False


def loop_rounds(result: S4Result) -> list[int]:
    # Các round mà next hop đến đích tạo thành vòng lặp.
    by_round: dict[int, dict[str, str | None]] = {}
    for round_no, node_id, _, next_hop in result.log:
        by_round.setdefault(round_no, {})[node_id] = next_hop
    return [r for r, hops in sorted(by_round.items()) if has_loop(hops)]


def phases_text(phases: dict[str, int]) -> str:
    return ";".join(f"{node_id}={phase}" for node_id, phase in sorted(phases.items()))


def parse_phases(text: str) -> dict[str, int]:
    pairs = (item.split("=") for item in text.split(";") if item)
    return {node_id: int(phase) for node_id, phase in pairs}


def write_results(results: list[S4Result], output_dir: Path) -> None:
    with (output_dir / LOG_FILE).open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(LOG_HEADER)
        for res in results:
            key = [res.topology, res.variant, res.T, phases_text(res.phases)]
            for round_no, node_id, cost, next_hop in res.log:
                writer.writerow([*key, round_no, node_id, res.dest, cost, next_hop or ""])

    with (output_dir / SUMMARY_FILE).open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(SUMMARY_HEADER)
        for res in results:
            writer.writerow([
                res.topology, res.variant, res.T, phases_text(res.phases),
                res.rounds, res.messages, res.entries, len(loop_rounds(res)),
            ])


def read_results(input_dir: Path) -> list[S4Result]:
    # Đọc lại kết quả do write_results ghi, theo thứ tự trong file tóm tắt.
    logs: dict[tuple[str, str, str, str], list[LogRow]] = {}
    dests: dict[tuple[str, str, str, str], str] = {}
    with (input_dir / LOG_FILE).open(newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            key = (row["topology"], row["variant"], row["T"], row["phases"])
            dests[key] = row["dest"]
            logs.setdefault(key, []).append(
                (int(row["round"]), row["node"], int(row["cost"]), row["next_hop"] or None)
            )

    results = []
    with (input_dir / SUMMARY_FILE).open(newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            key = (row["topology"], row["variant"], row["T"], row["phases"])
            results.append(S4Result(
                topology=row["topology"],
                variant=row["variant"],
                T=int(row["T"]),
                phases=parse_phases(row["phases"]),
                dest=dests[key],
                rounds=int(row["rounds"]),
                messages=int(row["messages"]),
                entries=int(row["entries"]),
                log=logs[key],
            ))
    return results


def main() -> None:
    parser = ArgumentParser(description="Run scenario S4 (count-to-infinity).")
    parser.add_argument("--output-dir", type=Path, default=Path("results"))
    output = parser.parse_args().output_dir
    output.mkdir(parents=True, exist_ok=True)

    results = run_all()
    write_results(results, output)

    print(f"{'topology':<20}{'variant':<26}{'T':>4}{'rounds':>8}{'msgs':>8}{'entries':>8}{'loop':>6}")
    for res in results:
        print(
            f"{res.topology:<20}{res.variant:<26}{res.T:>4}{res.rounds:>8}"
            f"{res.messages:>8}{res.entries:>8}{len(loop_rounds(res)):>6}"
        )


if __name__ == "__main__":
    main()
