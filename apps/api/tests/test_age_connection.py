from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from app.graph import connection


@pytest.mark.parametrize("mode,loads", [(None, True), ("0", True), ("1", False)])
def test_age_initialization_preserves_scoped_settings(monkeypatch, mode, loads):
    if mode is None:
        monkeypatch.delenv("AGE_PRELOADED", raising=False)
    else:
        monkeypatch.setenv("AGE_PRELOADED", mode)
    driver = Mock()
    session = Mock()
    session.connection.return_value = SimpleNamespace(connection=SimpleNamespace(driver_connection=driver))
    assert connection(session) is driver
    expected = (["LOAD 'age'"] if loads else []) + [
        "SET LOCAL search_path=ag_catalog,public", "SET LOCAL statement_timeout='10s'"]
    assert [call.args[0] for call in driver.execute.call_args_list] == expected


def test_bad_mode_fails_before_database_access(monkeypatch):
    monkeypatch.setenv("AGE_PRELOADED", "yes")
    session = Mock()
    with pytest.raises(RuntimeError, match="AGE_PRELOADED"):
        connection(session)
    session.connection.assert_not_called()


def test_preloaded_failure_is_not_retried_with_load(monkeypatch):
    monkeypatch.setenv("AGE_PRELOADED", "1")
    driver = Mock()
    driver.execute.side_effect = RuntimeError("unavailable")
    session = Mock()
    session.connection.return_value = SimpleNamespace(connection=SimpleNamespace(driver_connection=driver))
    with pytest.raises(RuntimeError, match="unavailable"):
        connection(session)
    assert [call.args[0] for call in driver.execute.call_args_list] == ["SET LOCAL search_path=ag_catalog,public"]
