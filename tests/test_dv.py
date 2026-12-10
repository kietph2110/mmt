import random

import networkx as nx
import pytest

from src.core import Message, Simulator
from src.dv import DVNode
from src.ls import LinkStateNode
from src.topology import Topology, random_connected_graph

INF = 16
CHAIN = {("A", "B"): 1, ("B", "C"): 1}
DOWN_BC = [(10, "down", "B", "C")]          # (vòng, loại, u, v[, cost])


# ---------- hàm hỗ trợ ----------
def build(edges, inf=INF, T=1, **flags):
    topo = {}
    for (a, b), c in edges.items():
        topo.setdefault(a, {})[b] = c
        topo.setdefault(b, {})[a] = c
    return build_topology(topo, inf, T, **flags)


def build_topology(topology: Topology, inf: int, period: int, **flags: bool) -> Simulator:
    nodes = [DVNode(node_id, topology, inf, period=period, **flags) for node_id in topology]
    return Simulator(topology, nodes, T=period)


def run(sim, events=(), max_rounds=400):
    """Chạy tới khi hội tụ (và đã qua mọi sự kiện). Trả về history[t] = bảng mọi nút."""
    for ev in events:
        sim.schedule_event(*ev)
    last_event = max((ev[0] for ev in events), default=0)
    snap = lambda: {nid: dict(n.table) for nid, n in sim.nodes.items()}
    history = []
    sim.step()
    history.append(snap())
    while sim.round < max_rounds:
        if sim.round >= last_event and sim.convergence_rounds is not None:
            break
        sim.step()
        history.append(snap())
    assert sim.round >= last_event and sim.convergence_rounds is not None, (
        f"did not converge by round {max_rounds}"
    )
    return history


def settle(sim: Simulator, min_round: int = 0) -> None:
    for _ in range(2500):
        sim.step()
        if sim.round >= min_round and sim.convergence_rounds is not None:
            return
    raise AssertionError(f"did not converge by round {sim.round}")


def apply_event(sim: Simulator, action: str, u: str, v: str, cost: int | None) -> None:
    t = sim.round + 1
    sim.schedule_event(t, action, u, v, cost)
    settle(sim, min_round=t)


def advance_to(sim: Simulator, target: int) -> None:
    while sim.round < target:
        sim.step()


def cost_series(history, nid, dest, start=0):
    return [snap[nid][dest][0] for snap in history[start:]]


def random_edges(seed, n=10):
    rng = random.Random(seed)
    ids = [chr(ord("A") + i) for i in range(n)]
    edges = {}
    for i in range(1, n):                       # cây khung => liên thông
        edges[(ids[rng.randrange(i)], ids[i])] = rng.randint(1, 10)
    for _ in range(n):                          # thêm vài cạnh
        a, b = rng.sample(ids, 2)
        if (a, b) not in edges and (b, a) not in edges:
            edges[(a, b)] = rng.randint(1, 10)
    return edges


def check_routes(sim: Simulator, inf: int) -> None:
    graph = nx.Graph()
    graph.add_nodes_from(sim.nodes)
    for src, node in sim.nodes.items():
        for nbr, cost in node.neighbors.items():
            graph.add_edge(src, nbr, cost=cost)

    for src, distances in nx.all_pairs_dijkstra_path_length(graph, weight="cost"):
        table = sim.nodes[src].table
        destinations = sim.nodes.keys() - {src}
        assert table.keys() - {src} == destinations
        for dst in sorted(destinations):
            expected = distances.get(dst, inf)
            if expected >= inf:
                assert table[dst] == (inf, None), (src, dst)
                continue
            assert table[dst][0] == expected, (src, dst)

            current, total = src, 0
            for _ in destinations:
                if current == dst:
                    break
                node = sim.nodes[current]
                hop = node.table[dst][1]
                assert hop in node.neighbors, (src, dst, current)
                total += node.neighbors[hop]
                current = hop
            assert (current, total) == (dst, expected), (src, dst)


# ---------- kiểm thử ----------
def test_chain_initial_convergence():
    h = run(build(CHAIN))
    final = h[-1]
    assert final["A"]["C"] == (2, "B")   # A tới C: cost 2, next hop B
    assert final["B"]["C"] == (1, "C")
    assert final["C"]["A"] == (2, "B")
    assert final["A"]["A"] == (0, None)  # chính nút: next hop None


@pytest.mark.parametrize("seed", range(100))
def test_matches_oracle(seed: int) -> None:
    topology = random_connected_graph(8, 3.5, "1-10", seed)
    inf = 100
    period = (1, 3, 5, 10)[seed % 4]
    flags = ({}, {"triggered": True}, {"split_horizon": True}, {"poison_reverse": True})[
        seed // 4 % 4
    ]
    sim = build_topology(topology, inf, period, **flags)
    settle(sim)
    check_routes(sim, inf)

    u = min(topology)
    v = min(topology[u])
    original_cost = topology[u][v]
    for action, cost in (("cost", original_cost + 2), ("down", None), ("up", original_cost)):
        apply_event(sim, action, u, v, cost)
        check_routes(sim, inf)


