import random

import networkx as nx
import pytest

from src.core import Simulator
from src.dv import DVNode

INF = 16
CHAIN = {("A", "B"): 1, ("B", "C"): 1}
DOWN_BC = [(10, "down", "B", "C")]          # (vòng, loại, u, v[, cost])


# ---------- hàm hỗ trợ ----------
def build(edges, inf=INF, T=1, **flags):
    topo = {}
    for (a, b), c in edges.items():
        topo.setdefault(a, {})[b] = c
        topo.setdefault(b, {})[a] = c
    nodes = [DVNode(n, topo.keys(), inf, period=T, **flags) for n in topo]
    return Simulator(topo, nodes, T=T)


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
    return history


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


def oracle(edges):
    G = nx.Graph()
    for (a, b), c in edges.items():
        G.add_edge(a, b, cost=c)
    return dict(nx.all_pairs_dijkstra_path_length(G, weight="cost"))


# ---------- kiểm thử ----------
def test_chain_initial_convergence():
    h = run(build(CHAIN))
    final = h[-1]
    assert final["A"]["C"] == (2, "B")   # A tới C: cost 2, next hop B
    assert final["B"]["C"] == (1, "C")
    assert final["C"]["A"] == (2, "B")
    assert final["A"]["A"] == (0, None)  # chính nút: next hop None


@pytest.mark.parametrize("seed", range(20))
def test_matches_oracle(seed):
    """So với networkx. INF lớn để không chặn đường dài (INF nhỏ coi đường dài là không tới được)."""
    edges = random_edges(seed)
    h = run(build(edges, inf=10_000, triggered=True))
    truth = oracle(edges)
    for s in truth:
        for d in truth:
            assert h[-1][s][d][0] == truth[s][d], (seed, s, d)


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


def test_deterministic():
    edges = random_edges(3)
    h1 = run(build(edges, inf=10_000))
    h2 = run(build(edges, inf=10_000))
    assert h1 == h2