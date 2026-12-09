import heapq
from collections.abc import Iterable, Mapping

from src.core import Message, Node


def shortest_paths(
    graph: Mapping[str, Mapping[str, int]], source: str
) -> dict[str, tuple[int, str]]:
    # Dijkstra dùng heapq. Trả về {đích: (chi phí, next hop đầu tiên)}, không có source.
    # Heap sắp theo (chi phí, tên nút, next hop) nên khi hai đường bằng chi phí thì
    # luôn chọn next hop có tên nhỏ hơn, kết quả không phụ thuộc thứ tự trong dict.
    done: dict[str, tuple[int, str]] = {}
    heap = [(0, source, "")]
    while heap:
        dist, node, first_hop = heapq.heappop(heap)
        if node in done:
            continue
        done[node] = (dist, first_hop)
        for nbr, cost in graph.get(node, {}).items():
            if nbr not in done:
                # đi ra từ source thì next hop chính là láng giềng đó
                hop = nbr if node == source else first_hop
                heapq.heappush(heap, (dist + cost, nbr, hop))
    del done[source]
    return done


class LinkStateNode(Node):
    # Mỗi nút giữ LSDB = {nút phát: (số thứ tự, {láng giềng: chi phí})}.
    # `inf` là chi phí ghi vào bảng cho đích không tới được.
    # Bảng có một mục cho mỗi nút khác trong topology.

    def __init__(self, node_id: str, *, inf: int, node_ids: Iterable[str]) -> None:
        if type(inf) is not int or inf <= 0:
            raise ValueError("inf must be a positive integer")
        super().__init__(node_id)
        self.inf = inf
        self._destinations = tuple(sorted(set(node_ids) - {node_id}))
        self.lsdb: dict[str, tuple[int, dict[str, int]]] = {}

    def on_start(self, t: int) -> list[Message]:
        messages = self._originate()
        self._recompute()
        return messages

    def on_message(self, msg: Message, t: int) -> list[Message]:
        origin, seq, links = msg.payload
        if origin in self.lsdb and self.lsdb[origin][0] >= seq:
            return []  # LSA cũ hoặc trùng thì bỏ, flooding dừng ở đây
        self.lsdb[origin] = (seq, dict(links))
        self._recompute()
        return self._flood(origin, exclude=msg.src)

    def on_link_change(self, nbr: str, cost: int | None, t: int) -> list[Message]:
        # Simulator đã cập nhật neighbors nên đọc chi phí cũ từ LSA gần nhất.
        previous_cost = self.lsdb.get(self.id, (0, {}))[1].get(nbr)
        if previous_cost == cost:
            return []

        messages = self._originate()
        if previous_cost is None and cost is not None:
            # Liên kết mới nối lại: gửi cả LSDB cho nbr để hai phần mạng từng
            # bị tách đồng bộ lại. LSA của chính mình đã gửi ở _originate rồi.
            for origin, (seq, links) in sorted(self.lsdb.items()):
                if origin != self.id:
                    lsa = (origin, seq, dict(links))
                    messages.append(Message(self.id, nbr, "LSA", lsa, len(links)))
        self._recompute()
        return messages

    def _originate(self) -> list[Message]:
        # Tạo LSA mới của chính mình: tăng số thứ tự, ghi lại các láng giềng hiện tại
        seq = self.lsdb[self.id][0] + 1 if self.id in self.lsdb else 1
        self.lsdb[self.id] = (seq, dict(sorted(self.neighbors.items())))
        return self._flood(self.id, exclude=None)

    def _flood(self, origin: str, exclude: str | None) -> list[Message]:
        # Gửi LSA của `origin` cho mọi láng giềng, trừ nơi vừa gửi tới (exclude).
        # size = số liên kết trong LSA, để tính số entry.
        seq, links = self.lsdb[origin]
        return [
            Message(self.id, nbr, "LSA", (origin, seq, dict(links)), len(links))
            for nbr in sorted(self.neighbors)
            if nbr != exclude
        ]

    def _recompute(self) -> None:
        graph: dict[str, dict[str, int]] = {}
        for origin, (_, links) in self.lsdb.items():
            for other, cost in links.items():
                # Chỉ dùng liên kết khi cả hai đầu cùng quảng bá, tránh dùng LSA cũ
                # của nút đã mất liên kết. Nếu hai đầu đang báo chi phí khác nhau
                # (đang cập nhật dở) thì lấy số lớn hơn.
                other_cost = self.lsdb.get(other, (0, {}))[1].get(origin)
                if other_cost is not None:
                    graph.setdefault(origin, {})[other] = max(cost, other_cost)

        paths = shortest_paths(graph, self.id)
        table: dict[str, tuple[int, str | None]] = {}
        for dest in self._destinations:
            cost, hop = paths.get(dest, (self.inf, None))
            table[dest] = (cost, hop) if cost < self.inf else (self.inf, None)
        self.table = table