def test_dv_and_ls_on_shared_five_node_topology(five_node_topology: Topology) -> None:
    topology = five_node_topology
    inf, period = 25, 1
    dv = build_topology(topology, inf, period)
    ls = Simulator(
        topology,
        [LinkStateNode(node_id, inf=inf, node_ids=topology) for node_id in topology],
        T=period,
    )

    for sim in (dv, ls):
        settle(sim)
        check_routes(sim, inf)
        for action, u, v, cost in (
            ("cost", "B", "C", 9),
            ("down", "C", "D", None),
            ("up", "C", "D", 1),
        ):
            apply_event(sim, action, u, v, cost)
            check_routes(sim, inf)


def test_unreachable_is_inf_none():
    h = run(build({("A", "B"): 1, ("C", "D"): 1}))
    assert h[-1]["A"]["C"] == (INF, None)
    assert h[-1]["D"]["B"] == (INF, None)


def test_hand_example_5_nodes():
    """Ví dụ tay mục 2.1.6: chi phí từ nút 0 tới 1,2,3,4 là 2,3,4,5 (đều qua nút 1)."""
    edges = {("0", "1"): 2, ("0", "2"): 5, ("1", "2"): 1, ("1", "3"): 4,
             ("2", "3"): 1, ("2", "4"): 3, ("3", "4"): 1}
    h = run(build(edges, inf=10_000, triggered=True))
    assert {d: h[-1]["0"][d] for d in "1234"} == {
        "1": (2, "1"), "2": (3, "1"), "3": (4, "1"), "4": (5, "1")}


def test_count_to_infinity_plain():
    h = run(build(CHAIN), DOWN_BC)
    b_to_c = cost_series(h, "B", "C", start=10)
    assert any(3 <= v < INF for v in b_to_c)   # cost tăng dần: 3, 5, 7, ...
    assert b_to_c[-1] == INF
    assert cost_series(h, "A", "C")[-1] == INF


@pytest.mark.parametrize("flags", [{"split_horizon": True},
                                   {"poison_reverse": True}])
def test_split_horizon_and_poison_reverse_fix_chain(flags):
    h = run(build(CHAIN, **flags), DOWN_BC)
    assert set(cost_series(h, "B", "C", start=10)) == {INF}   # B biết ngay
    finite_a = {v for v in cost_series(h, "A", "C", start=10) if v < INF}
    assert finite_a <= {2}                                    # A không tăng dần


@pytest.mark.parametrize("flags", [{"split_horizon": True},
                                   {"poison_reverse": True}])
def test_split_horizon_fails_on_triangle_with_tail(flags):
    """Giới hạn: tam giác A,B,C + D nối với A, đứt A-D.

    Kết quả phụ thuộc thứ tự xử lý tin trong một vòng (theo ID tăng dần):
    ở đây nút nối với D có ID nhỏ nhất.
    """
    edges = {("A", "B"): 1, ("A", "C"): 1, ("B", "C"): 1, ("A", "D"): 1}
    h = run(build(edges, **flags), [(10, "down", "A", "D")])
    b_to_d = cost_series(h, "B", "D", start=10)
    assert any(2 < v < INF for v in b_to_d)     # vẫn đếm lên dù có split horizon / poison reverse
    assert b_to_d[-1] == INF


def test_link_restore_recovers_original_tables():
    sim = build(CHAIN)
    h = run(sim, [(5, "down", "B", "C"), (30, "up", "B", "C", 1)])
    assert h[-1]["B"]["C"] == (1, "C")
    assert h[-1]["A"]["C"] == (2, "B")


def test_cost_decrease_is_used():
    edges = {("A", "B"): 1, ("B", "C"): 1, ("A", "C"): 5}
    h = run(build(edges, triggered=True), [(5, "cost", "A", "C", 1)])
    assert h[-1]["A"]["C"] == (1, "C")


@pytest.mark.parametrize("backup_link_cost", [1, 2])
def test_uses_cached_backup_in_link_failure_round(backup_link_cost: int) -> None:
    edges = {("S", "A"): 1, ("A", "D"): 1, ("S", "B"): 1, ("B", "D"): backup_link_cost}
    sim = build(edges, inf=50, T=5, poison_reverse=True, triggered=True)
    advance_to(sim, 16)
    assert sim.convergence_rounds is not None
    assert sim.nodes["S"].table["D"] == (2, "A")
    messages = sim.messages
    sim.schedule_event(17, "down", "S", "A")

    sim.step()

    assert sim.nodes["S"].table["D"] == (1 + backup_link_cost, "B")
    assert sim.messages > messages


