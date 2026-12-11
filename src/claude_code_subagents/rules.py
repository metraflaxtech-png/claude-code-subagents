"""What Claude Code accepts in subagent front matter.

Source: https://code.claude.com/docs/en/sub-agents (frontmatter reference) and
https://code.claude.com/docs/en/tools-reference (tool names), checked 2026-12-11.
"""

KNOWN_FIELDS = (
    "name",
    "description",
    "tools",
    "disallowedTools",
    "model",
    "permissionMode",
    "maxTurns",
    "autoCompactWindow",
    "skills",
    "mcpServers",
    "hooks",
    "memory",
    "background",
    "omitClaudeMd",
    "effort",
    "isolation",
    "color",
    "initialPrompt",
    "experimental",
)

# Fields Claude Code ignores when the subagent ships inside a plugin.
PLUGIN_IGNORED_FIELDS = ("hooks", "mcpServers", "permissionMode", "initialPrompt")

MODEL_ALIASES = ("sonnet", "opus", "haiku", "fable", "inherit")
PERMISSION_MODES = ("default", "acceptEdits", "auto", "dontAsk", "bypassPermissions", "plan", "manual")
MEMORY_SCOPES = ("user", "project", "local")
EFFORT_LEVELS = ("low", "medium", "high", "xhigh", "max")
ISOLATION_MODES = ("worktree",)
COLORS = ("red", "blue", "green", "yellow", "purple", "orange", "pink", "cyan")
CACHE_TTLS = ("5m", "1h")
MIN_AUTO_COMPACT_WINDOW = 100_000
MAX_NAME_LENGTH = 256
DESCRIPTION_TOKEN_BUDGET = 15_000  # combined descriptions; Claude Code warns above this

BUILTIN_TOOLS = (
    "Agent", "Artifact", "AskUserQuestion", "Bash", "CronCreate", "CronDelete", "CronList",
    "Edit", "EndConversation", "EnterPlanMode", "EnterWorktree", "ExitPlanMode", "ExitWorktree",
    "Glob", "Grep", "LSP", "ListAgents", "ListMcpResourcesTool", "ListPlugins", "ListSkills",
    "Monitor", "NotebookEdit", "PowerShell", "PushNotification", "REPL", "ReadMcpResourceTool",
    "Read", "RemoteTrigger", "ReportFindings", "ScheduleWakeup", "SearchPlugins", "SearchSkills",
    "SendFeedback", "SendMessage", "SendUserFile", "ShareOnboardingGuide", "Skill",
    "SubagentHandback", "SuggestPluginInstall", "SuggestSkills", "TaskCreate", "TaskGet",
    "TaskList", "TaskOutput", "TaskStop", "TaskUpdate", "TodoWrite", "ToolSearch",
    "WaitForMcpServers", "WebFetch", "WebSearch", "Workflow", "Write",
    "Task",  # older name of Agent, still accepted as an alias
)

# Claude Code removes these from every subagent, even when listed in `tools`.
# (Agent is only removed at the depth limit and ExitPlanMode only outside plan mode,
# so they are not listed here.)
REMOVED_FROM_SUBAGENTS = (
    "AskUserQuestion",
    "EndConversation",
    "EnterPlanMode",
    "ScheduleWakeup",
    "WaitForMcpServers",
    "Workflow",
)

# Rule codes, severities, and one-line summaries (used by `lint --list-rules` and the README).
RULES = {
    "SA001": ("error", "file has no front matter, or the opening --- is not the first line"),
    "SA002": ("error", "front matter is not valid YAML"),
    "SA003": ("error", "front matter is not a mapping of fields"),
    "SA004": ("error", "missing `name`"),
    "SA005": ("error", "invalid `name` (not a string, starts with -, contains :, or longer than 256 characters)"),
    "SA006": ("error", "missing or empty `description`"),
    "SA007": ("warning", "two files define the same `name`"),
    "SA010": ("warning", "unknown field (Claude Code ignores it silently)"),
    "SA011": ("error", "value is not one of the documented options"),
    "SA012": ("error", "value has the wrong type"),
    "SA013": ("warning", "tool name is not a documented Claude Code tool or an mcp__ pattern"),
    "SA014": ("warning", "tool is removed from every subagent, listing it has no effect"),
    "SA015": ("warning", "tool listed in both `tools` and `disallowedTools`"),
    "SA016": ("warning", "`cacheTtl` at the top level; it belongs under `experimental`"),
    "SA017": ("warning", "empty system prompt (no Markdown body after the front matter)"),
    "SA018": ("warning", "description is too short to tell Claude when to delegate"),
    "SA019": ("warning", "combined descriptions exceed Claude Code's 15,000-token startup warning"),
    "SA020": ("warning", "field is ignored for plugin subagents (--plugin)"),
    "SA021": ("error", "`tools` is empty or lists no usable tool, so the subagent usually fails to launch"),
}
