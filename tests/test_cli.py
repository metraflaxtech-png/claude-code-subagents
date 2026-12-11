import json
import subprocess
import sys
from pathlib import Path

from claude_code_subagents import catalog
from claude_code_subagents.cli import main

EXAMPLES = Path(__file__).resolve().parents[1] / "examples" / "broken-agents"


def run(capsys, *args):
    code = main(list(args))
    out = capsys.readouterr()
    return code, out.out, out.err


def test_list(capsys):
    code, out, _ = run(capsys, "list")
    assert code == 0
    for name in catalog.agent_names():
        assert name in out


def test_show(capsys):
    code, out, _ = run(capsys, "show", "code-reviewer")
    assert code == 0 and out == catalog.agent_text("code-reviewer")
    code, _, err = run(capsys, "show", "nope")
    assert code == 2 and "Available" in err


def test_init_dry_run_writes_nothing(tmp_path, capsys):
    target = tmp_path / ".claude" / "agents"
    code, out, _ = run(capsys, "init", "--dir", str(target), "--dry-run")
    assert code == 0 and "would add" in out and not target.exists()


def test_init_then_lint_clean(tmp_path, capsys):
    target = tmp_path / ".claude" / "agents"
    code, out, _ = run(capsys, "init", "--dir", str(target))
    assert code == 0
    assert sorted(p.stem for p in target.glob("*.md")) == catalog.agent_names()
    code, out, _ = run(capsys, "lint", str(target), "--strict")
    assert code == 0 and "0 error(s), 0 warning(s)" in out


def test_init_subset_and_idempotent(tmp_path, capsys):
    target = tmp_path / "agents"
    run(capsys, "init", "--dir", str(target), "--agents", "code-reviewer,test-writer")
    assert sorted(p.stem for p in target.glob("*.md")) == ["code-reviewer", "test-writer"]
    code, out, _ = run(capsys, "init", "--dir", str(target), "--agents", "code-reviewer")
    assert "unchanged" in out


def test_init_keeps_user_edits_unless_forced(tmp_path, capsys):
    target = tmp_path / "agents"
    run(capsys, "init", "--dir", str(target), "--agents", "debugger")
    f = target / "debugger.md"
    f.write_text("---\nname: debugger\ndescription: my own version of the debugger\n---\nMine\n")
    _, out, _ = run(capsys, "init", "--dir", str(target), "--agents", "debugger")
    assert "skipped" in out and "Mine" in f.read_text()
    _, out, _ = run(capsys, "init", "--dir", str(target), "--agents", "debugger", "--force")
    assert "overwrote" in out and f.read_text() == catalog.agent_text("debugger")


def test_init_unknown_agent(tmp_path, capsys):
    code, _, err = run(capsys, "init", "--dir", str(tmp_path), "--agents", "nope")
    assert code == 2 and "unknown" in err


def test_lint_examples_text(capsys):
    code, out, _ = run(capsys, "lint", str(EXAMPLES))
    assert code == 1
    assert "4 file(s), 2 subagent(s)" in out
    for c in ["SA001", "SA002", "SA010", "SA011", "SA012", "SA013", "SA014", "SA016", "SA017", "SA021"]:
        assert c in out


def test_lint_json(capsys):
    code, out, _ = run(capsys, "lint", str(EXAMPLES), "--format", "json")
    data = json.loads(out)
    assert code == 1 and data["files"] == 4 and data["errors"] >= 1
    assert {"path", "line", "code", "severity", "message"} <= set(data["diagnostics"][0])


def test_lint_github(capsys):
    _, out, _ = run(capsys, "lint", str(EXAMPLES), "--format", "github")
    assert out.startswith("::")
    assert "::error file=" in out and "::warning file=" in out


def test_strict_fails_on_warnings(tmp_path, capsys):
    p = tmp_path / "a.md"
    p.write_text("---\nname: a\ndescription: Docs.\n---\nBody\n")
    assert run(capsys, "lint", str(p))[0] == 0
    assert run(capsys, "lint", str(p), "--strict")[0] == 1


def test_lint_default_dir_missing(tmp_path, capsys, monkeypatch):
    monkeypatch.chdir(tmp_path)
    code, _, err = run(capsys, "lint")
    assert code == 2 and ".claude" in err


def test_lint_default_dir(tmp_path, capsys, monkeypatch):
    monkeypatch.chdir(tmp_path)
    run(capsys, "init")
    code, out, _ = run(capsys, "lint")
    assert code == 0 and "5 subagent(s)" in out


def test_lint_missing_path(capsys):
    assert run(capsys, "lint", "does/not/exist")[0] == 2


def test_list_rules(capsys):
    code, out, _ = run(capsys, "lint", "--list-rules")
    assert code == 0 and "SA001" in out and "SA021" in out


def test_module_entry_point():
    r = subprocess.run([sys.executable, "-m", "claude_code_subagents", "--version"], capture_output=True, text=True)
    assert r.returncode == 0 and "0.1.0" in r.stdout
