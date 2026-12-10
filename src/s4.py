import csv
from argparse import ArgumentParser
from dataclasses import dataclass, field
from pathlib import Path

from src.core import Message, Node, Simulator
from src.dv import DVNode
from src.ls import LinkStateNode
from src.topology import Topology, chain

INF = 16

# ten bien the -> (split_horizon, poison_reverse, triggered)
VARIANTS = {
    "plain": (False, False, False),
    "split_horizon": (True, False, False),
    "poison_reverse": (False, True, False),
    "plain+triggered": (False, False, True),
    "split_horizon+triggered": (True, False, True),
    "poison_reverse+triggered": (False, True, True),
    "ls": (False, False, False),
}

LOG_HEADER = ["topology", "variant", "T", "phases", "round", "node", "dest", "cost", "next_hop"]


def triangle_with_tail(cost: int = 1) -> Topology:
    # vong A-B-C, D chi noi vao C
    graph = chain(("A", "B", "C", "D"), cost)
    graph["A"]["C"] = graph["C"]["A"] = cost
    return graph


# (ten topo, ham tao topo, link bi cat, dich)
CASES = [
    ("chain", chain, ("B", "C"), "C"),
    ("triangle_with_tail", triangle_with_tail, ("C", "D"), "D"),
]


class PhasedDVNode(DVNode):
    # DVNode gui khi t % period == 0, o day cho moi nut lech di `phase` round
    def __init__(self, node_id: str, all_nodes: list[str], inf: int, *, phase: int = 0,
                 **kwargs: bool | int) -> None:
        super().__init__(node_id, all_nodes, inf, **kwargs)
        self.phase = phase

    def on_tick(self, t: int) -> list[Message]:
        return self.advertise() if (t - self.phase) % self.period == 0 else []


@dataclass
class S4Result:
    topology: str
    variant: str
    T: int
    phases: dict[str, int]
    rounds: int
    messages: int
    entries: int
    # moi dong: (round tinh tu su kien, node, cost, next_hop)
    log: list[tuple[int, str, int, str | None]] = field(default_factory=list)


def make_nodes(
    topology: Topology, variant: str, *, T: int, phases: dict[str, int], inf: int
) -> list[Node]:
    if variant not in VARIANTS:
        raise ValueError(f"Unknown variant {variant!r}")
    if variant == "ls":
        return [LinkStateNode(node_id, inf=inf, node_ids=list(topology)) for node_id in topology]

    split_horizon, poison_reverse, triggered = VARIANTS[variant]
    return [
        PhasedDVNode(
            node_id, list(topology), inf, phase=phases.get(node_id, 0), period=T,
            split_horizon=split_horizon, poison_reverse=poison_reverse, triggered=triggered,
        )
        for node_id in topology
    ]


def run_until_converged(sim: Simulator, min_round: int, limit: int) -> int:
    for _ in range(limit):
        sim.step()
        if sim.round >= min_round and sim.convergence_rounds is not None:
            return sim.convergence_rounds
    raise RuntimeError(f"No convergence after {limit} rounds")


def run_s4(
    topology: Topology,
    cut: tuple[str, str],
    dest: str,
    variant: str,
    *,
    T: int = 1,
    phases: dict[str, int] | None = None,
    inf: int = INF,
    limit: int = 500,
    name: str = "",
) -> S4Result:
    phases = phases or {}
    u, v = cut
    if v not in topology.get(u, {}):
        raise ValueError(f"No link {u!r}-{v!r} in topology")
    if dest not in topology:
        raise ValueError(f"Unknown destination {dest!r}")
    for node_id, phase in phases.items():
        if node_id not in topology or type(phase) is not int or not 0 <= phase < T:
            raise ValueError(f"Bad phase for node {node_id!r}")

    sim = Simulator(topology, make_nodes(topology, variant, T=T, phases=phases, inf=inf), T=T)
    run_until_converged(sim, 0, limit)

    messages_before, entries_before = sim.messages, sim.entries
    event_round = sim.round + 1
    log = snapshot(sim, dest, -1, inf)  # trang thai truoc khi dut
    sim.schedule_event(event_round, "down", u, v)

    # khong dung run_until_converged o day vi can ghi log sau moi round
    for _ in range(limit):
        sim.step()
        log += snapshot(sim, dest, sim.round - event_round, inf)
        if sim.convergence_rounds is not None:
            break
    else:
        raise RuntimeError(f"No convergence after {limit} rounds")

    return S4Result(
        name, variant, T, dict(phases), sim.convergence_rounds,
        sim.messages - messages_before, sim.entries - entries_before, log,
    )


def snapshot(
    sim: Simulator, dest: str, round_no: int, inf: int
) -> list[tuple[int, str, int, str | None]]:
    rows = []
    for node_id, node in sim.nodes.items():
        if node_id != dest:
            cost, next_hop = node.table.get(dest, (inf, None))
            rows.append((round_no, node_id, min(cost, inf), next_hop))
    return rows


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
    # cac round ma bang dinh tuyen co vong lap
    by_round: dict[int, dict[str, str | None]] = {}
    for round_no, node_id, _, next_hop in result.log:
        by_round.setdefault(round_no, {})[node_id] = next_hop
    return [r for r, hops in sorted(by_round.items()) if has_loop(hops)]


def phases_text(phases: dict[str, int]) -> str:
    return ";".join(f"{node_id}={phase}" for node_id, phase in sorted(phases.items()))


def write_round_log(results: list[S4Result], path: Path, dests: dict[str, str]) -> None:
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(LOG_HEADER)
        for res in results:
            for round_no, node_id, cost, next_hop in res.log:
                writer.writerow([
                    res.topology, res.variant, res.T, phases_text(res.phases),
                    round_no, node_id, dests[res.topology], cost, next_hop or "",
                ])


def run_all(settings: list[tuple[int, dict[str, int]]]) -> list[S4Result]:
    results = []
    for name, make_topology, cut, dest in CASES:
        topology = make_topology()
        for T, phases in settings:
            for variant in VARIANTS:
                if variant == "ls" and T != settings[0][0]:
                    continue  # LS khong co T, chi chay 1 lan
                used = {k: p for k, p in phases.items() if k in topology}
                results.append(
                    run_s4(topology, cut, dest, variant, T=T, phases=used, name=name)
                )
    return results


# T = 1 thi khong co lech pha; T = 3 thi cho cac nut gui lech nhau
SETTINGS = [(1, {}), (3, {"A": 0, "B": 1, "C": 2, "D": 0})]


def main() -> None:
    parser = ArgumentParser(description="Run scenario S4 (count-to-infinity).")
    parser.add_argument("--output-dir", type=Path, default=Path("results"))
    output = parser.parse_args().output_dir
    output.mkdir(parents=True, exist_ok=True)

    results = run_all(SETTINGS)
    dests = {name: dest for name, _, _, dest in CASES}
    write_round_log(results, output / "s4_rounds.csv", dests)

    header = ["topology", "variant", "T", "rounds", "msgs", "entries", "loop"]
    print(f"{header[0]:<20}{header[1]:<26}" + "".join(f"{h:>8}" for h in header[2:]))
    for res in results:
        numbers = [res.T, res.rounds, res.messages, res.entries, len(loop_rounds(res))]
        print(f"{res.topology:<20}{res.variant:<26}" + "".join(f"{x:>8}" for x in numbers))


if __name__ == "__main__":
    main()
