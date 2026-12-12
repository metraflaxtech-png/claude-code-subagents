# claude-code-subagents

**Ready-to-use Claude Code subagents for `.claude/agents/` (code-reviewer, test-writer, doc-updater, debugger, security-auditor), plus `claude-code-subagents lint`, a linter for subagent front matter that catches the mistakes Claude Code skips or ignores without telling you.**

[![CI](https://github.com/metraflaxtech-png/claude-code-subagents/actions/workflows/ci.yml/badge.svg)](https://github.com/metraflaxtech-png/claude-code-subagents/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue)
![Claude Code subagents](https://img.shields.io/badge/Claude%20Code-subagents-d97757)

Claude Code [subagents](https://code.claude.com/docs/en/sub-agents) are Markdown files with YAML front matter. Each one runs in its own context window with its own system prompt and tool list. They are easy to get subtly wrong: a misspelled field such as `max_turns` is ignored without an error, an unquoted `:` in a description breaks the YAML so the file is skipped, and a blank line before the opening `---` turns the subagent into "documentation". This project gives you five subagents that pass a strict lint, and the linter itself so you can check your own.

## Quick start (under a minute)

```bash
pipx install git+https://github.com/metraflaxtech-png/claude-code-subagents.git
# or: uvx --from git+https://github.com/metraflaxtech-png/claude-code-subagents.git claude-code-subagents init

cd your-project
claude-code-subagents init      # copies the subagents into .claude/agents/
claude-code-subagents lint      # checks every file in .claude/agents/
```

```text
added      .claude/agents/code-reviewer.md
added      .claude/agents/debugger.md
added      .claude/agents/doc-updater.md
added      .claude/agents/security-auditor.md
added      .claude/agents/test-writer.md

Done. Claude Code picks up new files in .claude/agents/ within a few seconds; ask it to "use the code-reviewer subagent" to try one.

5 file(s), 5 subagent(s): 0 error(s), 0 warning(s)
```

Then, in Claude Code: `Use the code-reviewer subagent to review my changes`. Claude also delegates on its own when a task matches a subagent's `description`.

Pick a subset with `--agents code-reviewer,test-writer`, install for every project with `--user` (`~/.claude/agents/`), and preview with `--dry-run`. `init` never overwrites a file you have edited unless you pass `--force`. The subagent files are plain Markdown, so you can also copy them by hand from [`src/claude_code_subagents/agents/`](src/claude_code_subagents/agents).

## The subagents

| Subagent | Tools | What it does |
| --- | --- | --- |
| [`code-reviewer`](src/claude_code_subagents/agents/code-reviewer.md) | Read, Grep, Glob, Bash | Reviews uncommitted changes (or named files) for correctness, security, tests, and maintainability. Reports findings by severity with file:line, the triggering scenario, and a fix. Read-only. |
| [`test-writer`](src/claude_code_subagents/agents/test-writer.md) | Read, Grep, Glob, Edit, Write, Bash | Detects the test framework, copies the project's test conventions, writes behavior-focused tests, runs them, and reports probable bugs instead of changing code to make tests pass. |
| [`doc-updater`](src/claude_code_subagents/agents/doc-updater.md) | Read, Grep, Glob, Edit, Write, Bash | Finds README, docs, docstrings, and changelog entries made stale by a change and fixes only those, checking examples against the code. |
| [`debugger`](src/claude_code_subagents/agents/debugger.md) | Read, Grep, Glob, Edit, Bash | Reproduces the failure, traces it to the root cause, applies the smallest fix, adds a regression test, and shows before/after evidence. |
| [`security-auditor`](src/claude_code_subagents/agents/security-auditor.md) | Read, Grep, Glob, Bash | Follows untrusted input to dangerous sinks (SQL, shell, paths, deserialization, templates, SSRF), checks auth and secrets, and reports reachable issues with evidence. Read-only. |

Every subagent lists its tools explicitly, so the read-only ones cannot use Edit or Write (Bash is kept for `git diff` and similar; their prompts limit it to read-only commands). None sets `model`, so Claude Code picks the model with its normal [subagent model order](https://code.claude.com/docs/en/sub-agents); add `model: haiku` or `model: sonnet` to a file if you want to pin one.

**What "tested" means here:** CI checks every bundled file with `lint --strict`, checks that names match file names, that descriptions say when to use the subagent, that the tool lists are documented tool names, and that read-only subagents have no edit tools. The prompts follow the official docs, but their output quality has not been benchmarked; issues and pull requests that improve them are welcome.

## The linter

```bash
claude-code-subagents lint                     # .claude/agents/ in the current directory
claude-code-subagents lint ~/.claude/agents    # your user-level subagents
claude-code-subagents lint path/to/file.md --strict --format github
```

Example run on the deliberately broken files in [`examples/broken-agents/`](examples/broken-agents):

```text
$ claude-code-subagents lint examples/broken-agents
docs-bot.md:3: SA018 warning: description is very short; say what the subagent does and when Claude should delegate to it
docs-bot.md:4: SA013 warning: `read` in `tools` is not a documented Claude Code tool name (did you mean 'Read'?)
docs-bot.md:4: SA013 warning: `grep` in `tools` is not a documented Claude Code tool name (did you mean 'Grep'?)
docs-bot.md:4: SA014 warning: Claude Code removes `AskUserQuestion` from every subagent, so listing it has no effect
docs-bot.md:4: SA021 error: no entry in `tools` is a documented tool that subagents keep; when nothing resolves, Claude Code usually refuses to launch the subagent
docs-bot.md:5: SA016 warning: `cacheTtl` must be written under `experimental:`, not at the top level
docs-bot.md:6: SA012 error: `background` must be true or false (unquoted), got 'true'
docs-bot.md:7: SA017 warning: no system prompt; write the subagent's instructions as Markdown after the closing ---
planner.md:2: SA001 error: front matter starts on line 2; the opening --- must be the first line or Claude Code treats the file as documentation
reviewer.md:3: SA002 error: front matter is not valid YAML: mapping values are not allowed here; a value that contains ': ' must be quoted, or use a block scalar (description: >-)
test-helper.md:4: SA010 warning: unknown field `allowed-tools` (did you mean 'tools'? `allowed-tools` is the skill/slash-command spelling; subagents use `tools`); Claude Code ignores it
test-helper.md:5: SA011 error: `model: Sonnet` is not one of sonnet, opus, haiku, fable, inherit or a full model ID such as claude-... (did you mean 'sonnet'?)
test-helper.md:6: SA010 warning: unknown field `max_turns` (did you mean 'maxTurns'?); Claude Code ignores it without an error
test-helper.md:7: SA011 error: `permissionMode: acceptEdit` is not one of default, acceptEdits, auto, dontAsk, bypassPermissions, plan, manual (did you mean 'acceptEdits'?)

4 file(s), 2 subagent(s): 6 error(s), 8 warning(s)
```

(Paths shortened; the real output prints the full path you passed.)

### Rules

| Code | Severity | Catches |
| --- | --- | --- |
| SA001 | error | No front matter, or the opening `---` is not the first line (Claude Code treats the file as documentation). Files named README, CHANGELOG, CONTRIBUTING, LICENSE, or index without front matter are allowed. |
| SA002 | error | Front matter is not valid YAML, with a hint for the common unquoted `: ` in descriptions |
| SA003 | error | Front matter is not a mapping |
| SA004 | error | Missing `name` |
| SA005 | error | `name` is not a string, starts with `-`, contains `:`, or is longer than 256 characters |
| SA006 | error | Missing or empty `description` |
| SA007 | warning | Two files define the same `name` |
| SA010 | warning | Unknown field, with suggestions (`max_turns` → `maxTurns`, `allowed-tools` → `tools`) |
| SA011 | error | Value is not a documented option: `model`, `permissionMode`, `memory`, `effort`, `isolation`, `color`, `autoCompactWindow`, `experimental.cacheTtl` |
| SA012 | error | Wrong type: `maxTurns`, `background`, `omitClaudeMd`, `skills`, `mcpServers`, `hooks`, `experimental`, `initialPrompt`, tool lists |
| SA013 | warning | Tool name that is not a documented Claude Code tool, `Agent(...)`, or `mcp__...` pattern |
| SA014 | warning | Tool that Claude Code removes from every subagent (for example `AskUserQuestion`) |
| SA015 | warning | Tool in both `tools` and `disallowedTools` |
| SA016 | warning | `cacheTtl` at the top level instead of under `experimental` |
| SA017 | warning | Empty system prompt |
| SA018 | warning | Description under 20 characters (style rule: Claude uses it to decide when to delegate) |
| SA019 | warning | Combined descriptions above Claude Code's 15,000-token startup warning (estimated at 4 characters per token) |
| SA020 | warning | With `--plugin`: `hooks`, `mcpServers`, `permissionMode`, or `initialPrompt`, which Claude Code ignores for plugin subagents |
| SA021 | error | `tools` is empty or lists no usable tool |

Rules come from the [subagents documentation](https://code.claude.com/docs/en/sub-agents) and the [tools reference](https://code.claude.com/docs/en/tools-reference) as of December 2026. Run `claude-code-subagents lint --list-rules` to print them.

Options: `--strict` (warnings also fail), `--format text|json|github` (`github` prints annotations for pull requests), `--ignore SA018,SA010`, `--plugin`.

Exit codes: `0` no errors, `1` errors (or warnings with `--strict`), `2` bad arguments or missing path.

### pre-commit

```yaml
repos:
  - repo: https://github.com/metraflaxtech-png/claude-code-subagents
    rev: v0.1.0
    hooks:
      - id: claude-code-subagents-lint
```

### GitHub Actions

```yaml
- run: pipx install git+https://github.com/metraflaxtech-png/claude-code-subagents.git@v0.1.0
- run: claude-code-subagents lint --strict --format github .claude/agents
```

## FAQ

**How do I create a Claude Code subagent?**
Add a Markdown file to `.claude/agents/` (project) or `~/.claude/agents/` (all projects). Put `name` and `description` in YAML front matter between `---` lines, then write the system prompt below it. `claude-code-subagents init` gives you five working examples to start from.

**Why isn't Claude Code loading my subagent?**
The usual causes are a missing `name` or `description`, YAML that doesn't parse (often an unquoted `: ` inside the description), or a blank line before the opening `---`. Run `claude-code-subagents lint` on the file. Claude Code's own `claude --debug` log also records skipped files.

**Why does my subagent ignore `max_turns` or `allowed-tools`?**
Claude Code ignores front matter fields it does not recognize, without an error. Subagent fields are camelCase (`maxTurns`, `disallowedTools`, `permissionMode`) and the tool list is `tools`. The linter flags unknown fields and suggests the right name.

**How do I make a read-only subagent?**
List only read tools: `tools: Read, Grep, Glob`. If it needs `git diff`, add `Bash` and say in the prompt that it may only run read-only commands, as `code-reviewer` does. For hard limits, add deny rules in your Claude Code permission settings.

**What's the difference between subagents and skills?**
A skill adds instructions to the current conversation. A subagent runs in its own context window with its own tools and returns a summary, which keeps long searches and logs out of your main conversation. Subagents can preload skills with the `skills` field.

**Does this work for plugin subagents?**
Yes. Run `lint --plugin agents/` to also flag the fields Claude Code ignores in plugin subagents.

**Is the linter official?**
No. It is an independent tool based on the public Claude Code documentation. If Claude Code adds a field before this project does, you'll see an SA010 warning; please open an issue.

## Development

```bash
git clone https://github.com/metraflaxtech-png/claude-code-subagents.git
cd claude-code-subagents
python3 -m pip install -e ".[dev]"
python3 -m pytest
```

The only runtime dependency is PyYAML. CI runs Python 3.9–3.13 on Linux plus macOS and Windows, installs the subagents into a demo project, lints them with `--strict`, and checks that the broken examples are rejected. See [CONTRIBUTING.md](CONTRIBUTING.md) and the [good first issues](https://github.com/metraflaxtech-png/claude-code-subagents/labels/good%20first%20issue). Questions or ideas? Open a [discussion](https://github.com/metraflaxtech-png/claude-code-subagents/discussions). Please follow the [Code of Conduct](CODE_OF_CONDUCT.md).

## Contributors

Thanks to everyone who contributes. Your name goes here when your first pull request is merged.

## License

[MIT](LICENSE) © 2026 Sangram More

## More from metraflaxtech-png

- [llm-output-extract](https://github.com/metraflaxtech-png/llm-output-extract): extract and validate structured output from LLM replies (Markdown fences, broken JSON, XML/tool-call tags, JSON Schema checks)
- [claude-code-hooks-starter](https://github.com/metraflaxtech-png/claude-code-hooks-starter): tested Claude Code hooks (protect secrets, auto-format, tests on Stop) with a settings.json generator
- [mcp-server-test-runner](https://github.com/metraflaxtech-png/mcp-server-test-runner): MCP server that lets AI coding agents discover and run tests and get structured results
- [mcp-server-git-history](https://github.com/metraflaxtech-png/mcp-server-git-history): MCP server giving AI coding agents read-only git history (log, blame, line history, churn)
- [mcp-server-repo-context](https://github.com/metraflaxtech-png/mcp-server-repo-context): MCP server giving Claude Code and Cursor token-budgeted repo context
- [mcp-server-docs-search](https://github.com/metraflaxtech-png/mcp-server-docs-search): MCP server that lets AI agents search your local Markdown docs
- [llm-tool-schema-lint](https://github.com/metraflaxtech-png/llm-tool-schema-lint): lint LLM function-calling and MCP tool schemas before your model sees them
- [agents-md-sync](https://github.com/metraflaxtech-png/agents-md-sync): one source for AGENTS.md, CLAUDE.md, Cursor rules, and Copilot instructions
- [agent-toolbelt](https://github.com/metraflaxtech-png/agent-toolbelt): ready-to-use skills, rules, and prompts for AI coding agents (Claude Code, Cursor, AGENTS.md)
- [prompttest](https://github.com/metraflaxtech-png/prompttest): regression-test LLM prompts with YAML suites in CI
