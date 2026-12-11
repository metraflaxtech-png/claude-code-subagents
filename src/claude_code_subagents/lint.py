"""Lint Claude Code subagent definitions (.claude/agents/*.md)."""

from __future__ import annotations

import difflib
import re
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Iterable

import yaml

from . import rules as R

DOC_FILE_STEMS = {"readme", "changelog", "contributing", "license", "index"}

# Spellings people copy from skills, slash commands, or other tools.
FIELD_ALIASES = {
    "allowed-tools": "tools",
    "allowed_tools": "tools",
    "allowedTools": "tools",
    "tool": "tools",
    "disallowed-tools": "disallowedTools",
    "disallowed_tools": "disallowedTools",
    "disallowedtools": "disallowedTools",
    "max_turns": "maxTurns",
    "max-turns": "maxTurns",
    "maxturns": "maxTurns",
    "permission_mode": "permissionMode",
    "permission-mode": "permissionMode",
    "permissionmode": "permissionMode",
    "mcp_servers": "mcpServers",
    "mcp-servers": "mcpServers",
    "mcpservers": "mcpServers",
    "omit_claude_md": "omitClaudeMd",
    "omit-claude-md": "omitClaudeMd",
    "initial_prompt": "initialPrompt",
    "initial-prompt": "initialPrompt",
    "auto_compact_window": "autoCompactWindow",
    "auto-compact-window": "autoCompactWindow",
    "colour": "color",
}
NOT_SUBAGENT_FIELDS = {
    "argument-hint": "a slash-command/skill field",
    "disable-model-invocation": "a skill field",
    "user-invocable": "a skill field",
    "context": "a skill field",
    "agent": "a skill field",
    "allowed-tools": "the skill/slash-command spelling; subagents use `tools`",
}


@dataclass
class Diagnostic:
    path: str
    line: int
    code: str
    severity: str
    message: str

    def format_text(self) -> str:
        return f"{self.path}:{self.line}: {self.code} {self.severity}: {self.message}"

    def format_github(self) -> str:
        level = "error" if self.severity == "error" else "warning"
        msg = self.message.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
        return f"::{level} file={self.path},line={self.line},title={self.code}::{msg}"

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class AgentFile:
    path: Path
    fields: dict | None
    body: str
    field_lines: dict
    body_line: int  # line number of the closing ---


def _suggest(value: str, options: Iterable[str]) -> str:
    options = list(options)
    for opt in options:
        if opt.lower() == value.lower():
            return f" (did you mean '{opt}'?)"
    close = difflib.get_close_matches(value, options, n=1, cutoff=0.7)
    return f" (did you mean '{close[0]}'?)" if close else ""


def split_tools(value: str) -> list[str]:
    """Split 'Read, Agent(a, b), Bash' on commas outside parentheses."""
    parts, depth, cur = [], 0, []
    for ch in value:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth = max(0, depth - 1)
        if ch == "," and depth == 0:
            parts.append("".join(cur))
            cur = []
        else:
            cur.append(ch)
    parts.append("".join(cur))
    return [p.strip() for p in parts if p.strip()]


def is_doc_file(path: Path) -> bool:
    return path.stem.lower() in DOC_FILE_STEMS


