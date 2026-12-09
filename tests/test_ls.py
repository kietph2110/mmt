from copy import deepcopy

import networkx as nx
import pytest

from src.core import Message, Simulator
from src.ls import LinkStateNode, shortest_paths
from src.topology import Topology, chain, random_connected_graph

MAX_COST = {"unit": 1, "1-10": 10, "1-100": 100}


def build(topology: Topology, inf: int) -> Simulator:
    nodes = [LinkStateNode(node_id, inf=inf, node_ids=topology) for node_id in topology]
    return Simulator(topology, nodes)


def settle(sim: Simulator, min_round: int = 0, limit: int = 2000) -> int:
    # Chạy từng vòng tới khi qua vòng min_round và simulator báo đã hội tụ
    for _ in range(limit):
        sim.step()
        if sim.round >= min_round and sim.convergence_rounds is not None:
            return sim.convergence_rounds
    raise AssertionError("did not converge")


def event(sim: Simulator, action: str, u: str, v: str, cost: int | None = None) -> int:
    # Đặt một sự kiện vào vòng kế tiếp, chạy tới khi hội tụ, trả về số vòng hội tụ
    t = sim.round + 1
    sim.schedule_event(t, action, u, v, cost)
    return settle(sim, min_round=t)


def current_graph(sim: Simulator) -> Topology:
    return {node_id: dict(node.neighbors) for node_id, node in sim.nodes.items()}


def check_tables(sim: Simulator, inf: int) -> None:
    # Theo AGENT.md mục 10: bảng của mọi nút phải khớp Dijkstra trên đồ thị hiện tại
    graph = nx.Graph()
    graph.add_nodes_from(sim.nodes)
    for u, neighbors in current_graph(sim).items():
        for v, cost in neighbors.items():
            graph.add_edge(u, v, cost=cost)
    lengths = dict(nx.all_pairs_dijkstra_path_length(graph, weight="cost"))

    for src, node in sim.nodes.items():
        destinations = sim.nodes.keys() - {src}
        assert node.table.keys() == destinations, src
        for dst in sorted(destinations):
            expected_cost = lengths[src].get(dst, inf)
            if expected_cost >= inf:
                assert node.table[dst] == (inf, None), (src, dst)
                continue
            cost, _ = node.table[dst]
            assert cost == expected_cost, (src, dst)
            current, total = src, 0
            for _ in range(len(sim.nodes) + 1):
                if current == dst:
                    break
                hop = sim.nodes[current].table[dst][1]
                assert hop in sim.nodes[current].neighbors, (src, dst, current)
                total += sim.nodes[current].neighbors[hop]
                current = hop
            assert current == dst and total == expected_cost, (src, dst)


def components(sim: Simulator) -> list[set[str]]:
    graph = nx.Graph()
    graph.add_nodes_from(sim.nodes)
    graph.add_edges_from((u, v) for u, nbrs in current_graph(sim).items() for v in nbrs)
    return [set(c) for c in nx.connected_components(graph)]


def check_lsdb_agreement(sim: Simulator) -> None:
    # Các nút cùng một thành phần liên thông phải có LSA giống nhau của các nút trong thành phần đó
    for component in components(sim):
        for origin in component:
            # LSA là (seq, links), links là dict nên so sánh bằng repr
            assert len({repr(sim.nodes[n].lsdb[origin]) for n in component}) == 1, origin
            assert sim.nodes[origin].lsdb[origin][1] == sim.nodes[origin].neighbors


def snapshot(sim: Simulator) -> str:
    return repr(
        (
            sim.round,
            sim.messages,
            sim.entries,
            [(n.id, n.table, n.lsdb) for n in sim.nodes.values()],
        )
    )


# (a) đồ thị 5 nút tính tay --------------------------------------------------


def test_five_node_graph_matches_hand_computed_tables(five_node_topology: Topology) -> None:
    sim = build(five_node_topology, inf=25)
    settle(sim)

    assert sim.nodes["A"].table == {"B": (1, "B"), "C": (3, "B"), "D": (4, "B"), "E": (7, "B")}
    assert sim.nodes["C"].table == {"A": (3, "B"), "B": (2, "B"), "D": (1, "D"), "E": (4, "D")}
    assert sim.nodes["E"].table == {"A": (7, "D"), "B": (6, "D"), "C": (4, "D"), "D": (3, "D")}
    check_tables(sim, 25)
    check_lsdb_agreement(sim)


