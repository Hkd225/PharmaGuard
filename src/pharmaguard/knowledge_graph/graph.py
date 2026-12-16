"""InvestigationGraph — master §C.

Typed networkx DiGraph; every edge retains provenance (master §C).
"""

from __future__ import annotations

from typing import Dict, List, Optional

import networkx as nx

from .relationships import validate_relationship
from .schema import GraphEdge, GraphNode


class InvestigationGraph:
    """Typed graph — every node/edge is a master §C model.

    `add_edge` validates the relationship (master §C, §2.4) and requires both
    endpoints to exist — relationships are never inferred from co-occurrence.
    """

    def __init__(self):
        self._nx = nx.DiGraph()
        self._nodes: Dict[str, GraphNode] = {}
        self._edges: Dict[str, GraphEdge] = {}

    # -- nodes ---------------------------------------------------------------

    def add_node(self, node: GraphNode) -> GraphNode:
        self._nx.add_node(node.node_id)
        self._nodes[node.node_id] = node
        return node

    def node(self, node_id: str) -> Optional[GraphNode]:
        return self._nodes.get(node_id)

    def nodes_for_investigation(self, investigation_id: str) -> List[GraphNode]:
        return [n for n in self._nodes.values() if n.investigation_id == investigation_id]

    # -- edges ----------------------------------------------------------------

    def add_edge(self, edge: GraphEdge) -> GraphEdge:
        """Add edge — validates relationship + endpoints (master §C, §2.4)."""
        validate_relationship(edge.source_type, edge.relation, edge.target_type)
        if edge.source_node_id not in self._nodes:
            raise ValueError(f"Source node {edge.source_node_id!r} does not exist (master §C)")
        if edge.target_node_id not in self._nodes:
            raise ValueError(f"Target node {edge.target_node_id!r} does not exist (master §C)")
        self._nx.add_edge(edge.source_node_id, edge.target_node_id, edge_id=edge.edge_id)
        self._edges[edge.edge_id] = edge
        return edge

    def edge(self, edge_id: str) -> Optional[GraphEdge]:
        return self._edges.get(edge_id)

    def edges_for_investigation(self, investigation_id: str) -> List[GraphEdge]:
        return [e for e in self._edges.values() if e.investigation_id == investigation_id]

    # -- traversal ------------------------------------------------------------

    def related_to(
        self, node_id: str, depth: int = 1, direction: str = "both"
    ) -> List[GraphNode]:
        """BFS over the graph — returns unique related nodes within `depth`."""
        if direction not in ("both", "in", "out"):
            raise ValueError("direction must be 'both', 'in', or 'out'")
        if node_id not in self._nx:
            return []
        seen = {node_id}
        current = [node_id]
        related: List[GraphNode] = []
        for _ in range(max(depth, 1)):
            nxt: List[str] = []
            for nid in current:
                neighbors: List[str] = []
                if direction in ("both", "out"):
                    neighbors += list(self._nx.successors(nid))
                if direction in ("both", "in"):
                    neighbors += list(self._nx.predecessors(nid))
                for n in neighbors:
                    if n not in seen:
                        seen.add(n)
                        nxt.append(n)
            related.extend(self._nodes[n] for n in nxt)
            current = nxt
        return related
