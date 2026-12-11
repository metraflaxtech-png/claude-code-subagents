"""The shipped subagents must pass the linter with no warnings and follow the docs."""

import pytest
import yaml

from claude_code_subagents import catalog
from claude_code_subagents import rules as R
from claude_code_subagents.lint import lint_paths, split_tools
from pathlib import Path

AGENTS_DIR = Path(catalog.__file__).parent / "agents"
NAMES = catalog.agent_names()
READ_ONLY = {"code-reviewer", "security-auditor"}


def test_expected_agents_are_bundled():
    assert NAMES == ["code-reviewer", "debugger", "doc-updater", "security-auditor", "test-writer"]


def test_bundled_agents_lint_clean():
    diags, linter = lint_paths([AGENTS_DIR])
    assert diags == []
    assert linter.agents_found == len(NAMES)


@pytest.mark.parametrize("name", NAMES)
def test_front_matter_is_first_line_and_name_matches_file(name):
    text = catalog.agent_text(name)
    assert text.startswith("---\n")
    meta = catalog.agent_meta(name)
    assert meta["name"] == name
    assert set(meta) <= set(R.KNOWN_FIELDS)


@pytest.mark.parametrize("name", NAMES)
def test_description_says_when_to_use_it(name):
    desc = catalog.agent_meta(name)["description"]
    assert "Use " in desc or "Use proactively" in desc
    assert 60 <= len(desc) <= 400


@pytest.mark.parametrize("name", NAMES)
def test_tools_are_explicit_and_documented(name):
    tools = split_tools(catalog.agent_meta(name)["tools"])
    assert tools, "every bundled agent lists its tools explicitly"
    assert all(t in R.BUILTIN_TOOLS for t in tools)
    assert not set(tools) & set(R.REMOVED_FROM_SUBAGENTS)


@pytest.mark.parametrize("name", sorted(READ_ONLY))
def test_read_only_agents_cannot_edit(name):
    tools = set(split_tools(catalog.agent_meta(name)["tools"]))
    assert not tools & {"Edit", "Write", "NotebookEdit"}
    body = catalog.agent_text(name).split("---", 2)[2]
    assert "never edit files" in body.lower()


@pytest.mark.parametrize("name", NAMES)
def test_system_prompt_has_report_section(name):
    body = catalog.agent_text(name).split("---", 2)[2]
    assert len(body.strip()) > 500
    assert "## " in body
    lowered = body.lower()
    assert "report" in lowered or "## output" in lowered


@pytest.mark.parametrize("name", NAMES)
def test_files_use_lf_line_endings(name):
    raw = (AGENTS_DIR / f"{name}.md").read_bytes()
    assert b"\r\n" not in raw
    yaml.safe_load(raw.decode().split("---", 2)[1])
