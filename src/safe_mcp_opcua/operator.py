"""Operator actions shared by the admin CLI and the LangGraph runner.

Only a human calls these. No MCP tool exposes them, so the model can never approve
its own proposal.
"""

from __future__ import annotations

from .audit import AuditLog
from .config import Settings
from .policy import Policy
from .proposals import Proposal, ProposalStore


def decide(settings: Settings, proposal_id: str, approve: bool, operator: str) -> Proposal:
    policy = Policy.load(settings.policy_path)
    store = ProposalStore(settings.proposals_path, policy.approval_expiry)
    p = store.decide(proposal_id, approve, operator)
    AuditLog(settings.audit_path).append(p.status, proposal=p.id, operator=operator, action=p.summary())
    return p
