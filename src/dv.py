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
        split_horizon: bool = False,
        poison_reverse: bool = False,
        triggered: bool = False,
    ) -> None:
        super().__init__(node_id)
        self.all_nodes = sorted(all_nodes)
        self.inf = inf
        self.period = period
        self.split_horizon = split_horizon
        self.poison_reverse = poison_reverse
        self.triggered = triggered
        self.link_cost: dict[str, int] = {}   # chi phí liên kết trước khi đổi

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

    # ---------- các hàm callback do Simulator gọi ----------
    def on_start(self, t: int) -> list[Message]:
        self.link_cost = dict(self.neighbors)
        for d in self.all_nodes:
            self.table[d] = (self.inf, None)       # đích chưa biết
        self.table[self.id] = (0, None)            # chính nút: next hop None
        for n, c in self.neighbors.items():
            self.table[n] = (min(c, self.inf), n)
        return self.advertise()

    def on_tick(self, t: int) -> list[Message]:
        return self.advertise() if t % self.period == 0 else []

    def on_message(self, msg: Message, t: int) -> list[Message]:
        v, vec = msg.src, msg.payload
        if v not in self.neighbors:                # liên kết vừa đứt: bỏ
            return []
        link = self.neighbors[v]
        changed = False
        for d in sorted(set(vec) | set(self.table)):
            if d == self.id:
                continue
            via_v = min(self.inf, link + vec.get(d, self.inf))
            cur_cost, cur_nh = self.table.get(d, (self.inf, None))
            new = None
            if cur_nh == v:
                # Đường hiện tại đi qua v: PHẢI theo v dù cost tăng.
                if via_v != cur_cost:
                    new = (via_v, v) if via_v < self.inf else (self.inf, None)
            elif via_v < cur_cost:
                new = (via_v, v)
            if new is not None:
                self.table[d] = new
                changed = True
        return self.advertise() if (changed and self.triggered) else []

    def on_link_change(self, nbr: str, cost: int | None, t: int) -> list[Message]:
        # Simulator đã cập nhật self.neighbors; chi phí cũ lấy từ self.link_cost.
        old = self.link_cost.get(nbr)
        if cost is None:                           # liên kết đứt
            self.link_cost.pop(nbr, None)
            for d, (_, nh) in list(self.table.items()):
                if nh == nbr:
                    self.table[d] = (self.inf, None)
        else:
            self.link_cost[nbr] = cost
            if old is None:                        # liên kết hồi phục
                if cost < self.table[nbr][0]:
                    self.table[nbr] = (cost, nbr)
            else:                                  # đổi chi phí
                delta = cost - old
                for d, (c, nh) in list(self.table.items()):
                    if nh == nbr:
                        nc = c + delta
                        self.table[d] = (nc, nbr) if nc < self.inf else (self.inf, None)
        return self.advertise() if self.triggered else []