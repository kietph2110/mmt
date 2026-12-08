from collections.abc import Callable, Iterable, Mapping
from copy import deepcopy
from dataclasses import dataclass


@dataclass
class Message:
    src: str
    dst: str
    kind: str
    payload: object
    size: int


class Node:
    def __init__(self, node_id: str) -> None:
        self.id = node_id
        self.neighbors: dict[str, int] = {}
        self.table: dict[str, tuple[int, str | None]] = {}

    def on_start(self, t: int) -> list[Message]:
        return []

    def on_tick(self, t: int) -> list[Message]:
        return []

    def on_message(self, msg: Message, t: int) -> list[Message]:
        return []

    def on_link_change(self, nbr: str, cost: int | None, t: int) -> list[Message]:
        return []


_LinkEvent = tuple[str, str, str, int | None]


class Simulator:
    def __init__(
        self, topology: Mapping[str, Mapping[str, int]], nodes: Iterable[Node], *, T: int = 1
    ) -> None:
        if type(T) is not int or T <= 0:
            raise ValueError("T must be a positive integer")

        nodes_by_id: dict[str, Node] = {}
        for node in nodes:
            if node.id in nodes_by_id:
                raise ValueError(f"Duplicate node ID {node.id!r}")
            nodes_by_id[node.id] = node

        if nodes_by_id.keys() != topology.keys():
            raise ValueError("Node IDs must match the topology")

        for node_id, neighbors in topology.items():
            for neighbor, cost in neighbors.items():
                if neighbor == node_id:
                    raise ValueError(f"Self-link at node {node_id!r}")
                if type(cost) is not int or cost <= 0:
                    raise ValueError(f"Invalid link cost from {node_id!r} to {neighbor!r}")
                if neighbor not in topology or topology[neighbor].get(node_id) != cost:
                    raise ValueError(f"Link {node_id!r} to {neighbor!r} must be symmetric")

        self.nodes = {node_id: nodes_by_id[node_id] for node_id in sorted(nodes_by_id)}
        for node_id, node in self.nodes.items():
            node.neighbors = dict(topology[node_id])

        self.round = -1
        self.messages = 0
        self.entries = 0
        self._update_period = T
        self._event_round = 0
        self._last_change_round = 0
        self._round_complete = True
        self._in_flight: list[Message] = []
        self._events: dict[int, list[_LinkEvent]] = {}

    def schedule_event(
        self, t: int, action: str, u: str, v: str, cost: int | None = None
    ) -> None:
        if type(t) is not int or t < 1 or t <= self.round:
            raise ValueError("Link events must be scheduled in future rounds starting at 1")
        if action not in ("down", "up", "cost"):
            raise ValueError(f"Unknown link event action {action!r}")
        if u == v or u not in self.nodes or v not in self.nodes:
            raise ValueError("Link events require two distinct known endpoints")
        if action == "down":
            if cost is not None:
                raise ValueError("A down event requires cost=None")
        elif type(cost) is not int or cost <= 0:
            raise ValueError("An up or cost event requires a positive integer cost")

        first, second = sorted((u, v))
        self._events.setdefault(t, []).append((action, first, second, cost))

    @property
    def convergence_rounds(self) -> int | None:
        if not self._round_complete:
            return None
        if self.round - self._last_change_round < 2 * self._update_period:
            return None
        if any(message.kind == "LSA" for message in self._in_flight):
            return None
        return self._last_change_round - self._event_round

    def step(self) -> None:
        if not self._round_complete:
            raise RuntimeError("Cannot step a simulator with an incomplete round")

        t = self.round + 1
        outgoing: list[Message] = []
        events = self._events.get(t, [])
        if events:
            self._validate_event_batch(events)
            del self._events[t]
            self._event_round = self._last_change_round = t
        self._round_complete = False
        self.round = t

        if t == 0:
            for node in self.nodes.values():
                outgoing.extend(self._call(node, node.on_start))
        else:
            for message in self._apply_events(events, outgoing):
                node = self.nodes[message.dst]
                outgoing.extend(self._call(node, node.on_message, message))

            for node in self.nodes.values():
                outgoing.extend(self._call(node, node.on_tick))

        self._in_flight = outgoing
        self._round_complete = True

    def _validate_event_batch(self, events: list[_LinkEvent]) -> None:
        staged_costs: dict[tuple[str, str], int | None] = {}
        for action, u, v, cost in events:
            link = (u, v)
            current_cost = staged_costs.get(link, self.nodes[u].neighbors.get(v))
            if action == "up" and current_cost is not None:
                raise ValueError(f"Link {u!r} to {v!r} is already up")
            if action != "up" and current_cost is None:
                raise ValueError(f"Cannot apply {action!r} to down link {u!r} to {v!r}")
            staged_costs[link] = cost

    def _apply_events(
        self, events: list[_LinkEvent], outgoing: list[Message]
    ) -> list[Message]:
        incoming = self._in_flight
        for _, u, v, cost in events:
            first, second = self.nodes[u], self.nodes[v]
            if cost is None:
                del first.neighbors[v]
                del second.neighbors[u]
                failed_directions = {(u, v), (v, u)}
                incoming = [msg for msg in incoming if (msg.src, msg.dst) not in failed_directions]
                outgoing[:] = [
                    msg for msg in outgoing if (msg.src, msg.dst) not in failed_directions
                ]
            else:
                first.neighbors[v] = second.neighbors[u] = cost

            outgoing.extend(self._call(first, first.on_link_change, v, cost))
            outgoing.extend(self._call(second, second.on_link_change, u, cost))
        return incoming

    def _call(
        self, node: Node, callback: Callable[..., list[Message]], *args: object
    ) -> list[Message]:
        previous_table = node.table.copy()
        outgoing: list[Message] = []
        for message in callback(*args, self.round):
            if message.src != node.id or message.dst not in node.neighbors:
                raise ValueError(
                    f"Node {node.id!r} cannot send from {message.src!r} to {message.dst!r}"
                )
            outgoing.append(deepcopy(message))

        if node.table != previous_table:
            self._last_change_round = self.round
        self.messages += len(outgoing)
        self.entries += sum(message.size for message in outgoing)
        return outgoing
