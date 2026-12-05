from edge_runner.reconcile import MAX_ALIVE, STANDARD_LIFETIME_MINUTES, plan

NOW = 1_700_000_000


def inventory(*sessions):
    return {"sessions": [{"id": i, "status": s, "created_at": c} for i, s, c in sessions]}


def test_empty_pool_dispatches():
    result = plan(inventory(), NOW)
    assert result.dispatch
    assert result.cancel == []
    assert result.duration_minutes == STANDARD_LIFETIME_MINUTES


def test_fresh_session_is_left_alone():
    result = plan(inventory((1, "in_progress", NOW - 60)), NOW)
    assert not result.dispatch
    assert result.cancel == []


def test_old_session_gets_a_standby():
    result = plan(inventory((1, "in_progress", NOW - STANDARD_LIFETIME_MINUTES * 60)), NOW)
    assert result.dispatch
    assert "standby" in result.reason


def test_surplus_is_retired_oldest_first():
    result = plan(inventory((1, "in_progress", NOW - 900), (2, "in_progress", NOW - 600), (3, "in_progress", NOW - 300)), NOW)
    assert result.cancel == [1]
    assert not result.dispatch


def test_completed_sessions_do_not_count():
    result = plan(inventory((1, "completed", NOW - 9_000), (2, "in_progress", NOW - 60)), NOW)
    assert not result.dispatch
    assert result.cancel == []


def test_pending_states_count_as_alive():
    result = plan(inventory((1, "queued", NOW - 30)), NOW)
    assert not result.dispatch


def test_pool_budget_matches_the_documented_ceiling():
    assert MAX_ALIVE == 2
