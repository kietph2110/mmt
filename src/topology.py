from collections.abc import Sequence
from itertools import combinations
from math import isfinite
from random import Random


Topology = dict[str, dict[str, int]]


def chain(node_ids: Sequence[str] = ("A", "B", "C"), cost: int = 1) -> Topology:
    if type(cost) is not int or cost <= 0:
        raise ValueError("Link cost must be a positive integer")

    graph: Topology = {node_id: {} for node_id in node_ids}
    if not graph or len(graph) != len(node_ids):
        raise ValueError("A chain requires at least one node and distinct node IDs")

    for u, v in zip(node_ids, node_ids[1:]):
        graph[u][v] = graph[v][u] = cost
    return graph


def triangle(cost: int = 1) -> Topology:
    graph = chain(("A", "B", "C"), cost)
    graph["A"]["C"] = graph["C"]["A"] = cost
    return graph


def random_connected_graph(n: int, average_degree: float, cost_mode: str, seed: int) -> Topology:
    if type(n) is not int or n < 1:
        raise ValueError("Node count must be a positive integer")
    if not isfinite(average_degree) or average_degree < 0:
        raise ValueError("Average degree must be finite and nonnegative")
    if type(seed) is not int:
        raise ValueError("Seed must be an integer")

    max_costs = {"unit": 1, "1-10": 10, "1-100": 100}
    if cost_mode not in max_costs:
        raise ValueError(f"Unknown cost mode {cost_mode!r}")
    max_cost = max_costs[cost_mode]

    target_degree = min(average_degree, n - 1)
    edge_count = max(n - 1, round(n * target_degree / 2))
    rng = Random(seed)
    order = list(range(n))
    rng.shuffle(order)
    edges: set[tuple[int, int]] = set()
    for index in range(1, n):
        u, v = order[index], order[rng.randrange(index)]
        edges.add((min(u, v), max(u, v)))

    extra_edges = edge_count - len(edges)
    if extra_edges:
        candidates = [edge for edge in combinations(range(n), 2) if edge not in edges]
        edges.update(rng.sample(candidates, extra_edges))

    node_ids = [str(index) for index in range(n)]
    graph: Topology = {node_id: {} for node_id in node_ids}
    for u, v in sorted(edges):
        source, destination = node_ids[u], node_ids[v]
        cost = rng.randint(1, max_cost)
        graph[source][destination] = graph[destination][source] = cost
    return graph
