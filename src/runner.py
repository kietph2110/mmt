from __future__ import annotations

import csv
import json
from argparse import ArgumentParser
from dataclasses import dataclass
from pathlib import Path
from random import Random
from typing import Any

import networkx as nx

from src.core import Node, Simulator
from src.dv import DVNode
from src.ls import LinkStateNode
from src.topology import Topology, random_connected_graph
from src.truth import evaluate_routing

CSV_HEADER = [
    "scenario",
    "protocol",
    "variant",
    "n",
    "k",
    "T",
    "cost_mode",
    "seed",
    "rounds",
    "messages",
    "entries",
    "correct_ratio",
    "avg_cost",
    "avg_hops",
]

MAX_COST = {"unit": 1, "1-10": 10, "1-100": 100}
DEFAULT_DEGREE = 3.5

DV_VARIANTS: dict[str, dict[str, bool]] = {
    "plain": {},
    "split_horizon": {"split_horizon": True},
    "poison_reverse": {"poison_reverse": True},
    "plain+triggered": {"triggered": True},
    "split_horizon+triggered": {"split_horizon": True, "triggered": True},
    "poison_reverse+triggered": {"poison_reverse": True, "triggered": True},
}


@dataclass(frozen=True)
class ExperimentSpec:
    scenario: str
    protocol: str
    variant: str
    n: int
    k: int | None
    T: int
    cost_mode: str
    seeds: list[int]
    events: list[list[Any]]
    average_degree: float = DEFAULT_DEGREE


def compute_inf(n: int, cost_mode: str) -> int:
    return n * MAX_COST[cost_mode] + 1


def make_nodes(
    topology: Topology, protocol: str, variant: str, inf: int, period: int
) -> list[Node]:
    node_ids = sorted(topology)
    if protocol == "LS":
        return [LinkStateNode(nid, inf=inf, node_ids=node_ids) for nid in node_ids]
    if protocol == "DV":
        flags = DV_VARIANTS[variant]
        return [DVNode(nid, node_ids, inf, period=period, **flags) for nid in node_ids]
    raise ValueError(f"Unknown protocol {protocol!r}")


def settle(sim: Simulator, min_round: int = 0, limit: int = 2000) -> int:
    for _ in range(limit):
        sim.step()
        if sim.round >= min_round and sim.convergence_rounds is not None:
            return sim.convergence_rounds
    raise RuntimeError(f"Simulation did not converge within {limit} rounds")


def _non_bridge_edges(topology: Topology) -> list[tuple[str, str]]:
    graph = nx.Graph()
    graph.add_nodes_from(topology)
    for u, nbrs in topology.items():
        for v in nbrs:
            if u < v:
                graph.add_edge(u, v)
    bridges = {(min(u, v), max(u, v)) for u, v in nx.bridges(graph)}
    all_edges = sorted(graph.edges())
    non_bridges = [e for e in all_edges if (min(e[0], e[1]), max(e[0], e[1])) not in bridges]
    return non_bridges if non_bridges else all_edges


def run_single_seed(spec: ExperimentSpec, seed: int) -> dict[str, Any]:
    topology = random_connected_graph(spec.n, spec.average_degree, spec.cost_mode, seed)
    inf = compute_inf(spec.n, spec.cost_mode)
    nodes = make_nodes(topology, spec.protocol, spec.variant, inf=inf, period=spec.T)
    sim = Simulator(topology, nodes, T=spec.T)

    init_rounds = settle(sim)

    if spec.k is None and not spec.events:
        rounds, messages, entries = init_rounds, sim.messages, sim.entries
    else:
        rng = Random(seed + 10_000)
        live: Topology = {u: dict(nbrs) for u, nbrs in topology.items()}
        down_costs: dict[tuple[str, str], int] = {}
        rounds = messages = entries = 0

        if spec.events:
            for ev in spec.events:
                if len(ev) == 5:
                    t, action, u, v, cost = ev
                    t = max(int(t), sim.round + 1)
                else:
                    action, u, v, cost = ev
                    t = sim.round + 1
                msg_before, ent_before = sim.messages, sim.entries
                sim.schedule_event(t, action, str(u), str(v), cost)
                rounds += settle(sim, min_round=t)
                messages += sim.messages - msg_before
                entries += sim.entries - ent_before
        else:
            assert spec.k is not None
            for step_idx in range(spec.k):
                t = sim.round + 1
                msg_before, ent_before = sim.messages, sim.entries
                if step_idx % 2 == 0 or not down_costs:
                    candidates = _non_bridge_edges(live)
                    u, v = rng.choice(candidates)
                    down_costs[(u, v)] = live[u].pop(v)
                    live[v].pop(u)
                    sim.schedule_event(t, "down", u, v, None)
                else:
                    u, v = rng.choice(sorted(down_costs))
                    restored = down_costs.pop((u, v))
                    live[u][v] = live[v][u] = restored
                    sim.schedule_event(t, "up", u, v, restored)

                rounds += settle(sim, min_round=t)
                messages += sim.messages - msg_before
                entries += sim.entries - ent_before

    metrics = evaluate_routing(sim.nodes, inf=inf)
    return {
        "scenario": spec.scenario,
        "protocol": spec.protocol,
        "variant": spec.variant,
        "n": spec.n,
        "k": "" if spec.k is None else spec.k,
        "T": "" if spec.protocol == "LS" else spec.T,
        "cost_mode": spec.cost_mode,
        "seed": seed,
        "rounds": rounds,
        "messages": messages,
        "entries": entries,
        "correct_ratio": metrics.correct_ratio,
        "avg_cost": metrics.avg_cost,
        "avg_hops": metrics.avg_hops,
    }


def run_spec(spec: ExperimentSpec) -> list[dict[str, Any]]:
    return [run_single_seed(spec, seed) for seed in spec.seeds]


def _dict_to_spec(data: dict[str, Any]) -> ExperimentSpec:
    return ExperimentSpec(
        scenario=data["scenario"],
        protocol=data["protocol"],
        variant=data["variant"],
        n=int(data["n"]),
        k=None if data.get("k") is None else int(data["k"]),
        T=1 if data.get("T") is None else int(data["T"]),
        cost_mode=data["cost_mode"],
        seeds=[int(s) for s in data["seeds"]],
        events=list(data.get("events", [])),
    )


def load_specs(path: Path) -> list[ExperimentSpec]:
    if path.is_dir():
        specs: list[ExperimentSpec] = []
        for file in sorted(path.glob("*.json")):
            if file.name == "s4.json":
                continue
            specs.extend(load_specs(file))
        return specs
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, list):
        return [_dict_to_spec(item) for item in data]
    return [_dict_to_spec(data)]


def write_csv(rows: list[dict[str, Any]], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_HEADER, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    parser = ArgumentParser(description="Run routing experiments from configs/ and export CSV.")
    parser.add_argument(
        "--config",
        type=Path,
        default=Path("configs"),
        help="Path to a JSON config file or directory (default: configs/)",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("results/experiments_s1_s3.csv"),
        help="Output CSV path",
    )
    args = parser.parse_args()

    specs = load_specs(args.config)
    rows: list[dict[str, Any]] = []
    for spec in specs:
        rows.extend(run_spec(spec))

    write_csv(rows, args.output)
    print(f"Wrote {len(rows)} rows from {args.config} to {args.output}")


if __name__ == "__main__":
    main()
