# IEC 62443-3-3 mapping (draft)

> Draft for the case study. Verify each System Requirement (SR) number and wording against the standard before relying on it.

| Gateway control | Related SR | Evidence in this repo |
|---|---|---|
| Gateway has its own OPC UA identity and certificate | SR 1.1 Human user identification and authentication; SR 1.2 Software process and device identification and authentication | `opcua_client.py`, `OPCUA_USER` setting (v0.4: certificates) |
| Least-privilege OPC UA role, tool tiers, allowlist | SR 2.1 Authorization enforcement | `policies/default.yaml`, `policy.py` |
| Operator approval in a separate process | SR 2.1 Authorization enforcement (dual control) | `proposals.py`, `cli.py` |
| Range, step and state checks; untrusted text wrapping | SR 3.5 Input validation | `policy.py`, `sanitize.py` |
| Every call and decision logged with time stamps | SR 2.8 Auditable events; SR 2.9 Audit storage capacity | `audit.py` |
| Hash-chained log, `verify-log` | SR 3.9 Protection of audit information | `audit.py`, `cli.py` |
| Kill switch, dry-run, server interlocks | SR 3.6 Deterministic output; SR 7.6 Network and security configuration settings | `killswitch.py`, `sim.py` |

## Zones and conduits

- **Zone: cell** (OPC UA server, drives). Security level target to be defined.
- **Zone: AI services** (agent host, gateway). The gateway is the only conduit from this zone into the cell zone.
- **Conduit: gateway to cell** over OPC UA with SignAndEncrypt (v0.4).
- **Conduit: operator to gateway** through the admin CLI on the gateway host.
