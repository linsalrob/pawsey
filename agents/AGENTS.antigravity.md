## Antigravity overlay

Everything above this heading is the shared base (`AGENTS.md`), common to
every CLI agent. Everything from here down is Antigravity-specific (`agy` CLI /
Antigravity IDE / Antigravity 2.0) and is only appended when `build.sh` builds
Antigravity's installed global rules (see the "Scope and provenance" section
above). Edit this file, not the shared base, for anything that applies to
Antigravity and no other agent.

Antigravity auto-loads global rules from `~/.gemini/config/rules/*.md` (and
global skills from `~/.gemini/config/skills/<name>/SKILL.md`), with a **24,000-byte
per-file cap** on each rule file (truncating larger files on line boundaries)
and a **20,000-token aggregate rules budget** (demoting overflow rules to
on-demand file pointers). Because the shared base plus this overlay exceeds
24 KB, `build.sh` splits the combined guidance on section boundaries into
modular `trigger: always_on` rule files under
`~/.gemini/config/rules/pawsey-*.md` rather than installing a single oversized
`GEMINI.md` that Antigravity would silently truncate.

For the shared base's `<AGENT>` placeholders (used in the "External AI
collaboration" section and by the `ask-chatgpt` / `ask-claude` skills): this
session's `<AGENT>` is `Antigravity` (`ANTIGRAVITY` in all-caps contexts). The
`ask-agy` skill is intentionally installed only for Claude Code and Codex CLI,
not for Antigravity itself.

### Relationship to Antigravity's sandbox and permission system

The shared base's "Pre-approved routine commands" section (and Slurm/HPC
authorisation language elsewhere in it) states *policy* — what the user
considers acceptable to do without asking again. It does **not** bypass or
reconfigure Antigravity's terminal sandbox (`BypassSandbox`), tool execution
policy (`always-proceed`, `request-review`, `strict`, `proceed-in-sandbox`),
non-workspace file access policy, internet access policy, or `settings.json` /
permission grants.

- Always attempt `run_command` in standard sandbox mode (`BypassSandbox: false`)
  first.
- Only retry a command with `BypassSandbox: true` when it genuinely requires
  network access or host/scheduler paths outside the sandbox (for example `gh`,
  `git fetch`/`push`, or Slurm commands blocked by the sandbox). Split chained
  commands so only the command that needs it runs outside the sandbox.
- If Antigravity still prompts for approval on a policy-approved action, that
  is Antigravity's permission harness doing its job, not a policy conflict.

### Context7 MCP

This repo does not configure any MCP servers in `~/.gemini/config/mcp_config.json`,
so whether Context7 is available depends on the user's own Antigravity MCP
setup. Use the shared base's Context7 guidance only when Context7 tools are
actually available in the current session; otherwise fall back to official
version-matched documentation.

### Antigravity's built-in systems

Antigravity's own skills, rules, subagents, workflows, artifacts, scheduling,
and CLI/IDE/App surfaces are documented in its own system prompt and built-in
skills (`agy-customizations`, `antigravity-guide`) and don't need restating
here. This overlay exists only to add Pawsey-specific policy on top of that.