def test_cost_decrease_uses_cached_route_in_event_round() -> None:
    edges = {("S", "A"): 1, ("A", "D"): 3, ("S", "B"): 6, ("B", "D"): 1}
    sim = build(edges, inf=50, T=5)
    advance_to(sim, 16)
    assert sim.nodes["S"].table["D"] == (4, "A")
    sim.schedule_event(17, "cost", "S", "B", 1)

    sim.step()

    assert sim.nodes["S"].table["D"] == (2, "B")


def test_omitting_destination_from_vector_withdraws_previous_route() -> None:
    node = DVNode("S", ("S", "A", "B", "D"), INF)
    node.neighbors = {"A": 1, "B": 1}
    node.on_start(0)
    node.on_message(Message("A", "S", "DV", {"A": 0, "D": 1}, 2), 1)
    node.on_message(Message("B", "S", "DV", {"B": 0, "D": 2}, 2), 1)
    assert node.table["D"] == (2, "A")

    node.on_message(Message("A", "S", "DV", {"A": 0}, 1), 2)

    assert node.table["D"] == (3, "B")


def test_equal_cost_advertisement_keeps_current_next_hop() -> None:
    node = DVNode("S", ("S", "A", "B", "D"), INF, triggered=True)
    node.neighbors = {"A": 1, "B": 1}
    node.on_start(0)
    node.on_message(Message("B", "S", "DV", {"B": 0, "D": 2}, 2), 1)
    assert node.table["D"] == (3, "B")

    outgoing = node.on_message(Message("A", "S", "DV", {"A": 0, "D": 2}, 2), 2)

    assert node.table["D"] == (3, "B")
    assert outgoing == []


def test_same_round_link_recovery_waits_for_fresh_vector() -> None:
    sim = build(CHAIN, T=5)
    advance_to(sim, 16)
    assert sim.nodes["A"].table["C"] == (2, "B")
    sim.schedule_event(17, "down", "A", "B")
    sim.schedule_event(17, "up", "A", "B", 1)

    sim.step()

    assert sim.nodes["A"].table["B"] == (1, "B")
    assert sim.nodes["A"].table["C"] == (INF, None)
    settle(sim)
    assert sim.nodes["A"].table["C"] == (2, "B")
    check_routes(sim, INF)


@pytest.mark.parametrize("cost", [INF, INF + 1])
def test_direct_cost_at_or_above_inf_is_unreachable(cost: int) -> None:
    sim = build({("A", "B"): cost})
    sim.step()
    assert sim.nodes["A"].table["B"] == (INF, None)
    assert sim.nodes["B"].table["A"] == (INF, None)
    settle(sim)
    check_routes(sim, INF)


@pytest.mark.parametrize("cost", [9, 10])
def test_link_cost_increase_to_inf_or_above_withdraws_multihop_route(cost: int) -> None:
    sim = build({("A", "B"): 7, ("B", "C"): 7})
    settle(sim)
    assert sim.nodes["A"].table["C"] == (14, "B")

    apply_event(sim, "cost", "B", "C", cost)

    assert sim.nodes["A"].table["C"] == (INF, None)
    check_routes(sim, INF)


@pytest.mark.parametrize("cost", [10, 9])
def test_link_event_without_table_change_sends_no_triggered_update(cost: int) -> None:
    edges = {("A", "B"): 10, ("A", "C"): 1, ("B", "C"): 1}
    sim = build(edges, inf=50, T=5, triggered=True)
    advance_to(sim, 16)
    tables = {node.id: dict(node.table) for node in sim.nodes.values()}
    traffic = sim.messages, sim.entries
    sim.schedule_event(17, "cost", "A", "B", cost)

    sim.step()

    assert {node.id: node.table for node in sim.nodes.values()} == tables
    assert (sim.messages, sim.entries) == traffic


def test_deterministic():
    edges = random_edges(3)
    h1 = run(build(edges, inf=10_000))
    h2 = run(build(edges, inf=10_000))
    assert h1 == h2


@pytest.mark.parametrize("phase, send_rounds", [(0, [3, 6]), (1, [1, 4, 7]), (2, [2, 5])])
def test_periodic_update_follows_phase(phase: int, send_rounds: list[int]) -> None:
    node = DVNode("A", "AB", INF, period=3, phase=phase)
    node.neighbors = {"B": 1}
    node.on_start(0)
    assert [t for t in range(1, 8) if node.on_tick(t)] == send_rounds


@pytest.mark.parametrize(
    "kwargs",
    [{"inf": 0}, {"period": 0}, {"period": 3, "phase": 3}, {"period": 3, "phase": -1}],
)
def test_invalid_dv_settings_are_rejected(kwargs: dict[str, int]) -> None:
    settings = {"inf": INF, **kwargs}
    with pytest.raises(ValueError):
        DVNode("A", "AB", settings.pop("inf"), **settings)
