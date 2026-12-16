"""External signed audit checkpoints (local trust anchor; external storage not configured)."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from pharmaguard.domain.enums import ActorType
from pharmaguard.domain.ids import new_id
from pharmaguard.domain.models.audit import AuditEvent
from pharmaguard.governance import checkpoint as cp
from pharmaguard.storage.sqlite import append_audit_event, list_audit_events


def _events(db_session, entity="INV-CHK") -> list:
    for action in ("created", "updated", "reviewed"):
        append_audit_event(db_session, AuditEvent(
            event_id=new_id("EVT"), actor_id="tester", actor_type=ActorType.HUMAN,
            action=action, entity_type="investigation", entity_id=entity, event_type="audited",
        ))
    return [e.model_dump(mode="json") for e in list_audit_events(db_session, entity_id=entity)]


@pytest.fixture()
def keys(tmp_path):
    private, public = tmp_path / "keys" / "checkpoint_ed25519.pem", tmp_path / "keys" / "checkpoint_ed25519.pub.pem"
    cp.generate_keypair(private, public)
    return private, public


@pytest.fixture()
def events(db_session):
    return _events(db_session)


def _signed(events, keys, **kwargs):
    payload = cp.build_payload(events, checkpoint_id=kwargs.pop("checkpoint_id", "C1"),
                              key_id="k1", source="pharmaguard", **kwargs)
    return cp.sign(payload, keys[0])


def test_valid_checkpoint(events, keys):
    signed = _signed(events, keys)
    ok, issues = cp.verify_signature(signed, keys[1])
    assert ok, issues
    ok, issues = cp.verify_against_chain(signed, events)
    assert ok, issues


def test_altered_payload_detected(events, keys):
    signed = _signed(events, keys)
    signed["audit_terminal_hash"] = "f" * 64
    ok, issues = cp.verify_signature(signed, keys[1])
    assert not ok
    assert any("payload hash" in i for i in issues)


def test_altered_signature_detected(events, keys):
    signed = _signed(events, keys)
    signed["signature"] = "A" + signed["signature"][1:]
    ok, issues = cp.verify_signature(signed, keys[1])
    assert not ok


def test_wrong_public_key_detected(events, keys, tmp_path):
    signed = _signed(events, keys)
    other_priv, other_pub = tmp_path / "other.pem", tmp_path / "other.pub.pem"
    cp.generate_keypair(other_priv, other_pub)
    ok, _ = cp.verify_signature(signed, other_pub)
    assert not ok


def test_chain_rewrite_detected(events, keys):
    # A full-chain rewrite changes the terminal hash anchored by the checkpoint.
    signed = _signed(events, keys)
    tampered = [dict(e) for e in events]
    tampered[-1]["event_hash"] = "e" * 64
    ok, issues = cp.verify_against_chain(signed, tampered)
    assert not ok
    assert any("rewrite" in i for i in issues)


def test_early_event_tamper_needs_chain_verification(events, keys):
    # Documented limit: a checkpoint anchors the terminal hash, so an early
    # event edit is caught by verify_chain (hash linkage), not by the checkpoint.
    from pharmaguard.governance.audit_chain import verify_chain

    signed = _signed(events, keys)
    tampered = [dict(e) for e in events]
    tampered[1]["action"] = "edited"
    ok_chain, _ = verify_chain(tampered)
    assert not ok_chain
    ok_cp, _ = cp.verify_against_chain(signed, tampered)
    assert ok_cp  # checkpoint alone is not sufficient for that case


def test_rollback_detected(events, keys):
    signed = _signed(events, keys)
    ok, issues = cp.verify_against_chain(signed, events[:2])
    assert not ok
    assert any("rollback" in i for i in issues)


def test_sequence_reorder_duplicate_and_timestamp(events, keys):
    c1 = _signed(events, keys, checkpoint_id="C1", signed_at=1000)
    c2 = _signed(events, keys, checkpoint_id="C2", previous=c1, signed_at=900)
    ok, issues = cp.verify_sequence([c1, c2])
    assert not ok
    assert any("timestamp" in i for i in issues)
    assert any("sequence not increasing" in i for i in issues)
    ok, issues = cp.verify_sequence([c2, c1])
    assert not ok
    ok, issues = cp.verify_sequence([c1, c1])
    assert not ok


def test_valid_sequence(events, keys):
    c1 = _signed(events[:2], keys, checkpoint_id="C1", signed_at=1000)
    c2 = _signed(events, keys, checkpoint_id="C2", previous=c1, signed_at=1001)
    ok, issues = cp.verify_sequence([c1, c2])
    assert ok, issues


def test_missing_checkpoints(tmp_path):
    assert cp.load_checkpoints(tmp_path) == []


def test_append_and_load(tmp_path, events, keys):
    signed = _signed(events, keys)
    cp.append_checkpoint(tmp_path, signed)
    cp.append_checkpoint(tmp_path, signed)
    loaded = cp.load_checkpoints(tmp_path)
    assert len(loaded) == 2


def test_unavailable_destination_fails(tmp_path, events, keys):
    target = tmp_path / "not_a_dir"
    target.write_text("x", encoding="utf-8")
    with pytest.raises((OSError, FileExistsError)):
        cp.append_checkpoint(target, _signed(events, keys))


def test_keys_refuse_overwrite(tmp_path):
    priv, pub = tmp_path / "a.pem", tmp_path / "a.pub.pem"
    cp.generate_keypair(priv, pub)
    with pytest.raises(FileExistsError):
        cp.generate_keypair(priv, pub)


def test_checkpoint_is_separate_from_database(tmp_path, events, keys):
    signed = _signed(events, keys)
    path = cp.append_checkpoint(tmp_path / "external", signed)
    assert path.is_file()
    assert "pharmaguard.db" not in path.name
    assert json.loads(path.read_text(encoding="utf-8").splitlines()[0])["checkpoint_id"] == "C1"
