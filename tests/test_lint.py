from claude_code_subagents.lint import split_tools

from conftest import codes

GOOD = """
---
name: reviewer
description: Reviews the current diff for bugs. Use after changing code.
tools: Read, Grep, Glob
---

You review code.
"""


def test_valid_file_has_no_diagnostics(write, lint):
    assert lint(write("a.md", GOOD)) == []


def test_missing_front_matter(write, lint):
    d = lint(write("notes.md", "# just notes\n"))
    assert codes(d) == ["SA001"]


def test_readme_without_front_matter_is_fine(write, lint):
    assert lint(write("README.md", "# Our agents\n")) == []


def test_front_matter_not_on_first_line(tmp_path, lint):
    p = tmp_path / "a.md"
    p.write_text("\n" + GOOD.lstrip("\n"))
    d = lint(p)
    assert codes(d) == ["SA001"]
    assert d[0].line == 2
    assert "first line" in d[0].message


def test_unclosed_front_matter(write, lint):
    d = lint(write("a.md", "---\nname: a\ndescription: b c d e f g h i j k l\n"))
    assert codes(d) == ["SA001"]


def test_unquoted_colon_in_description_gives_hint(write, lint):
    d = lint(write("a.md", """
        ---
        name: a
        description: Use this agent when: tests fail
        ---
        Body.
        """))
    assert codes(d) == ["SA002"]
    assert d[0].line == 3
    assert "quoted" in d[0].message


def test_block_scalar_description_is_valid(write, lint):
    d = lint(write("a.md", """
        ---
        name: a
        description: >-
          Use this agent when: tests fail and someone needs the root cause.
        ---
        Body.
        """))
    assert d == []


def test_front_matter_must_be_mapping(write, lint):
    d = lint(write("a.md", "---\n- a\n- b\n---\nBody\n"))
    assert codes(d) == ["SA003"]


def test_missing_name(write, lint):
    d = lint(write("a.md", "---\ndescription: Reviews code when asked to.\n---\nBody\n"))
    assert codes(d) == ["SA004"]


def test_bad_names(write, lint):
    for bad in ["-lead", "plug:reviewer", "x" * 257]:
        d = lint(write("a.md", f"---\nname: '{bad}'\ndescription: Reviews code when asked to.\n---\nBody\n"))
        assert codes(d) == ["SA005"], bad


def test_non_string_name(write, lint):
    d = lint(write("a.md", "---\nname: 123\ndescription: Reviews code when asked to.\n---\nBody\n"))
    assert codes(d) == ["SA005"]
    assert "quote" in d[0].message


def test_missing_description(write, lint):
    d = lint(write("a.md", "---\nname: a\n---\nBody\n"))
    assert codes(d) == ["SA006"]


def test_short_description(write, lint):
    d = lint(write("a.md", "---\nname: a\ndescription: Docs.\n---\nBody\n"))
    assert codes(d) == ["SA018"]


def test_unknown_fields_suggest_real_names(write, lint):
    d = lint(write("a.md", """
        ---
        name: a
        description: Reviews code when asked to do so.
        allowed-tools: Read
        max_turns: 3
        disalowedTools: Write
        argument-hint: "[file]"
        ---
        Body
        """))
    msgs = {m.message.split("`")[1]: m.message for m in d}
    assert codes(d) == ["SA010"] * 4
    assert "did you mean 'tools'" in msgs["allowed-tools"]
    assert "did you mean 'maxTurns'" in msgs["max_turns"]
    assert "did you mean 'disallowedTools'" in msgs["disalowedTools"]
    assert "skill field" in msgs["argument-hint"] or "slash-command" in msgs["argument-hint"]
    assert d[0].line == 4


def test_enums(write, lint):
    d = lint(write("a.md", """
        ---
        name: a
        description: Reviews code when asked to do so.
        model: Sonnet
        permissionMode: acceptEdit
        memory: global
        effort: extreme
        isolation: container
        color: magenta
        ---
        Body
        """))
    assert codes(d) == ["SA011"] * 6
    assert "did you mean 'sonnet'" in d[0].message
    assert "did you mean 'acceptEdits'" in d[1].message


def test_valid_values_pass(write, lint):
    d = lint(write("a.md", """
        ---
        name: a
        description: Reviews code when asked to do so.
        model: claude-opus-5-5
        permissionMode: manual
        memory: project
        effort: xhigh
        isolation: worktree
        color: purple
        maxTurns: 12
        autoCompactWindow: 150000
        background: true
        omitClaudeMd: false
        skills:
          - api-conventions
        mcpServers:
          - github
          - playwright:
              type: stdio
              command: npx
              args: ["-y", "@playwright/mcp@latest"]
        hooks:
          PreToolUse:
            - matcher: Bash
              hooks:
                - type: command
                  command: ./check.sh
        experimental:
          cacheTtl: 1h
        initialPrompt: Start by reading the README.
        ---
        Body
        """))
    assert d == []


