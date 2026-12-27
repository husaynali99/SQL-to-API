"""Tests for the Click CLI (validate, init)."""

from __future__ import annotations

from pathlib import Path

from click.testing import CliRunner

from sql_to_api.cli import main


def test_cli_validate_success_and_failure(fixtures_dir: Path) -> None:
    runner = CliRunner()

    ok = runner.invoke(main, ["validate", str(fixtures_dir)])
    assert ok.exit_code == 0
    assert "Validated 2 SQL query file(s) successfully." in ok.output

    invalid_dir = fixtures_dir.parent / "invalid"
    bad = runner.invoke(main, ["validate", str(invalid_dir)])
    assert bad.exit_code != 0


def test_cli_init_scaffolds_files(tmp_path: Path) -> None:
    runner = CliRunner()
    res = runner.invoke(main, ["init", str(tmp_path)])
    assert res.exit_code == 0
    assert (tmp_path / "queries" / "hello.sql").exists()
    assert (tmp_path / ".env.example").exists()
