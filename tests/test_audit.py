import json

from safe_mcp_opcua.audit import AuditLog, verify


def test_chain_verifies(tmp_path):
    log = AuditLog(tmp_path / "audit.jsonl")
    for i in range(5):
        log.append("tool", n=i)
    assert verify(log.path) == (True, None)


def test_tampering_is_detected(tmp_path):
    log = AuditLog(tmp_path / "audit.jsonl")
    for i in range(5):
        log.append("tool", n=i)
    lines = log.path.read_text().splitlines()
    entry = json.loads(lines[2])
    entry["n"] = 99
    lines[2] = json.dumps(entry)
    log.path.write_text("\n".join(lines) + "\n")
    assert verify(log.path) == (False, 3)


def test_deleted_line_is_detected(tmp_path):
    log = AuditLog(tmp_path / "audit.jsonl")
    for i in range(4):
        log.append("tool", n=i)
    lines = log.path.read_text().splitlines()
    del lines[1]
    log.path.write_text("\n".join(lines) + "\n")
    ok, line = verify(log.path)
    assert not ok and line == 2