def test_types(write, lint):
    d = lint(write("a.md", """
        ---
        name: a
        description: Reviews code when asked to do so.
        maxTurns: "10"
        background: "true"
        omitClaudeMd: yes please
        autoCompactWindow: 5000
        mcpServers: github
        hooks: [a]
        experimental:
          cacheTtl: 2h
          other: 1
        ---
        Body
        """))
    assert codes(d) == ["SA010", "SA011", "SA011", "SA012", "SA012", "SA012", "SA012", "SA012"]


def test_tools_names(write, lint):
    d = lint(write("a.md", """
        ---
        name: a
        description: Reviews code when asked to do so.
        tools: read, Grep, Bash(git *), mcp__github__*, Agent(worker, researcher), Fetch
        ---
        Body
        """))
    assert codes(d) == ["SA013", "SA013"]
    assert "did you mean 'Read'" in d[0].message


def test_tools_yaml_list(write, lint):
    d = lint(write("a.md", """
        ---
        name: a
        description: Reviews code when asked to do so.
        tools:
          - Read
          - Grep
          - 7
        ---
        Body
        """))
    assert codes(d) == ["SA012"]


def test_tools_removed_from_subagents(write, lint):
    d = lint(write("a.md", "---\nname: a\ndescription: Reviews code when asked to.\ntools: Read, AskUserQuestion\n---\nB\n"))
    assert codes(d) == ["SA014"]


def test_tools_that_resolve_to_nothing(write, lint):
    for value in ["", "Fetch, read", "AskUserQuestion"]:
        d = lint(write("a.md", f"---\nname: a\ndescription: Reviews code when asked to.\ntools: {value}\n---\nB\n"))
        assert "SA021" in codes(d), value


def test_tool_in_both_lists(write, lint):
    d = lint(write("a.md", "---\nname: a\ndescription: Reviews code when asked to.\ntools: Read, Bash\ndisallowedTools: Bash\n---\nB\n"))
    assert codes(d) == ["SA015"]


def test_top_level_cache_ttl(write, lint):
    d = lint(write("a.md", "---\nname: a\ndescription: Reviews code when asked to.\ncacheTtl: 1h\n---\nB\n"))
    assert codes(d) == ["SA016"]


def test_empty_body(write, lint):
    d = lint(write("a.md", "---\nname: a\ndescription: Reviews code when asked to.\n---\n\n"))
    assert codes(d) == ["SA017"]
    assert d[0].line == 4


def test_duplicate_names(write, lint, tmp_path):
    write("one/a.md", GOOD)
    write("two/b.md", GOOD)
    d = lint(tmp_path)
    assert codes(d) == ["SA007"]


def test_description_budget(write, lint, tmp_path):
    long = "Reviews code. " * 1200
    for i in range(4):
        write(f"a{i}.md", f"---\nname: a{i}\ndescription: {long}\n---\nB\n")
    d = lint(tmp_path)
    assert codes(d) == ["SA019"]


def test_plugin_mode(write, lint):
    p = write("a.md", "---\nname: a\ndescription: Reviews code when asked to.\npermissionMode: plan\nhooks: {}\n---\nB\n")
    assert lint(p) == []
    assert codes(lint(p, plugin=True)) == ["SA020", "SA020"]


def test_ignore(write, lint):
    p = write("a.md", "---\nname: a\ndescription: Docs.\n---\nB\n")
    assert lint(p, ignore=["sa018"]) == []


def test_crlf_and_bom(tmp_path, lint):
    p = tmp_path / "a.md"
    p.write_bytes(b"\xef\xbb\xbf---\r\nname: a\r\ndescription: Reviews code when asked to.\r\n---\r\nBody\r\n")
    assert lint(p) == []


def test_recursive_directory(write, lint, tmp_path):
    write("review/deep/a.md", GOOD)
    write("README.md", "# docs\n")
    diags, linter = __import__("claude_code_subagents.lint", fromlist=["x"]).lint_paths([tmp_path])
    assert diags == [] and linter.files_checked == 2 and linter.agents_found == 1


def test_split_tools():
    assert split_tools("Read, Agent(a, b),Bash") == ["Read", "Agent(a, b)", "Bash"]
    assert split_tools(" , ") == []
