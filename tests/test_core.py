from typing import cast

import pytest

from src.core import Message, Node, Simulator


def test_base_node_starts_with_independent_state_and_no_messages() -> None:
    node = Node("A")
    other = Node("B")
    message = Message("B", "A", "test", {"B": 0}, 1)

    assert node.id == "A"
    assert node.neighbors == node.table == {}
    assert (message.src, message.dst, message.kind, message.payload, message.size) == (
        "B", "A", "test", {"B": 0}, 1
    )
    assert node.on_start(0) == []
    assert node.on_tick(1) == []
    assert node.on_message(message, 1) == []
    assert node.on_link_change("B", None, 1) == []

    node.neighbors["B"] = 2
    node.table["B"] = (2, "B")
    assert other.neighbors == other.table == {}


def test_messages_arrive_in_the_next_round_before_ticks() -> None:
    log: list[tuple[int, str, str]] = []

    class Recorder(Node):
        def on_start(self, t: int) -> list[Message]:
            log.append((t, self.id, "start"))
            return []

        def on_tick(self, t: int) -> list[Message]:
            log.append((t, self.id, "tick"))
            return []

        def on_message(self, msg: Message, t: int) -> list[Message]:
            log.append((t, self.id, msg.kind))
            return []

    class Sender(Recorder):
        def on_start(self, t: int) -> list[Message]:
            super().on_start(t)
            return [Message("A", "B", "hello", None, 0)]

        def on_tick(self, t: int) -> list[Message]:
            super().on_tick(t)
            if t == 1:
                return [Message("A", "B", "tick send", None, 0)]
            return []

    class Receiver(Recorder):
        def on_message(self, msg: Message, t: int) -> list[Message]:
            super().on_message(msg, t)
            if msg.kind == "hello":
                return [Message("B", "A", "reply", None, 0)]
            return []

    sim = Simulator({"B": {"A": 1}, "A": {"B": 1}}, [Receiver("B"), Sender("A")])

    assert sim.round == -1
    sim.step()
    assert sim.round == 0
    assert log == [(0, "A", "start"), (0, "B", "start")]

    sim.step()
    assert sim.round == 1
    assert log[2:] == [(1, "B", "hello"), (1, "A", "tick"), (1, "B", "tick")]

    sim.step()
    assert sim.round == 2
    assert log[5:] == [
        (2, "A", "reply"),
        (2, "B", "tick send"),
        (2, "A", "tick"),
        (2, "B", "tick"),
    ]


def test_messages_from_one_callback_keep_their_order() -> None:
    received: list[object] = []

    class Sender(Node):
        def on_start(self, t: int) -> list[Message]:
            return [Message("A", "B", "test", entry, 1) for entry in (2, 1)]

    class Receiver(Node):
        def on_message(self, msg: Message, t: int) -> list[Message]:
            received.append(msg.payload)
            return []

    sim = Simulator({"A": {"B": 2}, "B": {"A": 2}}, [Sender("A"), Receiver("B")])
    sim.step()
    sim.step()

    assert received == [2, 1]


def test_each_send_captures_its_own_message_and_payload() -> None:
    payload = {"routes": {"B": 2}}
    to_b = Message("A", "B", "vector", payload, 1)
    to_c = Message("A", "C", "vector", payload, 1)
    received: list[tuple[str, int, dict[str, int]]] = []

    class Sender(Node):
        def on_message(self, msg: Message, t: int) -> list[Message]:
            return [to_b, to_c]

        def on_tick(self, t: int) -> list[Message]:
            if t == 1:
                payload["routes"]["C"] = 4
                to_b.size = 2
            return []

    class Receiver(Node):
        def on_start(self, t: int) -> list[Message]:
            return [Message("B", "A", "request", None, 0)] if self.id == "B" else []

        def on_message(self, msg: Message, t: int) -> list[Message]:
            routes = cast(dict[str, dict[str, int]], msg.payload)["routes"]
            received.append((self.id, msg.size, routes.copy()))
            routes[self.id] = 9
            return []

    graph = {"A": {"B": 1, "C": 1}, "B": {"A": 1}, "C": {"A": 1}}
    sim = Simulator(graph, [Sender("A"), Receiver("B"), Receiver("C")])
    for _ in range(3):
        sim.step()

    assert received == [("B", 1, {"B": 2}), ("C", 1, {"B": 2})]
    assert payload == {"routes": {"B": 2, "C": 4}}


def test_simulator_copies_neighbors_and_supports_isolated_nodes() -> None:
    topology = {"A": {"B": 3}, "B": {"A": 3}, "C": {}}
    a, b, c = (Node(node_id) for node_id in topology)
    sim = Simulator(topology, (a, b, c))

    topology["A"]["B"] = 9
    assert a.neighbors == {"B": 3}
    assert b.neighbors == {"A": 3}
    assert c.neighbors == {}
    sim.step()
    sim.step()


@pytest.mark.parametrize("ids", [("A", "A"), ("A", "C"), ("A",), ("A", "B", "C")])
def test_simulator_requires_one_node_per_topology_id(ids: tuple[str, ...]) -> None:
    with pytest.raises(ValueError):
        Simulator({"A": {}, "B": {}}, (Node(node_id) for node_id in ids))


@pytest.mark.parametrize(
    "topology",
    [
        {"A": {"A": 1}},
        {"A": {"B": 1}},
        {"A": {"B": 1}, "B": {}},
        {"A": {"B": 1}, "B": {"A": 2}},
        {"A": {"B": 0}, "B": {"A": 0}},
        {"A": {"B": True}, "B": {"A": True}},
    ],
)
def test_simulator_rejects_invalid_links(topology: dict[str, dict[str, int]]) -> None:
    with pytest.raises(ValueError):
        Simulator(topology, (Node(node_id) for node_id in topology))


@pytest.mark.parametrize("src, dst", [("B", "A"), ("A", "C")])
def test_simulator_requires_sends_from_emitter_to_neighbor(src: str, dst: str) -> None:
    class Sender(Node):
        def on_start(self, t: int) -> list[Message]:
            return [Message(src, dst, "test", None, 0)]

    topology = {"A": {"B": 1}, "B": {"A": 1}, "C": {}}
    sim = Simulator(topology, [Sender("A"), Node("B"), Node("C")])

    with pytest.raises(ValueError):
        sim.step()
