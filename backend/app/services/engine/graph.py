"""A saved workflow seen as a graph.

Nodes come from the nodes table; edges from workflows.edges, each
{source, target, sourceHandle}. sourceHandle names the output the wire
leaves from: main, or true/false on an If / Else (each/done on a loop).
"""

from collections import defaultdict, deque
from dataclasses import dataclass, field
from typing import Any


@dataclass
class Graph:
    nodes: dict[str, dict[str, Any]]
    edges: list[dict[str, Any]]
    outgoing: dict[str, list[dict[str, Any]]] = field(default_factory=lambda: defaultdict(list))
    incoming: dict[str, list[dict[str, Any]]] = field(default_factory=lambda: defaultdict(list))

    @classmethod
    def build(cls, nodes: list[dict[str, Any]], edges: list[dict[str, Any]]) -> "Graph":
        g = cls(nodes={n["node_id"]: n for n in nodes}, edges=[])
        for e in edges:
            e = {**e, "sourceHandle": e.get("sourceHandle") or "main"}
            g.edges.append(e)
            g.outgoing[e["source"]].append(e)
            g.incoming[e["target"]].append(e)
        return g

    def triggers(self) -> list[str]:
        return [nid for nid, n in self.nodes.items() if n.get("node_type") == "trigger"]

    def reachable_from(self, start: str) -> set[str]:
        seen, queue = {start}, deque([start])
        while queue:
            for e in self.outgoing.get(queue.popleft(), []):
                if e["target"] in self.nodes and e["target"] not in seen:
                    seen.add(e["target"])
                    queue.append(e["target"])
        return seen

    def ancestors(self, node_id: str) -> set[str]:
        """Every node that comes before node_id along the wires."""
        seen, queue = set(), deque([node_id])
        while queue:
            for e in self.incoming.get(queue.popleft(), []):
                src = e["source"]
                if src in self.nodes and src not in seen and src != node_id:
                    seen.add(src)
                    queue.append(src)
        return seen

    def find_cycle(self) -> list[str] | None:
        """Return the node ids of one circular path, or None.

        Repeating is only allowed through a loop node, so wires that lead
        back into a loop node are ignored here.
        """
        white, grey, black = 0, 1, 2
        colour = {nid: white for nid in self.nodes}
        stack: list[str] = []

        def visit(nid: str) -> list[str] | None:
            colour[nid] = grey
            stack.append(nid)
            for e in self.outgoing.get(nid, []):
                tgt = e["target"]
                if tgt not in self.nodes or self.nodes[tgt].get("node_type") == "loop":
                    continue
                if colour[tgt] == grey:
                    return stack[stack.index(tgt) :]
                if colour[tgt] == white and (found := visit(tgt)):
                    return found
            stack.pop()
            colour[nid] = black
            return None

        for nid in self.nodes:
            if colour[nid] == white and (found := visit(nid)):
                return found
        return None

    def run_order(self) -> list[str]:
        """Nodes in an order where every node comes after all its inputs."""
        indegree = {nid: 0 for nid in self.nodes}
        for e in self.edges:
            if e["source"] in self.nodes and e["target"] in self.nodes:
                indegree[e["target"]] += 1
        queue = deque(sorted(nid for nid, d in indegree.items() if d == 0))
        order = []
        while queue:
            nid = queue.popleft()
            order.append(nid)
            for e in self.outgoing.get(nid, []):
                tgt = e["target"]
                if tgt in indegree:
                    indegree[tgt] -= 1
                    if indegree[tgt] == 0:
                        queue.append(tgt)
        return order