class Linter:
    def __init__(self, plugin: bool = False, ignore: Iterable[str] = ()):
        self.plugin = plugin
        self.ignore = {c.strip().upper() for c in ignore if c.strip()}
        self.diagnostics: list[Diagnostic] = []
        self.files_checked = 0
        self.agents_found = 0

    # -- reporting -------------------------------------------------------
    def _add(self, path: Path, line: int, code: str, message: str) -> None:
        if code in self.ignore:
            return
        severity = R.RULES[code][0]
        self.diagnostics.append(Diagnostic(str(path), line, code, severity, message))

    # -- parsing ---------------------------------------------------------
    def parse(self, path: Path) -> AgentFile | None:
        try:
            raw = path.read_bytes().decode("utf-8")
        except UnicodeDecodeError:
            self._add(path, 1, "SA002", "file is not valid UTF-8")
            return None
        text = raw.lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n")
        lines = text.split("\n")
        if not lines or lines[0].rstrip() != "---":
            opener = next((i for i, ln in enumerate(lines[:20]) if ln.rstrip() == "---"), None)
            if opener is not None and any(ln.rstrip() == "---" for ln in lines[opener + 1:]):
                self._add(path, opener + 1, "SA001",
                          f"front matter starts on line {opener + 1}; the opening --- must be the first line "
                          "or Claude Code treats the file as documentation")
            elif not is_doc_file(path):
                self._add(path, 1, "SA001",
                          "no YAML front matter; Claude Code treats this file as documentation, not a subagent")
            return None
        close = next((i for i in range(1, len(lines)) if lines[i].rstrip() == "---"), None)
        if close is None:
            self._add(path, 1, "SA001", "front matter is never closed with a --- line")
            return None
        fm_text = "\n".join(lines[1:close])
        body = "\n".join(lines[close + 1:])
        try:
            data = yaml.safe_load(fm_text) if fm_text.strip() else {}
        except yaml.YAMLError as exc:
            mark = getattr(exc, "problem_mark", None)
            line = (mark.line + 2) if mark is not None else 1
            problem = getattr(exc, "problem", None) or str(exc).splitlines()[0]
            hint = ""
            if "mapping values are not allowed" in str(exc):
                hint = "; a value that contains ': ' must be quoted, or use a block scalar (description: >-)"
            self._add(path, line, "SA002", f"front matter is not valid YAML: {problem}{hint}")
            return None
        if data is None:
            data = {}
        if not isinstance(data, dict):
            self._add(path, 2, "SA003", f"front matter must be a mapping of fields, got {type(data).__name__}")
            return None
        field_lines = {}
        for i, ln in enumerate(lines[1:close], start=2):
            m = re.match(r"^([^\s#:][^:]*?)\s*:(\s|$)", ln)
            if m and m.group(1) not in field_lines:
                field_lines[m.group(1).strip("'\"")] = i
        return AgentFile(path, data, body, field_lines, close + 1)

    # -- checks ----------------------------------------------------------
    def check_file(self, path: Path) -> AgentFile | None:
        self.files_checked += 1
        agent = self.parse(path)
        if agent is None:
            return None
        f = agent.fields
        ln = lambda key: agent.field_lines.get(key, 1)  # noqa: E731

        name = f.get("name")
        if "name" not in f or name is None or name == "":
            self._add(path, ln("name"), "SA004",
                      "missing `name`; Claude Code treats a file without one as documentation")
            return None
        if not isinstance(name, str):
            self._add(path, ln("name"), "SA005", f"`name` must be a string, got {type(name).__name__} ({name!r}); quote it")
            return None
        bad = []
        if name.startswith("-"):
            bad.append("starts with '-'")
        if ":" in name:
            bad.append("contains ':' (reserved for plugin-scoped names)")
        if len(name) > R.MAX_NAME_LENGTH:
            bad.append(f"is {len(name)} characters (max {R.MAX_NAME_LENGTH})")
        if bad:
            self._add(path, ln("name"), "SA005", f"`name` {', '.join(bad)}; Claude Code skips this file")
            return None
        self.agents_found += 1

        desc = f.get("description")
        if desc is None or (isinstance(desc, str) and not desc.strip()):
            self._add(path, ln("description") if "description" in f else 1, "SA006",
                      "missing `description`; Claude Code skips this file")
        elif not isinstance(desc, str):
            self._add(path, ln("description"), "SA012", f"`description` must be a string, got {type(desc).__name__}")
        elif len(desc.strip()) < 20:
            self._add(path, ln("description"), "SA018",
                      "description is very short; say what the subagent does and when Claude should delegate to it")

        for key in f:
            if key in R.KNOWN_FIELDS:
                continue
            if key == "cacheTtl":
                self._add(path, ln(key), "SA016", "`cacheTtl` must be written under `experimental:`, not at the top level")
                continue
            if key in NOT_SUBAGENT_FIELDS:
                extra = f" ({NOT_SUBAGENT_FIELDS[key]})"
                if key in FIELD_ALIASES:
                    extra = f" (did you mean '{FIELD_ALIASES[key]}'? `{key}` is {NOT_SUBAGENT_FIELDS[key]})"
                self._add(path, ln(key), "SA010", f"unknown field `{key}`{extra}; Claude Code ignores it")
                continue
            hint = f" (did you mean '{FIELD_ALIASES[key]}'?)" if key in FIELD_ALIASES else _suggest(str(key), R.KNOWN_FIELDS)
            self._add(path, ln(key), "SA010", f"unknown field `{key}`{hint}; Claude Code ignores it without an error")

        self._check_tools(agent, "tools", ln)
        self._check_tools(agent, "disallowedTools", ln)
        self._check_values(agent, ln)

        if self.plugin:
            for key in R.PLUGIN_IGNORED_FIELDS:
                if key in f:
                    self._add(path, ln(key), "SA020", f"`{key}` is ignored for plugin subagents")

        if not agent.body.strip():
            self._add(path, agent.body_line, "SA017",
                      "no system prompt; write the subagent's instructions as Markdown after the closing ---")
        return agent

    def _tool_entries(self, agent: AgentFile, key: str, ln) -> list[str] | None:
        value = agent.fields.get(key)
        if isinstance(value, str):
            return split_tools(value)
        if isinstance(value, list):
            out = []
            for item in value:
                if not isinstance(item, str):
                    self._add(agent.path, ln(key), "SA012", f"`{key}` entries must be strings, got {item!r}")
                    continue
                out.extend(split_tools(item) if "(" not in item else [item.strip()])
            return out
        self._add(agent.path, ln(key), "SA012",
                  f"`{key}` must be a comma-separated string or a YAML list, got {type(value).__name__}")
        return None

    def _check_tools(self, agent: AgentFile, key: str, ln) -> None:
        if key not in agent.fields:
            return
        if agent.fields[key] is None:
            if key == "tools":
                self._add(agent.path, ln(key), "SA021",
                          "`tools` is empty; remove the key to inherit all tools, or list the tools to allow")
            return
        entries = self._tool_entries(agent, key, ln)
        if entries is None:
            return
        valid = 0
        for entry in entries:
            if entry.startswith("mcp__"):
                valid += 1
                continue
            m = re.match(r"^([A-Za-z]+)\s*\((.*)\)$", entry)
            base = m.group(1) if m else entry
            if base not in R.BUILTIN_TOOLS:
                self._add(agent.path, ln(key), "SA013",
                          f"`{entry}` in `{key}` is not a documented Claude Code tool name{_suggest(base, R.BUILTIN_TOOLS)}")
                continue
            if key == "tools" and base in R.REMOVED_FROM_SUBAGENTS:
                self._add(agent.path, ln(key), "SA014",
                          f"Claude Code removes `{base}` from every subagent, so listing it has no effect")
                continue
            valid += 1
        if key == "tools" and valid == 0:
            self._add(agent.path, ln(key), "SA021",
                      "no entry in `tools` is a documented tool that subagents keep; when nothing resolves, Claude Code usually refuses to launch the subagent")
        if key == "disallowedTools" and isinstance(agent.fields.get("tools"), (str, list)):
            allowed = self._quiet_entries(agent.fields["tools"])
            for entry in entries:
                if entry in allowed:
                    self._add(agent.path, ln(key), "SA015",
                              f"`{entry}` is in both `tools` and `disallowedTools`; Claude Code removes it")

    @staticmethod
    def _quiet_entries(value) -> set:
        if isinstance(value, str):
            return set(split_tools(value))
        return {s.strip() for s in value if isinstance(s, str)}

    def _enum(self, agent, ln, key, options, allow=lambda v: False) -> None:
        if key not in agent.fields:
            return
        v = agent.fields[key]
        if not isinstance(v, str):
            self._add(agent.path, ln(key), "SA012", f"`{key}` must be a string, got {v!r}")
        elif v not in options and not allow(v):
            extra = " or a full model ID such as claude-..." if key == "model" else ""
            self._add(agent.path, ln(key), "SA011",
                      f"`{key}: {v}` is not one of {', '.join(options)}{extra}{_suggest(v, options)}")

    def _check_values(self, agent: AgentFile, ln) -> None:
        f, p = agent.fields, agent.path
        self._enum(agent, ln, "model", R.MODEL_ALIASES, allow=lambda v: v.startswith("claude-"))
        self._enum(agent, ln, "permissionMode", R.PERMISSION_MODES)
        self._enum(agent, ln, "memory", R.MEMORY_SCOPES)
        self._enum(agent, ln, "effort", R.EFFORT_LEVELS)
        self._enum(agent, ln, "isolation", R.ISOLATION_MODES)
        self._enum(agent, ln, "color", R.COLORS)

        for key in ("background", "omitClaudeMd"):
            if key in f and not isinstance(f[key], bool):
                self._add(p, ln(key), "SA012", f"`{key}` must be true or false (unquoted), got {f[key]!r}")

        if "maxTurns" in f:
            v = f["maxTurns"]
            if isinstance(v, bool) or not isinstance(v, int) or v < 1:
                self._add(p, ln("maxTurns"), "SA012", f"`maxTurns` must be a positive integer, got {v!r}")
        if "autoCompactWindow" in f:
            v = f["autoCompactWindow"]
            if isinstance(v, bool) or not isinstance(v, int):
                self._add(p, ln("autoCompactWindow"), "SA012", f"`autoCompactWindow` must be an integer token count, got {v!r}")
            elif v < R.MIN_AUTO_COMPACT_WINDOW:
                self._add(p, ln("autoCompactWindow"), "SA011",
                          f"`autoCompactWindow` must be {R.MIN_AUTO_COMPACT_WINDOW} or more, got {v}")

        if "initialPrompt" in f and not isinstance(f["initialPrompt"], str):
            self._add(p, ln("initialPrompt"), "SA012", "`initialPrompt` must be a string")

        if "skills" in f:
            v = f["skills"]
            if not (isinstance(v, str) or (isinstance(v, list) and all(isinstance(s, str) for s in v))):
                self._add(p, ln("skills"), "SA012", "`skills` must be a list of skill names")

        if "mcpServers" in f:
            v = f["mcpServers"]
            if not isinstance(v, list):
                self._add(p, ln("mcpServers"), "SA012",
                          "`mcpServers` must be a list of server names or `- name: {config}` entries")
            else:
                for item in v:
                    ok = isinstance(item, str) or (
                        isinstance(item, dict) and len(item) == 1 and isinstance(next(iter(item.values())), dict))
                    if not ok:
                        self._add(p, ln("mcpServers"), "SA012",
                                  f"`mcpServers` entry {item!r} must be a server name or a single `name: {{config}}` mapping")

        if "hooks" in f and not isinstance(f["hooks"], dict):
            self._add(p, ln("hooks"), "SA012", "`hooks` must be a mapping of hook events")

        if "experimental" in f:
            v = f["experimental"]
            if not isinstance(v, dict):
                self._add(p, ln("experimental"), "SA012", "`experimental` must be a mapping, such as `cacheTtl: 1h`")
            else:
                for k, val in v.items():
                    if k != "cacheTtl":
                        self._add(p, ln("experimental"), "SA010",
                                  f"unknown `experimental.{k}`; Claude Code ignores it")
                    elif val not in R.CACHE_TTLS:
                        self._add(p, ln("experimental"), "SA011",
                                  f"`experimental.cacheTtl` must be 5m or 1h, got {val!r}")

    # -- whole run -------------------------------------------------------
    def run(self, files: list[Path]) -> list[Diagnostic]:
        names: dict[str, Path] = {}
        desc_chars = 0
        for path in files:
            agent = self.check_file(path)
            if agent is None or not isinstance(agent.fields.get("name"), str):
                continue
            name = agent.fields["name"]
            if name in names:
                self._add(path, agent.field_lines.get("name", 1), "SA007",
                          f"`name: {name}` is also defined in {names[name]}; only one of them is used")
            else:
                names[name] = path
            if isinstance(agent.fields.get("description"), str):
                desc_chars += len(agent.fields["description"])
        est_tokens = desc_chars // 4
        if files and est_tokens > R.DESCRIPTION_TOKEN_BUDGET:
            self._add(files[0], 1, "SA019",
                      f"descriptions total about {est_tokens} tokens (estimated at 4 characters per token); "
                      f"Claude Code warns above {R.DESCRIPTION_TOKEN_BUDGET}. Move detail into the system prompts")
        order = {str(p): i for i, p in enumerate(files)}
        self.diagnostics.sort(key=lambda d: (order.get(d.path, 0), d.line, d.code))
        return self.diagnostics


def collect_files(paths: Iterable[Path]) -> list[Path]:
    out: list[Path] = []
    for p in paths:
        if p.is_dir():
            out.extend(sorted(x for x in p.rglob("*.md") if x.is_file()))
        elif p.is_file():
            out.append(p)
        else:
            raise FileNotFoundError(str(p))
    seen, unique = set(), []
    for p in out:
        key = p.resolve()
        if key not in seen:
            seen.add(key)
            unique.append(p)
    return unique


def lint_paths(paths: Iterable[Path], plugin: bool = False, ignore: Iterable[str] = ()) -> tuple[list[Diagnostic], Linter]:
    files = collect_files(paths)
    linter = Linter(plugin=plugin, ignore=ignore)
    return linter.run(files), linter
