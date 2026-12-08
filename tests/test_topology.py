import json

import pytest

from src.topology import chain, random_connected_graph, triangle


def test_chain_defaults_to_the_unit_cost_demo() -> None:
    assert chain() == {"A": {"B": 1}, "B": {"A": 1, "C": 1}, "C": {"B": 1}}


def test_chain_preserves_supplied_node_order_and_cost() -> None:
    assert chain(("Z", "X", "Y", "W"), cost=3) == {
        "Z": {"X": 3},
        "X": {"Z": 3, "Y": 3},
        "Y": {"X": 3, "W": 3},
        "W": {"Y": 3},
    }
    assert chain(("only",)) == {"only": {}}


def test_triangle_connects_all_three_pairs() -> None:
    assert triangle(cost=4) == {
        "A": {"B": 4, "C": 4},
        "B": {"A": 4, "C": 4},
        "C": {"A": 4, "B": 4},
    }


@pytest.mark.parametrize("ids", [(), ("A", "A")])
def test_chain_requires_distinct_nodes(ids: tuple[str, ...]) -> None:
    with pytest.raises(ValueError):
        chain(ids)


@pytest.mark.parametrize("cost", [0, -1, True])
def test_fixed_topologies_require_positive_integer_costs(cost: int) -> None:
    with pytest.raises(ValueError):
        chain(cost=cost)
    with pytest.raises(ValueError):
        triangle(cost=cost)


@pytest.mark.parametrize("mode, max_cost", [("unit", 1), ("1-10", 10), ("1-100", 100)])
def test_random_graph_is_connected_with_the_requested_density_and_costs(
    mode: str, max_cost: int
) -> None:
    graph = random_connected_graph(n=20, average_degree=3.5, cost_mode=mode, seed=37)

    assert set(graph) == {str(i) for i in range(20)}
    assert sum(map(len, graph.values())) == 70
    visited = {"0"}
    pending = ["0"]
    while pending:
        node = pending.pop()
        for neighbor, cost in graph[node].items():
            assert neighbor != node
            assert type(cost) is int and 1 <= cost <= max_cost
            assert graph[neighbor][node] == cost
            if neighbor not in visited:
                visited.add(neighbor)
                pending.append(neighbor)
    assert visited == set(graph)
    if mode != "unit":
        assert any(cost > 1 for neighbors in graph.values() for cost in neighbors.values())


def test_same_seed_reproduces_graph_and_costs_byte_for_byte() -> None:
    def generate(seed: int) -> bytes:
        return json.dumps(random_connected_graph(20, 3.5, "1-100", seed)).encode()

    first = generate(7)
    other = generate(8)
    assert generate(7) == first
    assert other != first


@pytest.mark.parametrize("n, average_degree, edges", [(1, 4, 0), (3, 10, 3), (8, 0, 7)])
def test_random_graph_degree_is_bounded_by_feasible_edge_counts(
    n: int, average_degree: float, edges: int
) -> None:
    graph = random_connected_graph(n, average_degree, "unit", seed=0)

    assert len(graph) == n
    assert sum(map(len, graph.values())) == 2 * edges


@pytest.mark.parametrize(
    "n, degree, mode",
    [(0, 2, "unit"), (3, -1, "unit"), (3, float("inf"), "unit"), (3, 2, "unknown")],
)
def test_random_graph_rejects_invalid_parameters(n: int, degree: float, mode: str) -> None:
    with pytest.raises(ValueError):
        random_connected_graph(n, degree, mode, seed=0)


def test_random_graph_requires_an_integer_seed() -> None:
    with pytest.raises(ValueError):
        random_connected_graph(3, 2, "unit", seed=None)
