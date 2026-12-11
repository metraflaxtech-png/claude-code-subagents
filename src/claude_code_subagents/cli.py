"""Command-line interface: list, show, init, lint."""

from __future__ import annotations

import argparse
import json
import sys
import textwrap
from pathlib import Path

from . import __version__, catalog
from . import rules as R
from .lint import lint_paths

DEFAULT_DIR = Path(".claude") / "agents"


def _cmd_list(args) -> int:
    for name in catalog.agent_names():
        meta = catalog.agent_meta(name)
        tools = meta.get("tools", "all (inherited)")
        print(f"{name}")
        print(textwrap.indent(textwrap.fill(meta["description"], 76), "    "))
        print(f"    tools: {tools}\n")
    return 0


def _cmd_show(args) -> int:
    if args.name not in catalog.agent_names():
        print(f"unknown subagent '{args.name}'. Available: {', '.join(catalog.agent_names())}", file=sys.stderr)
        return 2
    sys.stdout.write(catalog.agent_text(args.name))
    return 0


def _select(spec: str | None) -> list[str] | None:
    available = catalog.agent_names()
    if not spec:
        return available
    chosen = [s.strip() for s in spec.split(",") if s.strip()]
    unknown = [c for c in chosen if c not in available]
    if unknown:
        print(f"unknown subagent(s): {', '.join(unknown)}. Available: {', '.join(available)}", file=sys.stderr)
        return None
    return chosen


def _cmd_init(args) -> int:
    chosen = _select(args.agents)
    if chosen is None:
        return 2
    target = Path.home() / ".claude" / "agents" if args.user else Path(args.dir)
    changed = 0
    for name in chosen:
        dest = target / f"{name}.md"
        text = catalog.agent_text(name)
        if dest.exists():
            current = dest.read_text(encoding="utf-8")
            if current == text:
                print(f"unchanged  {dest}")
                continue
            if not args.force:
                print(f"skipped    {dest} (exists with your changes; use --force to overwrite)")
                continue
            verb = "overwrite" if args.dry_run else "overwrote"
        else:
            verb = "would add" if args.dry_run else "added"
        if args.dry_run and verb == "overwrite":
            verb = "would overwrite"
        print(f"{verb:<10} {dest}")
        if not args.dry_run:
            target.mkdir(parents=True, exist_ok=True)
            with open(dest, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(text)
        changed += 1
    if not args.dry_run and changed:
        print("\nDone. Claude Code picks up new files in .claude/agents/ within a few seconds;"
              " ask it to \"use the code-reviewer subagent\" to try one.")
    return 0


def _cmd_lint(args) -> int:
    if args.list_rules:
        for code, (sev, summary) in R.RULES.items():
            print(f"{code}  {sev:<7}  {summary}")
        return 0
    paths = [Path(p) for p in args.paths]
    if not paths:
        candidates = [DEFAULT_DIR]
        found = [c for c in candidates if c.is_dir()]
        if not found:
            print(f"no paths given and {DEFAULT_DIR} does not exist here. "
                  "Pass files or directories, e.g. `claude-code-subagents lint ~/.claude/agents`.", file=sys.stderr)
            return 2
        paths = found
    ignore = args.ignore.split(",") if args.ignore else []
    try:
        diags, linter = lint_paths(paths, plugin=args.plugin, ignore=ignore)
    except FileNotFoundError as exc:
        print(f"no such file or directory: {exc}", file=sys.stderr)
        return 2
    errors = sum(d.severity == "error" for d in diags)
    warnings = len(diags) - errors
    if args.format == "json":
        print(json.dumps({
            "files": linter.files_checked, "subagents": linter.agents_found,
            "errors": errors, "warnings": warnings,
            "diagnostics": [d.to_dict() for d in diags],
        }, indent=2))
    else:
        for d in diags:
            print(d.format_github() if args.format == "github" else d.format_text())
        if args.format == "text":
            summary = (f"{linter.files_checked} file(s), {linter.agents_found} subagent(s): "
                       f"{errors} error(s), {warnings} warning(s)")
            print(("\n" if diags else "") + summary)
    if errors or (args.strict and warnings):
        return 1
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="claude-code-subagents",
        description="Install tested Claude Code subagents and lint subagent front matter.",
    )
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = p.add_subparsers(dest="command", required=True)

    s = sub.add_parser("list", help="list the bundled subagents")
    s.set_defaults(func=_cmd_list)

    s = sub.add_parser("show", help="print a bundled subagent definition")
    s.add_argument("name")
    s.set_defaults(func=_cmd_show)

    s = sub.add_parser("init", help="copy bundled subagents into .claude/agents/")
    s.add_argument("--agents", help="comma-separated subset, e.g. code-reviewer,test-writer (default: all)")
    s.add_argument("--dir", default=str(DEFAULT_DIR), help="target directory (default: .claude/agents)")
    s.add_argument("--user", action="store_true", help="install into ~/.claude/agents for all projects")
    s.add_argument("--force", action="store_true", help="overwrite files you have changed")
    s.add_argument("--dry-run", action="store_true", help="show what would change without writing")
    s.set_defaults(func=_cmd_init)

    s = sub.add_parser("lint", help="validate subagent front matter (default: .claude/agents)")
    s.add_argument("paths", nargs="*", help="files or directories (directories are searched recursively for *.md)")
    s.add_argument("--format", choices=("text", "json", "github"), default="text")
    s.add_argument("--strict", action="store_true", help="exit 1 on warnings too")
    s.add_argument("--plugin", action="store_true",
                   help="files are plugin subagents: warn about fields Claude Code ignores there")
    s.add_argument("--ignore", help="comma-separated rule codes to skip, e.g. SA018,SA010")
    s.add_argument("--list-rules", action="store_true", help="print every rule and exit")
    s.set_defaults(func=_cmd_lint)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
