"""KG storage — master §C.

Tables: `kg_nodes`, `kg_edges` (SQLite, master §8). Every relationship
retains provenance (master §C). Storage returns typed domain models.
"""

from __future__ import annotations

import json
from typing import List, Optional

from sqlalchemy import Column, Integer, String

from ..storage.sqlite import Base
from .schema import GraphEdge, GraphNode


def _or(value) -> str:
    return json.dumps(value, default=str, sort_keys=True)


class ORMGraphNode(Base):
    """Master §C `kg_nodes` — typed node with provenance."""

    __tablename__ = "kg_nodes"

    node_id = Column(String, primary_key=True)
    entity_type = Column(String, index=True, nullable=False)
    investigation_id = Column(String, index=True, nullable=True)
    attributes = Column(String, default="{}", nullable=False)
    provenance_evidence_ids = Column(String, default="[]", nullable=False)
    created_at = Column(Integer, nullable=False)


class ORMGraphEdge(Base):
    """Master §C `kg_edges` — typed relationship with provenance."""

    __tablename__ = "kg_edges"

    edge_id = Column(String, primary_key=True)
    source_node_id = Column(String, index=True, nullable=False)
    target_node_id = Column(String, index=True, nullable=False)
    relation = Column(String, nullable=False)
    source_type = Column(String, nullable=False)
    target_type = Column(String, nullable=False)
    investigation_id = Column(String, index=True, nullable=True)
    attributes = Column(String, default="{}", nullable=False)
    provenance_evidence_ids = Column(String, default="[]", nullable=False)
    created_at = Column(Integer, nullable=False)


# ---------------------------------------------------------------------------
# Converters
# ---------------------------------------------------------------------------

def _node_to_orm(node: GraphNode) -> ORMGraphNode:
    return ORMGraphNode(
        node_id=node.node_id,
        entity_type=node.entity_type,
        investigation_id=node.investigation_id,
        attributes=_or(node.attributes),
        provenance_evidence_ids=_or(node.provenance_evidence_ids),
        created_at=node.created_at,
    )


def _node_from_orm(row: ORMGraphNode) -> GraphNode:
    return GraphNode(
        node_id=row.node_id,
        entity_type=row.entity_type,
        investigation_id=row.investigation_id,
        attributes=json.loads(row.attributes),
        provenance_evidence_ids=json.loads(row.provenance_evidence_ids),
        created_at=row.created_at,
    )


def _edge_to_orm(edge: GraphEdge) -> ORMGraphEdge:
    return ORMGraphEdge(
        edge_id=edge.edge_id,
        source_node_id=edge.source_node_id,
        target_node_id=edge.target_node_id,
        relation=edge.relation,
        source_type=edge.source_type,
        target_type=edge.target_type,
        investigation_id=edge.investigation_id,
        attributes=_or(edge.attributes),
        provenance_evidence_ids=_or(edge.provenance_evidence_ids),
        created_at=edge.created_at,
    )


def _edge_from_orm(row: ORMGraphEdge) -> GraphEdge:
    return GraphEdge(
        edge_id=row.edge_id,
        source_node_id=row.source_node_id,
        target_node_id=row.target_node_id,
        relation=row.relation,
        source_type=row.source_type,
        target_type=row.target_type,
        investigation_id=row.investigation_id,
        attributes=json.loads(row.attributes),
        provenance_evidence_ids=json.loads(row.provenance_evidence_ids),
        created_at=row.created_at,
    )


# ---------------------------------------------------------------------------
# CRUD — kg_nodes / kg_edges (master §C)
# ---------------------------------------------------------------------------

def save_graph_node(session, node: GraphNode) -> GraphNode:
    """Upsert a node (dedup by `node_id`)."""
    existing = session.get(ORMGraphNode, node.node_id)
    orm = _node_to_orm(node)
    if existing is None:
        session.add(orm)
    else:
        session.merge(orm)
    session.commit()
    return node


def get_graph_node(session, node_id: str) -> Optional[GraphNode]:
    row = session.get(ORMGraphNode, node_id)
    return _node_from_orm(row) if row else None


def list_graph_nodes(
    session,
    entity_type: Optional[str] = None,
    investigation_id: Optional[str] = None,
    limit: int = 500,
) -> List[GraphNode]:
    q = session.query(ORMGraphNode).order_by(ORMGraphNode.created_at)
    if entity_type:
        q = q.filter(ORMGraphNode.entity_type == entity_type)
    if investigation_id:
        q = q.filter(ORMGraphNode.investigation_id == investigation_id)
    return [_node_from_orm(r) for r in q.limit(limit).all()]


def save_graph_edge(session, edge: GraphEdge) -> GraphEdge:
    """Upsert an edge (dedup by `edge_id`); relationship already validated."""
    existing = session.get(ORMGraphEdge, edge.edge_id)
    orm = _edge_to_orm(edge)
    if existing is None:
        session.add(orm)
    else:
        session.merge(orm)
    session.commit()
    return edge


def get_graph_edge(session, edge_id: str) -> Optional[GraphEdge]:
    row = session.get(ORMGraphEdge, edge_id)
    return _edge_from_orm(row) if row else None


def list_graph_edges(
    session,
    investigation_id: Optional[str] = None,
    source_node_id: Optional[str] = None,
    target_node_id: Optional[str] = None,
) -> List[GraphEdge]:
    q = session.query(ORMGraphEdge)
    if investigation_id:
        q = q.filter(ORMGraphEdge.investigation_id == investigation_id)
    if source_node_id:
        q = q.filter(ORMGraphEdge.source_node_id == source_node_id)
    if target_node_id:
        q = q.filter(ORMGraphEdge.target_node_id == target_node_id)
    return [_edge_from_orm(r) for r in q.all()]
