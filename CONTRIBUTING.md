# Contributing to claude-code-subagents

Thanks for helping. Better prompts for the bundled subagents, new subagents, new lint rules, and docs fixes are all welcome. The [good first issues](https://github.com/metraflaxtech-png/claude-code-subagents/labels/good%20first%20issue) are a concrete starting point; comment on one to claim it.

## Quick start

```bash
git clone https://github.com/metraflaxtech-png/claude-code-subagents.git
cd claude-code-subagents
python3 -m pip install -e ".[dev]"
python3 -m pytest
```

Python 3.9+ is required. The only runtime dependency is PyYAML; please don't add others.

## Project layout

```
src/claude_code_subagents/agents/   # the bundled subagent definitions (.md)
src/claude_code_subagents/rules.py  # documented fields, values, tool names, rule codes
src/claude_code_subagents/lint.py   # front matter parsing and checks
src/claude_code_subagents/cli.py    # list, show, init, lint
examples/broken-agents/             # files that should fail the linter (used in tests and CI)
tests/
```

## Adding or changing a subagent

1. Add `agents/<name>.md` with `name` equal to the file name and a `description` that says what it does and when to use it ("Use when ...").
2. List `tools` explicitly. Read-only subagents must not get Edit, Write, or NotebookEdit.
3. End the system prompt with what the subagent must report back.
4. Run `claude-code-subagents lint --strict src/claude_code_subagents/agents` and `python3 -m pytest`.
5. If you tried it in a real Claude Code session, say so in the PR and paste a short excerpt of the result.

## Adding a lint rule

1. Add the code, severity, and summary to `RULES` in `rules.py`. Link the Claude Code docs section that backs it in the PR description; rules must be based on documented behavior.
2. Implement it in `lint.py` with a message that says what is wrong and how to fix it.
3. Add a test in `tests/test_lint.py` and a row in the README rules table.

Please follow the [Code of Conduct](CODE_OF_CONDUCT.md).