def test_shortest_paths_breaks_ties_by_smallest_first_hop() -> None:
    square = {"S": {"B": 1, "A": 1}, "A": {"S": 1, "T": 1}, "B": {"S": 1, "T": 1}, "T": {"A": 1, "B": 1}}
    assert shortest_paths(square, "S") == {"A": (1, "A"), "B": (1, "B"), "T": (2, "A")}


# (b) 100 đồ thị ngẫu nhiên liên thông theo seed ---------------------------------------------


@pytest.mark.parametrize("seed", range(100))
def test_random_connected_graphs_converge_to_dijkstra(seed: int) -> None:
    n = 5 + seed % 8
    mode = ("unit", "1-10", "1-100")[seed % 3]
    topology = random_connected_graph(n, 3.5, mode, seed)
    inf = n * MAX_COST[mode]
    sim = build(topology, inf)
    settle(sim)
    check_tables(sim, inf)
    check_lsdb_agreement(sim)


# (c) đồ thị không liên thông -------------------------------------------------------------


def test_graph_disconnected_from_the_start_reports_unreachable() -> None:
    topology = {"A": {"B": 1}, "B": {"A": 1}, "C": {"D": 2}, "D": {"C": 2}, "E": {}}
    sim = build(topology, inf=10)
    settle(sim)
    assert sim.nodes["A"].table == {"B": (1, "B"), "C": (10, None), "D": (10, None), "E": (10, None)}
    assert sim.nodes["C"].table == {"A": (10, None), "B": (10, None), "D": (2, "D"), "E": (10, None)}
    assert sim.nodes["E"].table == {"A": (10, None), "B": (10, None), "C": (10, None), "D": (10, None)}
    assert set(sim.nodes["A"].lsdb) == {"A", "B"}
    assert set(sim.nodes["E"].lsdb) == {"E"}
    check_tables(sim, 10)
    check_lsdb_agreement(sim)


def test_single_node_has_no_routes_or_lsa_traffic() -> None:
    sim = build({"A": {}}, inf=10)
    settle(sim)

    assert sim.nodes["A"].table == {}
    assert (sim.messages, sim.entries) == (0, 0)


def test_path_cost_equal_to_inf_is_unreachable() -> None:
    topology = {"A": {"B": 4}, "B": {"A": 4, "C": 6}, "C": {"B": 6}}
    sim = build(topology, inf=10)
    settle(sim)

    assert sim.nodes["A"].table == {"B": (4, "B"), "C": (10, None)}
    assert sim.nodes["C"].table == {"A": (10, None), "B": (6, "B")}
    check_tables(sim, 10)


def test_link_failure_that_partitions_the_graph() -> None:
    sim = build(chain(("A", "B", "C", "D")), inf=16)
    settle(sim)
    event(sim, "down", "B", "C")
    assert sim.nodes["A"].table["C"] == (16, None)
    assert sim.nodes["A"].table["D"] == (16, None)
    assert sim.nodes["D"].table["A"] == (16, None)
    assert sim.nodes["A"].table["B"] == (1, "B")
    check_tables(sim, 16)


# (d) cùng seed thì kết quả giống hệt ----------------------------------------------------


def run_with_events(seed: int) -> str:
    topology = random_connected_graph(10, 3.5, "1-10", seed)
    sim = build(topology, inf=100)
    settle(sim)
    u = sorted(topology)[0]
    v = sorted(topology[u])[0]
    event(sim, "down", u, v)
    event(sim, "up", u, v, 7)
    event(sim, "cost", u, v, 2)
    return snapshot(sim)


def test_same_seed_gives_identical_results() -> None:
    assert run_with_events(3) == run_with_events(3)
    assert run_with_events(3) != run_with_events(4)


# (e) liên kết đứt, nối lại, đổi chi phí --------------------------------------------------


def test_down_up_and_cost_change_keep_tables_correct(five_node_topology: Topology) -> None:
    sim = build(five_node_topology, inf=25)
    settle(sim)

    assert event(sim, "cost", "B", "C", 9) > 0
    assert sim.nodes["A"].table["C"] == (4, "C")
    check_tables(sim, 25)

    event(sim, "down", "C", "D")
    assert sim.nodes["C"].table["D"] == (10, "A")  # C-A-B-D = 4 + 1 + 5
    check_tables(sim, 25)

    event(sim, "up", "C", "D", 1)
    assert sim.nodes["A"].table["D"] == (5, "C")
    check_tables(sim, 25)
    check_lsdb_agreement(sim)


