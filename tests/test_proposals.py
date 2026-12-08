import pytest

from safe_mcp_opcua.proposals import ProposalError, ProposalStore


def store(tmp_path):
    return ProposalStore(tmp_path / "p.json", expiry_seconds=60)


def test_pending_proposal_cannot_execute(tmp_path):
    s = store(tmp_path)
    p = s.create("Motor1", "method", "Stop", None, "test", now=0)
    with pytest.raises(ProposalError):
        s.consume(p.id, now=1)


def test_approved_proposal_runs_once(tmp_path):
    s = store(tmp_path)
    p = s.create("Motor1", "method", "Stop", None, "test", now=0)
    s.decide(p.id, True, "alice", now=1)
    assert s.consume(p.id, now=2).status == "executed"
    with pytest.raises(ProposalError):
        s.consume(p.id, now=3)


def test_approval_expires(tmp_path):
    s = store(tmp_path)
    p = s.create("Motor1", "method", "Stop", None, "test", now=0)
    s.decide(p.id, True, "alice", now=1)
    with pytest.raises(ProposalError, match="expired"):
        s.consume(p.id, now=120)


def test_rejected_proposal_cannot_execute(tmp_path):
    s = store(tmp_path)
    p = s.create("Motor1", "method", "Stop", None, "test", now=0)
    s.decide(p.id, False, "alice", now=1)
    with pytest.raises(ProposalError, match="rejected"):
        s.consume(p.id, now=2)
