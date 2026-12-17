---
name: pr-workflow
description: "Pull-request policy: when and how to bump versions, the approved gh commands for PR work, and replying to and resolving GitHub review threads once addressed. Use when creating or updating a pull request, preparing a release-affecting change, or addressing PR review comments from people or bots."
---

# Pull-request workflow

Part of the shared Pawsey agent guidance (`agents/AGENTS.md` in linsalrob/pawsey); loaded on demand to keep startup context small.

## Version updates for pull requests

- Follow the repository’s documented release and versioning policy.
- Increment a version when the user requests it, repository guidance requires it, or existing project practice clearly couples behavior-changing pull requests to version changes.
- Do not add a version bump when versions are release-managed, tag-derived, or automated unless the established workflow requires a source-file change.
- Determine the authoritative version source and affected package or workspace member before editing.
- Follow the project’s existing scheme; do not assume semantic versioning when the repository uses another convention.
- Under semantic versioning, use patch for backward-compatible fixes, minor for backward-compatible functionality, and major for intentional breaking changes. Treat pre-1.0 conventions according to repository policy.
- Update lockfiles, generated metadata, changelogs, or documentation only when required by the established release workflow.
- Include any version change in the pull-request summary.
- If the authoritative version source or appropriate increment cannot be determined, do not guess; ask the user when the choice blocks the task or report that no version was changed.
- In a workspace or monorepo, change only the version of the affected publishable unit unless the repository’s coordinated-release policy requires otherwise.

## GitHub inspection

Long-running monitoring commands must use bounded waits or provide periodic progress updates, and should stop when the requested terminal condition is reached.

When the user asks to create, update, monitor, or address feedback on a pull request, the
following authenticated GitHub CLI operations are approved:

```text
gh repo view
gh pr list
gh pr diff
gh issue list
gh issue view

gh --version
gh auth status
gh pr create ...
gh pr view <current-pr> ...
gh pr checks <current-pr> ...
gh pr comment <current-pr> --body "@codex review"
gh run list --repo linsalrob/ ...
gh run view <relevant-run> ...
gh run watch <relevant-run> ...
gh api graphql ...
gh api repos/linsalrob/<repository>/actions/workflows
gh api repos/linsalrob/<repository>/actions/runs...
```

Treat `gh` failures caused by restricted sandbox networking separately from invalid, missing, or expired GitHub credentials.
GitHub network failures inside a restricted sandbox may be retried with the environment's required network elevation.
When network access is unavailable, report that authentication could not be verified from the sandbox; do not conclude that the user's credentials are invalid.


When appropriate, retry `gh` outside the restricted sandbox or request network permission rather than asking the user to reauthenticate immediately.

The GraphQL approval includes reading pull-request review threads, replying to them, and
resolving a thread once its actionable feedback has been addressed (see below).  Posting `@codex review` is approved only for requesting a
re-review of a pull request the user asked the agent to monitor.

Some agents bundle their own repository-local GitHub helper scripts (for example, Codex
CLI's plugin-cache `gh-fix-ci` / `gh-address-comments` scripts). See that agent's overlay
(`AGENTS.codex.md`, etc.) for the approved paths — this is agent-specific tooling, not a
general convention, so it isn't listed here.

**Whenever the agent addresses a GitHub review comment or review thread, it marks
that thread as resolved**, without waiting to be asked. This applies to comments from
people and from review bots (e.g. Codex). Once the change that addresses it is pushed:

1. reply on the thread, saying what changed and naming the commit;
2. resolve the thread (GraphQL `resolveReviewThread`).

Do not leave addressed threads open for the user to close. Do not resolve
informational, disputed, ambiguous, or unaddressed threads, or threads where the
agent declined the suggestion: reply with the reasoning and leave them for the user.