def test_same_cost_event_leaves_routing_and_lsa_traffic_unchanged(five_node_topology: Topology) -> None:
    sim = build(five_node_topology, inf=25)
    settle(sim)
    traffic = (sim.messages, sim.entries)
    tables = {node.id: node.table.copy() for node in sim.nodes.values()}
    lsdbs = {node.id: deepcopy(node.lsdb) for node in sim.nodes.values()}

    assert event(sim, "cost", "A", "B", 1) == 0

    assert (sim.messages, sim.entries) == traffic
    for node in sim.nodes.values():
        assert node.table == tables[node.id]
        assert node.lsdb == lsdbs[node.id]
    check_tables(sim, 25)


def test_cost_change_on_unused_link_still_sends_lsas() -> None:
    topology = {"A": {"B": 10, "C": 1}, "B": {"A": 10, "C": 1}, "C": {"A": 1, "B": 1}}
    sim = build(topology, inf=25)
    settle(sim)
    messages, entries = sim.messages, sim.entries
    tables = {node.id: node.table.copy() for node in sim.nodes.values()}

    assert event(sim, "cost", "A", "B", 9) == 0

    assert sim.messages > messages
    assert sim.entries > entries
    assert sim.nodes["A"].lsdb["A"] == (2, {"B": 9, "C": 1})
    assert sim.nodes["B"].lsdb["B"] == (2, {"A": 9, "C": 1})
    assert all(node.table == tables[node.id] for node in sim.nodes.values())
    check_tables(sim, 25)
    check_lsdb_agreement(sim)


def test_down_then_up_in_the_same_round(five_node_topology: Topology) -> None:
    sim = build(five_node_topology, inf=25)
    settle(sim)
    sim.schedule_event(sim.round + 1, "down", "A", "B")
    sim.schedule_event(sim.round + 1, "up", "A", "B", 6)
    settle(sim, min_round=sim.round + 1)
    # Đường thẳng (6) bằng đường A-C-B (4 + 2), chọn next hop nhỏ hơn là "B"
    assert sim.nodes["A"].table["B"] == (6, "B")
    check_tables(sim, 25)
    check_lsdb_agreement(sim)


def test_down_then_up_at_original_cost_in_same_round() -> None:
    sim = build(chain(("A", "B", "C")), inf=16)
    settle(sim)
    tables = {node.id: node.table.copy() for node in sim.nodes.values()}

    t = sim.round + 1
    sim.schedule_event(t, "down", "B", "C")
    sim.schedule_event(t, "up", "B", "C", 1)
    settle(sim, min_round=t)

    assert sim.nodes["B"].lsdb["B"] == (3, {"A": 1, "C": 1})
    assert sim.nodes["C"].lsdb["C"] == (3, {"B": 1})
    assert all(node.table == tables[node.id] for node in sim.nodes.values())
    check_tables(sim, 16)
    check_lsdb_agreement(sim)


def test_events_on_random_graphs_keep_tables_correct() -> None:
    for seed in range(20):
        topology = random_connected_graph(8, 3.0, "1-10", seed)
        sim = build(topology, inf=80)
        settle(sim)
        u = sorted(topology)[0]
        v = sorted(topology[u])[0]
        cost = topology[u][v]
        for action, new_cost in (("cost", cost + 3), ("down", None), ("up", cost + 1)):
            event(sim, action, u, v, new_cost)
            check_tables(sim, 80)
        check_lsdb_agreement(sim)


# (f) LS trên chuỗi chi phí 1: không có count-to-infinity ------------------------------------------


def test_chain_break_does_not_count_up() -> None:
    sim = build(chain(("A", "B", "C")), inf=16)
    settle(sim)
    assert sim.nodes["A"].table["C"] == (2, "B")

    t = sim.round + 1
    sim.schedule_event(t, "down", "B", "C")
    seen: list[tuple[int, int]] = []
    while sim.round < t or sim.convergence_rounds is None:
        sim.step()
        seen.append((sim.nodes["A"].table["C"][0], sim.nodes["B"].table["C"][0]))
        assert sim.round < t + 50

    assert {cost for pair in seen for cost in pair} <= {1, 2, 16}
    assert sim.nodes["A"].table["C"] == sim.nodes["B"].table["C"] == (16, None)
    assert sim.convergence_rounds is not None and sim.convergence_rounds <= 3


