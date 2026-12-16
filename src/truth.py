from collections.abc import Mapping
from dataclasses import dataclass

import networkx as nx

from src.core import Node
from src.topology import Topology


@dataclass(frozen=True)
class RouteMetrics:
    correct_ratio: float
    avg_cost: float
    avg_hops: float
    optimal_avg_cost: float
    stretch: float


def live_topology(nodes: Mapping[str, Node]) -> Topology:
    return {node_id: dict(node.neighbors) for node_id, node in nodes.items()}


def dijkstra_all_pairs(topology: Topology) -> dict[str, dict[str, int]]:
    graph = nx.Graph()
    graph.add_nodes_from(topology)
    for u, neighbors in topology.items():
        for v, cost in neighbors.items():
            graph.add_edge(u, v, cost=cost)
    return dict(nx.all_pairs_dijkstra_path_length(graph, weight="cost"))


def evaluate_routing(
    nodes: Mapping[str, Node],
    inf: int,
    topology: Topology | None = None,
) -> RouteMetrics:
    topo = live_topology(nodes) if topology is None else topology
    node_ids = sorted(topo)
    n = len(node_ids)
    if n <= 1:
        return RouteMetrics(1.0, 0.0, 0.0, 0.0, 1.0)

    shortest = dijkstra_all_pairs(topo)
    total_pairs = n * (n - 1)
    correct_pairs = 0
    reachable_valid = 0
    total_cost = 0
    total_hops = 0
    opt_reachable = 0
    opt_total_cost = 0

    for src in node_ids:
        table = nodes[src].table
        sp_src = shortest.get(src, {})
        for dst in node_ids:
            if src == dst:
                continue

            expected = sp_src.get(dst, inf)
            entry = table.get(dst)

            if expected >= inf:
                if entry == (inf, None) or (
                    entry is not None and entry[0] >= inf and entry[1] is None
                ):
                    correct_pairs += 1
                continue

            opt_reachable += 1
            opt_total_cost += expected

            if entry is None:
                continue
            reported_cost, next_hop = entry
            if reported_cost != expected or next_hop is None:
                continue

            curr = src
            visited = {src}
            walk_cost = 0
            hops = 0
            for _ in range(n):
                if curr == dst:
                    break
                curr_entry = nodes[curr].table.get(dst)
                if curr_entry is None:
                    break
                hop = curr_entry[1]
                if hop is None or hop in visited or hop not in topo.get(curr, {}):
                    break
                walk_cost += topo[curr][hop]
                hops += 1
                visited.add(hop)
                curr = hop

            if curr == dst and walk_cost == expected:
                correct_pairs += 1
                reachable_valid += 1
                total_cost += walk_cost
                total_hops += hops

    correct_ratio = correct_pairs / total_pairs
    avg_cost = total_cost / reachable_valid if reachable_valid else 0.0
    avg_hops = total_hops / reachable_valid if reachable_valid else 0.0
    opt_avg_cost = opt_total_cost / opt_reachable if opt_reachable else 0.0
    stretch = avg_cost / opt_avg_cost if opt_avg_cost > 0 else 1.0

    return RouteMetrics(
        correct_ratio=round(correct_ratio, 6),
        avg_cost=round(avg_cost, 4),
        avg_hops=round(avg_hops, 4),
        optimal_avg_cost=round(opt_avg_cost, 4),
        stretch=round(stretch, 4),
    )
