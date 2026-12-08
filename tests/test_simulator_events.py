import pytest

from src.core import Message, Node, Simulator


def test_link_events_update_both_endpoints_before_delivery() -> None:
    changes: list[tuple[int, str, str, int | None]] = []
    deliveries: list[tuple[int, str, str, int]] = []

    class Recorder(Node):
        def on_start(self, t: int) -> list[Message]:
            return [Message(self.id, nbr, "start", None, 1) for nbr in self.neighbors]

        def on_link_change(self, nbr: str, cost: int | None, t: int) -> list[Message]:
            assert self.neighbors.get(nbr) == nodes[nbr].neighbors.get(self.id) == cost
            changes.append((t, self.id, nbr, cost))
            return []

        def on_message(self, msg: Message, t: int) -> list[Message]:
            assert len(changes) == 4
            deliveries.append((t, msg.src, self.id, self.neighbors[msg.src]))
            return []

    topology = {"A": {"B": 1}, "B": {"A": 1, "C": 1}, "C": {"B": 1}}
    nodes = {node_id: Recorder(node_id) for node_id in topology}
    sim = Simulator(topology, nodes.values())
    sim.schedule_event(1, "down", "B", "A")
    sim.schedule_event(1, "cost", "C", "B", 4)
    sim.schedule_event(2, "up", "B", "A", 3)

    sim.step()
    sim.step()
    assert changes == [
        (1, "A", "B", None),
        (1, "B", "A", None),
        (1, "B", "C", 4),
        (1, "C", "B", 4),
    ]
    assert deliveries == [(1, "B", "C", 4), (1, "C", "B", 4)]
    assert nodes["A"].neighbors == {}
    assert nodes["B"].neighbors == {"C": 4}

    sim.step()
    assert changes[4:] == [(2, "A", "B", 3), (2, "B", "A", 3)]
    assert nodes["A"].neighbors == {"B": 3}
    assert nodes["B"].neighbors == {"A": 3, "C": 4}
    assert topology == {"A": {"B": 1}, "B": {"A": 1, "C": 1}, "C": {"B": 1}}


def test_same_round_down_and_up_discard_earlier_sends() -> None:
    received: list[tuple[int, str, object]] = []

    class Advertiser(Node):
        def on_start(self, t: int) -> list[Message]:
            return [Message(self.id, nbr, "DV", "startup", 1) for nbr in self.neighbors]

        def on_link_change(self, nbr: str, cost: int | None, t: int) -> list[Message]:
            if cost is None:
                return []
            return [Message(self.id, nbr, "DV", cost, 1)]

        def on_message(self, msg: Message, t: int) -> list[Message]:
            received.append((t, self.id, msg.payload))
            return []

    sim = Simulator({"A": {"B": 1}, "B": {"A": 1}}, [Advertiser("A"), Advertiser("B")])
    sim.schedule_event(1, "cost", "A", "B", 2)
    sim.schedule_event(1, "down", "A", "B")
    sim.schedule_event(1, "up", "A", "B", 3)

    sim.step()
    sim.step()
    assert received == []
    assert (sim.messages, sim.entries) == (6, 6)

    sim.step()
    assert received == [(2, "B", 3), (2, "A", 3)]


def test_traffic_counts_every_send_when_queued() -> None:
    delivered: list[tuple[int, str]] = []

    class Advertiser(Node):
        def on_start(self, t: int) -> list[Message]:
            if self.id == "A":
                return [Message("A", "B", "dropped", None, 3)]
            if self.id == "C":
                return [Message("C", "B", "startup", None, 5)]
            return []

        def on_link_change(self, nbr: str, cost: int | None, t: int) -> list[Message]:
            if self.id == "B":
                return [Message("B", "C", "event", None, 11)]
            return []

        def on_message(self, msg: Message, t: int) -> list[Message]:
            delivered.append((t, msg.kind))
            if msg.kind == "startup":
                return [Message("B", "C", "reply", None, 7)]
            return []

        def on_tick(self, t: int) -> list[Message]:
            if self.id == "C" and t == 1:
                return [Message("C", "B", "tick", None, 13)]
            return []

    topology = {"A": {"B": 1}, "B": {"A": 1, "C": 1}, "C": {"B": 1}}
    sim = Simulator(topology, [Advertiser(node_id) for node_id in topology])
    sim.schedule_event(1, "down", "A", "B")

    assert (sim.messages, sim.entries) == (0, 0)
    sim.step()
    assert (sim.messages, sim.entries) == (2, 8)
    sim.step()
    assert (sim.messages, sim.entries) == (5, 39)
    assert delivered == [(1, "startup")]
    sim.step()
    assert (sim.messages, sim.entries) == (5, 39)
    assert delivered[1:] == [(2, "event"), (2, "reply"), (2, "tick")]


@pytest.mark.parametrize(
    "action, u, v, cost", [("up", "B", "A", 3), ("down", "B", "C", None), ("cost", "B", "C", 3)]
)
def test_invalid_event_batch_leaves_topology_and_round_untouched(
    action: str, u: str, v: str, cost: int | None
) -> None:
    changes: list[int] = []

    class Recorder(Node):
        def on_link_change(self, nbr: str, cost: int | None, t: int) -> list[Message]:
            changes.append(t)
            return []

    a, b, c = Recorder("A"), Recorder("B"), Recorder("C")
    sim = Simulator({"A": {"B": 1}, "B": {"A": 1}, "C": {}}, [a, b, c])
    sim.schedule_event(1, "cost", "A", "B", 2)
    sim.schedule_event(1, action, u, v, cost)
    sim.step()

    with pytest.raises(ValueError):
        sim.step()

    assert sim.round == 0
    assert changes == []
    assert a.neighbors == {"B": 1}
    assert b.neighbors == {"A": 1}
    assert c.neighbors == {}


