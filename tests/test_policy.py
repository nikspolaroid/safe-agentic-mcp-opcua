from safe_mcp_opcua.policy import Action


def test_setpoint_within_limits_is_allowed(policy):
    d = policy.evaluate(Action("Motor1", "setpoint", "Speed", 1100), "Running", 900)
    assert d.allowed, d.reasons


def test_setpoint_above_max_is_refused(policy):
    d = policy.evaluate(Action("Motor1", "setpoint", "Speed", 5000), "Running", 900)
    assert not d.allowed
    assert any("outside the allowed range" in r for r in d.reasons)


def test_step_change_too_large_is_refused(policy):
    d = policy.evaluate(Action("Motor1", "setpoint", "Speed", 1400), "Running", 900)
    assert not d.allowed
    assert any("maximum step" in r for r in d.reasons)


def test_setpoint_in_fault_state_is_refused(policy):
    d = policy.evaluate(Action("Motor2", "setpoint", "Speed", 600), "Fault", 0)
    assert not d.allowed
    assert any("state 'Fault'" in r for r in d.reasons)


def test_unknown_machine_is_refused(policy):
    d = policy.evaluate(Action("Robot9", "method", "Start"), "Stopped")
    assert not d.allowed


def test_method_not_on_allowlist_is_refused(policy):
    d = policy.evaluate(Action("Motor1", "method", "FactoryReset"), "Stopped")
    assert not d.allowed


def test_start_needs_stopped_state(policy):
    assert policy.evaluate(Action("Motor1", "method", "Start"), "Stopped").allowed
    assert not policy.evaluate(Action("Motor1", "method", "Start"), "Fault").allowed


def test_non_writable_variable_is_refused(policy):
    d = policy.evaluate(Action("Motor1", "setpoint", "Temperature", 20), "Running", 50)
    assert not d.allowed


def test_rate_limit(policy):
    a = Action("Motor1", "method", "Stop")
    results = [policy.evaluate(a, "Running", now=1000.0 + i).allowed for i in range(8)]
    assert results[:6] == [True] * 6
    assert results[6:] == [False, False]
    assert policy.evaluate(a, "Running", now=1100.0).allowed  # window has passed
