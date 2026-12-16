"""Unit tests — Knowledge Graph (master §C).

Covers typed schemas, typed relationship validation (master §C — unsupported
relationships rejected), graph traversal, and SQLite storage.
"""

from __future__ import annotations

import pytest

from pharmaguard.knowledge_graph import (
    GraphEdge,
    GraphNode,
    InvestigationGraph,
    get_graph_edge,
    get_graph_node,
    is_valid_relationship,
    list_graph_edges,
    list_graph_nodes,
    new_graph_node_id,
    save_graph_edge,
    save_graph_node,
    validate_relationship,
)


def _node(
    node_id: str = "N-1",
    entity_type: str = "deviation",
    investigation_id: str = "INV-1",
) -> GraphNode:
    return GraphNode(
        node_id=node_id,
        entity_type=entity_type,
        investigation_id=investigation_id,
        attributes={"severity": 4},
    )


class TestSchema:
    def test_new_graph_node_id_unique_and_prefixed(self):
        assert new_graph_node_id("deviation") != new_graph_node_id("deviation")
        assert new_graph_node_id("sop").startswith("SOP-")

    def test_graph_node_defaults(self):
        n = _node()
        assert n.attributes == {"severity": 4}
        assert n.provenance_evidence_ids == []

    def test_graph_edge_provenance_defaults(self):
        e = GraphEdge(
            edge_id="E-1",
            source_node_id="N-1",
            target_node_id="N-2",
            relation="OCCURRED_DURING",
            source_type="deviation",
            target_type="process",
        )
        assert e.provenance_evidence_ids == []


class TestRelationshipValidation:
    def test_master_example_relationships_valid(self):
        # Master §C example: Deviation -OCCURRED_DURING-> Process etc.
        assert is_valid_relationship("deviation", "OCCURRED_DURING", "process")
        assert is_valid_relationship("deviation", "INVOLVED_EQUIPMENT", "equipment")
        assert is_valid_relationship("deviation", "ASSOCIATED_WITH", "batch")
        assert is_valid_relationship("deviation", "REFERENCES", "sop")
        assert is_valid_relationship("deviation", "HAS_EVIDENCE", "evidence")

    def test_unsupported_relationship_rejected(self):
        with pytest.raises(ValueError):
            validate_relationship("deviation", "PERFORMED_BY", "equipment")
        with pytest.raises(ValueError):
            validate_relationship("equipment", "FOO", "deviation")
        with pytest.raises(ValueError):
            validate_relationship("sop", "OCCURRED_DURING", "process")
        with pytest.raises(ValueError):
            validate_relationship("person_role", "MAINTAINED_BY", "person_role")


class TestGraph:
    def test_add_node_and_lookup(self):
        g = InvestigationGraph()
        n = _node()
        g.add_node(n)
        assert g.node(n.node_id) == n

    def test_add_edge_validates_relationship_and_endpoints(self):
        g = InvestigationGraph()
        d = _node("N-D", "deviation")
        p = _node("N-P", "process")
        g.add_node(d)
        g.add_node(p)
        edge = GraphEdge(
            edge_id="E-1",
            source_node_id=d.node_id,
            target_node_id=p.node_id,
            relation="OCCURRED_DURING",
            source_type="deviation",
            target_type="process",
            provenance_evidence_ids=["EV-1"],
        )
        g.add_edge(edge)
        assert g.edge("E-1") == edge
        # Endpoint must exist (master §C)
        with pytest.raises(ValueError):
            g.add_edge(
                GraphEdge(
                    edge_id="E-2",
                    source_node_id="N-MISSING",
                    target_node_id=p.node_id,
                    relation="OCCURRED_DURING",
                    source_type="deviation",
                    target_type="process",
                )
            )

    def test_nodes_for_investigation(self):
        g = InvestigationGraph()
        g.add_node(_node("N-1", investigation_id="INV-1"))
        g.add_node(_node("N-2", investigation_id="INV-2"))
        assert [n.node_id for n in g.nodes_for_investigation("INV-1")] == ["N-1"]
        assert g.nodes_for_investigation("INV-MISSING") == []

    def test_related_to_traverses(self):
        g = InvestigationGraph()
        d = _node("N-D", "deviation")
        p = _node("N-P", "process")
        b = _node("N-B", "batch")
        for n in (d, p, b):
            g.add_node(n)
        g.add_edge(GraphEdge(
            edge_id="E-1", source_node_id=d.node_id, target_node_id=p.node_id,
            relation="OCCURRED_DURING", source_type="deviation", target_type="process",
        ))
        g.add_edge(GraphEdge(
            edge_id="E-2", source_node_id=b.node_id, target_node_id=p.node_id,
            relation="MANUFACTURED_WITH", source_type="batch", target_type="process",
        ))
        assert {n.node_id for n in g.related_to(d.node_id, depth=1)} == {"N-P"}
        assert {n.node_id for n in g.related_to(p.node_id, depth=1, direction="in")} == {"N-D", "N-B"}
        assert {n.node_id for n in g.related_to(d.node_id, depth=1, direction="both")} == {"N-P"}
        assert g.related_to("N-MISSING") == []


class TestGraphStorage:
    def test_save_and_get_node(self, db_session):
        node = _node("N-1", investigation_id="INV-1")
        save_graph_node(db_session, node)
        got = get_graph_node(db_session, "N-1")
        assert got is not None and got.attributes == {"severity": 4}
        assert get_graph_node(db_session, "N-MISSING") is None
        listed = list_graph_nodes(db_session, entity_type="deviation")
        assert [n.node_id for n in listed] == ["N-1"]

    def test_save_and_get_edge(self, db_session):
        save_graph_node(db_session, _node("N-1", "deviation"))
        save_graph_node(db_session, _node("N-2", "process"))
        edge = GraphEdge(
            edge_id="E-1",
            source_node_id="N-1",
            target_node_id="N-2",
            relation="OCCURRED_DURING",
            source_type="deviation",
            target_type="process",
            provenance_evidence_ids=["EV-1"],
            investigation_id="INV-1",
        )
        save_graph_edge(db_session, edge)
        got = get_graph_edge(db_session, "E-1")
        assert got is not None and got.provenance_evidence_ids == ["EV-1"]
        assert [e.edge_id for e in list_graph_edges(db_session, investigation_id="INV-1")] == ["E-1"]
        assert get_graph_edge(db_session, "E-MISSING") is None