def test_interrupted_round_cannot_deliver_stale_messages_on_retry() -> None:
    delivered: list[Message] = []

    class Sender(Node):
        def on_start(self, t: int) -> list[Message]:
            return [Message("A", "B", "DV", None, 1)]

        def on_link_change(self, nbr: str, cost: int | None, t: int) -> list[Message]:
            raise RuntimeError("callback failed")

    class Receiver(Node):
        def on_message(self, msg: Message, t: int) -> list[Message]:
            delivered.append(msg)
            return []

    sim = Simulator({"A": {"B": 1}, "B": {"A": 1}}, [Sender("A"), Receiver("B")])
    sim.schedule_event(1, "down", "A", "B")
    sim.step()
    with pytest.raises(RuntimeError, match="callback failed"):
        sim.step()

    with pytest.raises(RuntimeError, match="incomplete round"):
        sim.step()

    assert delivered == []


@pytest.mark.parametrize(
    "t, action, u, v, cost",
    [
        (0, "down", "A", "B", None),
        (True, "down", "A", "B", None),
        (1, "other", "A", "B", None),
        (1, "down", "A", "A", None),
        (1, "down", "A", "C", None),
        (1, "down", "A", "B", 1),
        (1, "up", "A", "B", None),
        (1, "cost", "A", "B", 0),
        (1, "cost", "A", "B", True),
    ],
)
def test_schedule_rejects_invalid_event_fields(
    t: int, action: str, u: str, v: str, cost: int | None
) -> None:
    sim = Simulator({"A": {"B": 1}, "B": {"A": 1}}, [Node("A"), Node("B")])

    with pytest.raises(ValueError):
        sim.schedule_event(t, action, u, v, cost)


def test_events_cannot_be_scheduled_in_completed_rounds() -> None:
    sim = Simulator({"A": {"B": 1}, "B": {"A": 1}}, [Node("A"), Node("B")])
    sim.step()
    sim.step()

    with pytest.raises(ValueError):
        sim.schedule_event(1, "down", "A", "B")


@pytest.mark.parametrize("period", [0, -1, True])
def test_update_period_must_be_a_positive_integer(period: int) -> None:
    with pytest.raises(ValueError):
        Simulator({"A": {}}, [Node("A")], T=period)


def test_initial_convergence_requires_exactly_two_periods() -> None:
    sim = Simulator({"A": {}}, [Node("A")], T=2)

    assert sim.convergence_rounds is None
    for _ in range(4):
        sim.step()
        assert sim.convergence_rounds is None

    sim.step()
    assert sim.round == 4
    assert sim.convergence_rounds == 0


def test_in_flight_lsa_blocks_convergence_while_dv_does_not() -> None:
    class Advertiser(Node):
        def on_tick(self, t: int) -> list[Message]:
            if t == 2:
                assert sim.convergence_rounds is None
                return [Message("A", "B", "LSA", None, 1)]
            if t > 2:
                return [Message("A", "B", "DV", None, 1)]
            return []

    sim = Simulator({"A": {"B": 1}, "B": {"A": 1}}, [Advertiser("A"), Node("B")])
    for _ in range(3):
        sim.step()

    assert sim.round == 2
    assert sim.convergence_rounds is None
    sim.step()
    assert sim.convergence_rounds == 0
    assert sim.messages == 2


def test_a_later_event_restarts_measurement_and_next_hop_changes_count() -> None:
    class Router(Node):
        def on_start(self, t: int) -> list[Message]:
            self.table["C"] = (3, "B")
            return []

        def on_tick(self, t: int) -> list[Message]:
            if t == 3:
                self.table["C"] = (3, "C")
            return []

    topology = {"A": {"B": 1, "C": 3}, "B": {"A": 1, "C": 2}, "C": {"A": 3, "B": 2}}
    sim = Simulator(topology, [Router("A"), Node("B"), Node("C")])
    sim.schedule_event(1, "cost", "B", "C", 3)
    sim.schedule_event(2, "cost", "B", "C", 4)
    for _ in range(5):
        sim.step()
        assert sim.convergence_rounds is None

    sim.step()
    assert sim.round == 5
    assert sim.convergence_rounds == 1


def test_event_without_table_changes_reports_zero_after_its_quiet_window() -> None:
    sim = Simulator({"A": {"B": 1}, "B": {"A": 1}}, [Node("A"), Node("B")])
    sim.schedule_event(4, "down", "A", "B")
    for _ in range(4):
        sim.step()

    assert sim.round == 3
    assert sim.convergence_rounds == 0
    sim.step()
    assert sim.convergence_rounds is None
    sim.step()
    assert sim.convergence_rounds is None
    sim.step()
    assert sim.convergence_rounds == 0


def test_table_change_counts_even_if_a_later_callback_restores_the_table() -> None:
    class Router(Node):
        def on_start(self, t: int) -> list[Message]:
            self.table["B"] = (1, "B")
            return []

        def on_message(self, msg: Message, t: int) -> list[Message]:
            self.table = {"B": (2, "B")}
            return []

        def on_tick(self, t: int) -> list[Message]:
            self.table["B"] = (1, "B")
            return []

    class Advertiser(Node):
        def on_tick(self, t: int) -> list[Message]:
            if t == 1:
                return [Message("B", "A", "DV", None, 1)]
            return []

    sim = Simulator({"A": {"B": 1}, "B": {"A": 1}}, [Router("A"), Advertiser("B")])
    for _ in range(4):
        sim.step()
        assert sim.convergence_rounds is None

    sim.step()
    assert sim.round == 4
    assert sim.convergence_rounds == 2
