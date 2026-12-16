"""Knowledge graph — master §C.

Typed nodes/edges with provenance; typed relationship registry; deterministic
validation; traversal; SQLite storage (kg_nodes, kg_edges).
"""

from .graph import InvestigationGraph
from .relationships import is_valid_relationship, validate_relationship
from .schema import GraphEdge, GraphNode, NodeType, new_graph_node_id
from .storage import (
    ORMGraphEdge,
    ORMGraphNode,
    get_graph_edge,
    get_graph_node,
    list_graph_edges,
    list_graph_nodes,
    save_graph_edge,
    save_graph_node,
)

__all__ = [
    "InvestigationGraph",
    "GraphEdge",
    "GraphNode",
    "NodeType",
    "ORMGraphEdge",
    "ORMGraphNode",
    "get_graph_edge",
    "get_graph_node",
    "is_valid_relationship",
    "list_graph_edges",
    "list_graph_nodes",
    "new_graph_node_id",
    "save_graph_edge",
    "save_graph_node",
    "validate_relationship",
]