# (h) flooding, bỏ LSA cũ/trùng, đồng bộ LSDB --------------------------


def lsa_message(src: str, dst: str, origin: str, seq: int, links: dict[str, int]) -> Message:
    return Message(src, dst, "LSA", (origin, seq, links), len(links))


def test_stale_and_duplicate_sequence_numbers_are_dropped() -> None:
    node = LinkStateNode("B", inf=10, node_ids=("A", "B", "C", "X"))
    node.neighbors = {"A": 1, "C": 1}
    node.on_start(0)

    forwarded = node.on_message(lsa_message("A", "B", "X", 5, {"A": 1}), 1)
    assert [(m.dst, m.kind, m.size) for m in forwarded] == [("C", "LSA", 1)]  # không gửi ngược về A
    assert node.lsdb["X"] == (5, {"A": 1})

    assert node.on_message(lsa_message("A", "B", "X", 5, {"A": 9}), 2) == []  # trùng
    assert node.on_message(lsa_message("C", "B", "X", 3, {"A": 9}), 3) == []  # cũ
    assert node.lsdb["X"] == (5, {"A": 1})

    forwarded = node.on_message(lsa_message("C", "B", "X", 6, {"A": 2}), 4)
    assert [m.dst for m in forwarded] == ["A"]
    assert node.lsdb["X"] == (6, {"A": 2})


def test_originated_lsa_increments_sequence_and_lists_neighbors() -> None:
    node = LinkStateNode("B", inf=10, node_ids=("A", "B", "C"))
    node.neighbors = {"C": 2, "A": 1}
    first = node.on_start(0)
    assert node.lsdb["B"] == (1, {"A": 1, "C": 2})
    assert [(m.dst, m.payload, m.size) for m in first] == [
        ("A", ("B", 1, {"A": 1, "C": 2}), 2),
        ("C", ("B", 1, {"A": 1, "C": 2}), 2),
    ]

    del node.neighbors["C"]
    node.on_link_change("C", None, 1)
    assert node.lsdb["B"] == (2, {"A": 1})


def test_link_up_resynchronizes_separated_components() -> None:
    sim = build(chain(("A", "B", "C", "D")), inf=40)
    settle(sim)
    event(sim, "down", "B", "C")
    event(sim, "cost", "A", "B", 7)  # nửa trái đổi chi phí khi đang bị tách
    event(sim, "cost", "C", "D", 9)  # nửa phải đổi chi phí khi đang bị tách

    assert sim.nodes["A"].lsdb["C"][0] < sim.nodes["C"].lsdb["C"][0]  # A đang giữ LSA cũ
    assert sim.nodes["D"].lsdb["A"][0] < sim.nodes["A"].lsdb["A"][0]
    assert sim.nodes["A"].table["D"] == (40, None)
    assert sim.nodes["D"].table["A"] == (40, None)
    check_tables(sim, 40)
    check_lsdb_agreement(sim)

    event(sim, "up", "B", "C", 2)
    for node in sim.nodes.values():
        for origin in sim.nodes:
            assert node.lsdb[origin] == sim.nodes[origin].lsdb[origin]
    assert sim.nodes["A"].table["D"] == (18, "B")
    check_tables(sim, 40)
    check_lsdb_agreement(sim)


def test_link_state_node_rejects_invalid_inf() -> None:
    with pytest.raises(ValueError):
        LinkStateNode("A", inf=0, node_ids=("A",))


def test_link_is_used_only_when_both_endpoints_advertise_it() -> None:
    node = LinkStateNode("A", inf=10, node_ids=("A", "B", "C"))
    node.neighbors = {"B": 1}
    node.on_start(0)

    node.on_message(lsa_message("B", "A", "B", 1, {"A": 1, "C": 1}), 1)
    node.on_message(lsa_message("B", "A", "C", 1, {}), 2)  # C không báo có liên kết tới B
    assert node.table == {"B": (1, "B"), "C": (10, None)}

    node.on_message(lsa_message("B", "A", "C", 2, {"B": 1}), 3)
    assert node.table == {"B": (1, "B"), "C": (2, "B")}
