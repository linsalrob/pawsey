---
name: ask-agy
description: >
  Consult Antigravity (`agy`) from an active Claude Code or Codex CLI session
  for an independent Gemini-backed second opinion, review, or architectural
  sanity check. Trigger whenever the user says "Ask agy", "ask agy", "Ask
  Antigravity", "ask Antigravity", "let's ask agy", or explicitly invokes
  $ask-agy / /ask-agy — AND whenever the agent itself judges, per AGENTS.md's
  External AI collaboration policy, that a consequential scientific, strategic,
  or design decision would materially benefit from Antigravity's input. Uses a
  hybrid workflow: runs `agy -p` directly in the terminal by default for an
  immediate in-session response, with optional GitHub issue logging (and
  optional linsalrob/agent-handoffs evidence bundle) when requested or when
  local `agy` execution is unavailable.
---

# Ask Agy

Consult Antigravity (`agy` CLI) from an active Claude Code or Codex CLI
session to get an independent second opinion, critique, or design review.

Before anything else, fix `<AGENT>` for the rest of this workflow:

- `Codex` when running inside Codex CLI;
- `Claude` when running inside Claude Code.

Use `<AGENT>` (and its all-caps form, `CODEX` or `CLAUDE`, for headings)
consistently everywhere below. Never leave the literal placeholder text
`<AGENT>` in real output — always substitute the actual name.

## Trigger

Run this workflow whenever the user says phrases such as:

- `Ask agy ...`
- `Ask Antigravity ...`
- `Let's ask agy ...`
- `$ask-agy ...` or `/ask-agy ...`

The text following the trigger is normally the question for `agy`.

If the user says only `Ask agy` or `Ask Antigravity`, infer the question from the
current task and the most recent unresolved scientific, strategic, design, or
implementation decision.

Do not ask the user to repeat context that is already available in the active
session.

## Autonomous invocation

Per `AGENTS.md`'s "External AI collaboration" policy, the agent may also invoke
this workflow on its own judgement when a task hits a genuinely consequential,
uncertain, scientific, strategic, or design decision that would materially
benefit from an independent model perspective — not for routine implementation
choices.

When invoking autonomously:

- briefly tell the user what question is being handed off and why before or as
  you run it;
- do not block unrelated independent work;
- reconcile `agy`'s advice critically with local repository state before acting.

## Hybrid workflow overview

1. **Primary path — Direct CLI call via `agy -p`**: run `agy` locally in
   non-interactive print mode so the second opinion comes back immediately in
   the same session without manual copy/paste.
2. **Optional GitHub issue logging (or fallback)**:
   - if the user asked to log/record the consultation on GitHub (or the decision
     is durable/architectural and worth recording), also post the question and
     `agy`'s answer to a GitHub issue (`[Ask Agy] <topic>`);
   - if `agy` cannot run locally (not installed, unauthenticated, or blocked by
     sandbox/network constraints that cannot be lifted), fall back to creating
     a GitHub issue and ending with a `### PASTE INTO ANTIGRAVITY` block so the
     user can paste it into an Antigravity session.

## Step 1: Gather concise context

Inspect enough of the current workspace to build a self-contained prompt:

- the exact question for `agy`;
- the user's overall objective;
- what `<AGENT>` has already done or inspected;
- key findings, negative results, errors, or competing hypotheses;
- relevant file paths, branch/HEAD, commits, parameters, and constraints;
- `<AGENT>`'s own current assessment or recommendation and what it needs `agy`
  to critique, verify, or decide.

Do not dump the entire session transcript or sensitive secrets/credentials/raw
data. Summarize tightly and name exact file paths so `agy` (when running in the
same workspace) can inspect specific files if needed.

## Step 2: Run `agy -p` directly (primary mode)

Check that `agy` is available (`command -v agy`, usually `~/.local/bin/agy`).

Write the prompt to a temporary file (e.g. via `mktemp`) so quoting never
breaks, and explicitly instruct `agy` that this is a **read-only second-opinion
consultation** (do not edit files, create commits, or submit Slurm jobs unless
the user explicitly asked `agy` to take actions).

Recommended invocation:

