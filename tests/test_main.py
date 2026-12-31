"""Tests for main.py: CLI entry point, claude CLI check, session flag extraction."""

from unittest.mock import patch

import pytest

from shipwright.company.employee import Employee, MemberResult
from shipwright.interfaces.cli import run_oneshot
from shipwright.main import _check_claude_cli, _extract_session_flag, main


class TestExtractSessionFlag:
    def test_no_session_flag(self):
        name, remaining = _extract_session_flag(["hire", "backend-dev"])
        assert name == "default"
        assert remaining == ["hire", "backend-dev"]

    def test_session_flag(self):
        name, remaining = _extract_session_flag(["--session", "myproject", "hire", "backend-dev"])
        assert name == "myproject"
        assert remaining == ["hire", "backend-dev"]

    def test_session_flag_at_end(self):
        name, remaining = _extract_session_flag(["status", "--session", "myproject"])
        assert name == "myproject"
        assert remaining == ["status"]

    def test_empty_args(self):
        name, remaining = _extract_session_flag([])
        assert name == "default"
        assert remaining == []

    def test_session_flag_missing_value(self):
        with pytest.raises(SystemExit):
            _extract_session_flag(["--session"])


class TestCheckClaudeCLI:
    def test_claude_found(self):
        with patch("shutil.which", return_value="/usr/local/bin/claude"):
            # Should not raise
            _check_claude_cli()

    def test_claude_not_found(self):
        with patch("shutil.which", return_value=None), pytest.raises(SystemExit):
            _check_claude_cli()


@pytest.mark.parametrize("command", ["hire", "talk", "fire", "assign"])
def test_main_propagates_oneshot_exit_code(config, command):
    with (
        patch("sys.argv", ["shipwright", command, "Bea", "task"]),
        patch("shipwright.main._check_claude_cli"),
        patch("shipwright.main.load_config", return_value=config),
        patch("shipwright.main.setup_logging"),
        patch("signal.signal"),
        patch("shipwright.interfaces.cli.run_oneshot", return_value=7),
        pytest.raises(SystemExit) as exc,
    ):
        main()
    assert exc.value.code == 7


@pytest.mark.parametrize("is_error", [True, False])
async def test_oneshot_assignment_status_and_history(config, capsys, is_error):
    assert await run_oneshot(config, "hire qa-engineer as Bea") == 0
    result = MemberResult(output="Same response", is_error=is_error)
    with patch.object(Employee, "run", return_value=result):
        code = await run_oneshot(config, 'assign Bea "Suggest a smoke test"')
    assert code == int(is_error)
    assert await run_oneshot(config, "history Bea") == 0
    marker = "✗" if is_error else "✓"
    assert any(
        marker in line and "Suggest a smoke test" in line
        for line in capsys.readouterr().out.splitlines()
    )


async def test_oneshot_cto_failure(config):
    result = MemberResult(output="Unavailable", is_error=True)
    with patch.object(Employee, "run", return_value=result):
        assert await run_oneshot(config, "plan a feature") == 1
