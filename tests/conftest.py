import pytest

from src.topology import Topology


@pytest.fixture
def five_node_topology() -> Topology:
    edges = {
        ("A", "B"): 1,
        ("A", "C"): 4,
        ("B", "C"): 2,
        ("B", "D"): 5,
        ("C", "D"): 1,
        ("D", "E"): 3,
    }
    graph: Topology = {node_id: {} for node_id in "ABCDE"}
    for (u, v), cost in edges.items():
        graph[u][v] = graph[v][u] = cost
    return graph