```bash
prompt_file=$(mktemp /tmp/ask-agy-XXXXXX.txt)
cat <<'EOF' > "$prompt_file"
You are being consulted by an active <AGENT> session for an independent second opinion.
Advise and analyse only — do NOT edit files, stage/commit changes, or submit jobs.

## Question
<exact question>

## Objective
<user goal>

## Current state & evidence
<concise summary, relevant paths/symbols/results>

## <AGENT>'s current assessment
<current recommendation and uncertainties>

## What I need from you
Be direct and critical. Distinguish verified facts from assumptions, flag any
gaps or risks, and state your recommended decision or next step.
EOF

agy -p "$(cat "$prompt_file")" \
    --mode plan \
    --disable-slash-commands \
    --print-timeout 300s \
    --output-format text
rm -f "$prompt_file"
```

Notes on running `agy`:

- `--mode plan` keeps `agy` in read-only planning/analysis mode so it does not
  modify workspace files while still being able to inspect the repository.
- `--disable-slash-commands` prevents prompt text containing `/...` from
  triggering slash-command expansion.
- `stdout` contains `agy`'s response; `stderr` carries CLI diagnostics.
- **Sandbox/network note**: `agy` writes runtime state under
  `~/.gemini/antigravity-cli/` (logs, `installation_id`, conversations) and
  connects to the Gemini backend over the network. If `<AGENT>`'s default
  sandbox blocks `~/.gemini/antigravity-cli/` or network access, retry `agy`
  using your harness's unsandboxed/network execution path (or ask permission if
  prompted). Only pass `--sandbox` to `agy` itself if you want `agy`'s own
  subprocesses sandboxed too.
- Optional model/effort overrides: pass `--effort high` (or `medium`/`xhigh`)
  or `--model <name>` only if the user asks for a specific effort level or
  model.
- If `agy` is missing or fails because it cannot authenticate or reach the
  backend, tell the user briefly and switch to the **Fallback GitHub handoff**
  below.

## Step 3: Reconcile and respond

Do not treat `agy`'s answer as infallible:

1. Verify any file paths, symbols, or commands `agy` cites against your actual
   workspace if you plan to act on them.
2. Report concisely to the user:
   - what `agy` concluded / recommended;
   - where you agree or disagree and why;
   - the concrete next step you recommend (or are taking).

## Optional Step 4: Log to GitHub issue

Perform this step **only** when:
- the user explicitly requested a GitHub issue / durable handoff, **or**
- you are falling back because local `agy -p` could not run.

### Determine target repository

- **Mode A (GitHub-backed repo)**: current workspace is a Git repo with a
  GitHub remote identifiable by `gh repo view` -> create the issue in the
  current repository.
- **Mode B (non-Git or non-GitHub workspace)**: create the issue in
  `linsalrob/agent-handoffs` (only if `linsalrob/agent-handoffs` is configured
  and accessible; do not push confidential, patient-identifiable, or bulk raw
  data).

If a compact evidence bundle in `linsalrob/agent-handoffs` is needed (Mode B or
untracked local summaries/figures), follow the same `projects/<project>/handoffs/<handoff-id>/`
layout and size limits (`<100 KB` Markdown, `<1 MB` tables, `<5 MB` images,
`<10 MB` total) used by `ask-chatgpt` and `ask-claude`, and never copy secrets
or sensitive data.

### Issue title and body

Title:

    [Ask Agy] <specific question or decision>

If `agy -p` already succeeded and you are logging the completed consultation:

1. Create the issue with `<AGENT> → Antigravity` context (Question, Objective,
   Current state, Important findings, `<AGENT>`'s assessment).
2. Add `agy`'s response as an issue comment headed `# Antigravity → <AGENT> response`
   (or include a `## Antigravity response` section directly in the issue body).
3. Share the issue URL with the user.

### Fallback handoff when `agy -p` could not run

If `agy -p` failed or is unavailable, create the issue with instructions asking
Antigravity to finish with `### PROMPT FOR <AGENT (all-caps)>`, share the issue
title and URL, and **end the response** with:

### PASTE INTO ANTIGRAVITY

```text
Please read this <AGENT> → Antigravity handoff issue:

<ISSUE_URL>

This comes from my active <AGENT> session. Please inspect the issue and any
relevant repository context.

If the issue links to supporting material in
https://github.com/linsalrob/agent-handoffs, inspect the relevant project and
handoff directory as part of the analysis.

Please answer the question posed in the issue, add your analysis as a comment
on the issue, and end with a section called:

### PROMPT FOR <AGENT (all-caps)>

containing a self-contained prompt in a fenced text block that I can paste back
into my <AGENT> session to continue the work.
```

Substitute `<AGENT>` and `<AGENT (all-caps)>` (e.g. `Claude` / `CLAUDE` or
`Codex` / `CODEX`) before outputting.
