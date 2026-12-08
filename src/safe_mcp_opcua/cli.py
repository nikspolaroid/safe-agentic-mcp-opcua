"""Operator CLI. Runs as a separate process from the agent, so the model can never approve
its own proposals.

    safe-mcp-admin list
    safe-mcp-admin approve P-1a2b3c4d --operator alice
    safe-mcp-admin reject  P-1a2b3c4d --operator alice
    safe-mcp-admin stop | resume
    safe-mcp-admin verify-log
"""

from __future__ import annotations

import argparse
import getpass
import sys
import time

from . import config
from .audit import AuditLog, verify
from .killswitch import KillSwitch
from .policy import Policy
from .proposals import PENDING, ProposalError, ProposalStore


def main(argv: list[str] | None = None) -> int:
    s = config.load()
    ap = argparse.ArgumentParser(prog="safe-mcp-admin", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list", help="show pending proposals")
    for name in ("approve", "reject"):
        p = sub.add_parser(name)
        p.add_argument("proposal_id")
        p.add_argument("--operator", default=getpass.getuser())
    sub.add_parser("stop", help="engage the kill switch")
    sub.add_parser("resume", help="release the kill switch")
    sub.add_parser("verify-log", help="check the audit log hash chain")
    args = ap.parse_args(argv)

    policy = Policy.load(s.policy_path)
    store = ProposalStore(s.proposals_path, policy.approval_expiry)
    audit = AuditLog(s.audit_path)
    kill = KillSwitch(s.killswitch_path)

    if args.cmd == "list":
        pending = store.list(PENDING)
        if not pending:
            print("No pending proposals.")
        for p in pending:
            left = int(p.expires - time.time())
            print(f"{p.id}  {p.summary():40s}  {left:>3d}s left  reason: {p.reason}")
        print(f"Kill switch: {'ENGAGED' if kill.engaged else 'off'}")
    elif args.cmd in ("approve", "reject"):
        try:
            p = store.decide(args.proposal_id, args.cmd == "approve", args.operator)
        except ProposalError as e:
            print(f"error: {e}", file=sys.stderr)
            return 1
        audit.append(p.status, proposal=p.id, operator=args.operator, action=p.summary())
        print(f"{p.id} {p.status} by {args.operator}")
    elif args.cmd == "stop":
        kill.engage(getpass.getuser())
        audit.append("kill_switch", engaged=True, operator=getpass.getuser())
        print("Kill switch engaged: no proposal can execute.")
    elif args.cmd == "resume":
        kill.release()
        audit.append("kill_switch", engaged=False, operator=getpass.getuser())
        print("Kill switch released.")
    elif args.cmd == "verify-log":
        ok, line = verify(s.audit_path)
        print("Audit log intact." if ok else f"Audit log TAMPERED at line {line}.")
        return 0 if ok else 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
