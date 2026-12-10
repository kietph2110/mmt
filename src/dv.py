from collections.abc import Iterable

from src.core import Message, Node


class DVNode(Node):
    def __init__(
        self,
        node_id: str,
        all_nodes: Iterable[str],
        inf: int,
        *,
        period: int = 1,
        phase: int = 0,
        split_horizon: bool = False,
        poison_reverse: bool = False,
        triggered: bool = False,
    ) -> None:
        if type(inf) is not int or inf <= 0:
            raise ValueError("inf must be a positive integer")
        if type(period) is not int or period <= 0:
            raise ValueError("period must be a positive integer")
        if type(phase) is not int or not 0 <= phase < period:
            raise ValueError("phase must be an integer in [0, period)")
        super().__init__(node_id)
        self.all_nodes = sorted(all_nodes)
        self.inf = inf
        self.period = period
        # Gửi định kỳ ở các round t có (t - phase) chia hết cho period.
        self.phase = phase
        self.split_horizon = split_horizon
        self.poison_reverse = poison_reverse
        self.triggered = triggered
        self._neighbor_vectors: dict[str, dict[str, int]] = {}

    # ---------- tạo và gửi vector ----------
    def vector_for(self, n: str) -> dict[str, int]:
        """Vector gửi cho láng giềng n (áp dụng split horizon / poison reverse)."""
        vec: dict[str, int] = {}
        for d, (c, nh) in self.table.items():
            if nh == n and self.poison_reverse:
                vec[d] = self.inf          # quảng bá "vô cùng" cho đường qua n
            elif nh == n and self.split_horizon:
                continue                   # không quảng bá ngược cho n
            else:
                vec[d] = c
        vec[self.id] = 0
        return vec

    def advertise(self) -> list[Message]:
        msgs = []
        for n in sorted(self.neighbors):
            vec = self.vector_for(n)
            msgs.append(Message(self.id, n, "DV", vec, len(vec)))
        return msgs

    def _recompute(self) -> bool:
        neighbors = [
            (nbr, cost, self._neighbor_vectors.get(nbr, {}))
            for nbr, cost in sorted(self.neighbors.items())
        ]
        table: dict[str, tuple[int, str | None]] = {
            dst: (self.inf, None) for dst in self.all_nodes
        }
        table[self.id] = (0, None)
        for dst in table:
            if dst == self.id:
                continue
            best_cost, best_hop = self.inf, None
            previous_hop = self.table.get(dst, (self.inf, None))[1]
            for nbr, link_cost, vector in neighbors:
                # Có thể đi thẳng đến láng giềng trước khi nhận vector của nó.
                cost = link_cost if dst == nbr else link_cost + vector.get(dst, self.inf)
                if cost >= self.inf:
                    continue
                if cost < best_cost or (cost == best_cost and nbr == previous_hop):
                    best_cost, best_hop = cost, nbr
            table[dst] = (best_cost, best_hop)

        if table == self.table:
            return False
        self.table = table
        return True

    # ---------- các hàm callback do Simulator gọi ----------
    def on_start(self, t: int) -> list[Message]:
        self._neighbor_vectors.clear()
        self._recompute()
        return self.advertise()

    def on_tick(self, t: int) -> list[Message]:
        return self.advertise() if (t - self.phase) % self.period == 0 else []

    def on_message(self, msg: Message, t: int) -> list[Message]:
        nbr = msg.src
        if nbr not in self.neighbors:
            return []

        self._neighbor_vectors[nbr] = dict(msg.payload)
        changed = self._recompute()
        return self.advertise() if self.triggered and changed else []

    def on_link_change(self, nbr: str, cost: int | None, t: int) -> list[Message]:
        if cost is None:
            self._neighbor_vectors.pop(nbr, None)
        changed = self._recompute()
        return self.advertise() if self.triggered and changed else []
