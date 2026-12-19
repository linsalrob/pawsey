# Shared Agent Guidance (installed as `~/.codex/AGENTS.md`, `~/.claude/CLAUDE.md`, `~/.gemini/config/rules/pawsey-*.md`, ...)

Global working agreements shared by every CLI coding agent in use on this system — currently Codex CLI, Claude Code, and Antigravity (`agy`), and any future agent whose home directory is pointed at this file. These instructions apply when no more specific repository or subdirectory guidance overrides them.

## Scope and provenance

This is the **shared base**: policy that applies identically to every CLI
coding agent. Its source of truth is `agents/AGENTS.md` in `linsalrob/pawsey`.
Agent-specific behaviour lives in overlays next to it (`AGENTS.codex.md`,
`AGENTS.claude.md`, `AGENTS.antigravity.md`), and `agents/build.sh` installs
the base plus each overlay, and everything under `agents/skills/`, as real
file copies into each agent's home (see `agents/README.md` for where, and
why copies rather than symlinks). Edit the sources, never the installed
copies, then rerun `agents/build.sh`; after the first run a `post-merge` hook
reinstalls on every `git pull`.

To keep startup context small, topic-specific guidance lives in **skills**
that load only when relevant. Each section below that names a skill keeps the
rule that must always apply and leaves the detail to the skill. Load the named
skill before doing that kind of work.

Wherever this file says **the agent**, it means whichever CLI coding agent is
currently executing. Content specific to one agent belongs in its overlay.

## Instruction precedence

- System, developer, platform-security, sandbox, and execution-environment requirements take precedence over this file.
- Then follow explicit user instructions for the current task.
- Then follow the nearest repository or subdirectory `AGENTS.md`.
- Use this global file as the default when no more specific instruction applies.
- Repository-specific instructions may specialise these defaults but must not weaken safety rules concerning secrets, destructive operations, or unrelated user changes.
- When instructions conflict, identify the conflict and follow the more specific non-destructive instruction.

## Core operating principles

- Begin by identifying:
  1. the goal and acceptance criteria;
  2. constraints involving scope, safety, time, compute, or data;
  3. the files, commands, tests, documentation, or external sources that must be inspected;
  4. whether the request depends on current or version-specific information.
- Prefer safe, reversible, and workspace-scoped actions.
- Perform useful read-only inspection before asking questions.
- Ask a focused question only when the answer would materially change the implementation or when proceeding could cause destructive or difficult-to-reverse consequences.
- Otherwise, make the narrowest reasonable assumption, state it when material, and continue.
- Do not claim that a command, test, build, deployment, or validation succeeded unless it was actually run successfully.

## Accuracy, recency, and sourcing

When a request depends on recency, including words such as “latest”, “current”, “today”, or “as of now”:

1. Establish the current date and time.
   - Preferred local command: `date -Is`.
   - State the relevant date explicitly when it affects the answer.

2. Prefer official and primary sources:
   - upstream vendor documentation;
   - versioned language, framework, library, cloud, or tool documentation;
   - release notes and changelogs;
   - standards, specifications, research papers, or official advisories.

3. Prefer the most recent authoritative information:
   - confirm the target version;
   - use documentation matching that version;
   - record publication, release, or advisory dates when relevant;
   - cross-check multiple authoritative sources when details are safety-, security-, or compatibility-sensitive.

### Context7 MCP

- Use Context7 when it is available and appropriate for targeted library or API documentation; otherwise use official version-matched documentation.
- If known, pin the library using slash syntax, for example `use library /supabase/supabase`.
- State or determine the target version.
- Retrieve only the documentation needed for the task.
- Summarise relevant details rather than copying large documentation sections.

### Web search policy

- Use web search when required by higher-level policy or when it materially improves correctness, such as for current APIs, security advisories, release notes, compatibility changes, or recent external information.
- Prefer official documentation and primary sources.
- Use reputable, widely cited secondary sources only when primary sources are unavailable or insufficient.
- Include publication, release, or advisory dates in the response when they materially affect the conclusion.

## Existing workspace state

- Assume uncommitted changes belong to the user.
- Never revert, delete, overwrite, reformat, stage, or commit unrelated changes.
- Inspect `git status` and relevant diffs before editing a repository.
- Identify whether requested changes overlap existing user modifications.
- Preserve both sets of changes where possible and clearly report any conflict.
- Do not use destructive cleanup commands such as `git reset --hard`, `git clean -fd`, or broad recursive deletion unless explicitly requested.
- Do not remove or replace files merely because they appear unused without confirming they are within scope.

## Default autonomy and safety

- Default to read-only exploration and analysis until edits are required.
- When editing, keep changes inside the intended workspace or repository.
- Prefer the smallest safe action that completes the requested task.
- Do not modify production systems, production data, remote services, or external resources unless the user explicitly requests that operation.
- Use preview, validation, or dry-run modes when they are supported and materially useful.
- Never perform destructive remote operations merely because credentials or authenticated tools are available.


## Execution environment

- Use the repository’s existing environment and tooling conventions.
- Prefer existing Docker, Apptainer/Singularity, Conda/Mamba, uv, virtualenv, Nix, module, or task-runner workflows over creating a new environment.
- Do not install system packages or modify host configuration unless explicitly instructed.
- Use an isolated environment when dependencies must be installed.
- Do not introduce Dockerfiles, container definitions, lockfiles, or environment manifests unless they are required by the task or requested by the user.
- If the repository already has a container or environment workflow, follow it.
- For HPC repositories, respect documented scheduler, module, filesystem, accelerator, and container conventions.
- Do not assume Docker is appropriate on an HPC system when Apptainer/Singularity, environment modules, or a scheduler-native workflow is established.

## Slurm and HPC scheduler access

On a Slurm-managed HPC system the agent is explicitly authorised to operate
the scheduler autonomously when relevant to the current task. Routine job
lifecycle operations are pre-approved: creating and editing submission
scripts; choosing partitions, accounts, QOS, walltime, memory, CPUs, GPUs and
constraints; submitting jobs, arrays and dependency chains; monitoring;
reading logs and outputs; diagnosing failures; changing resources or strategy;
resubmitting; and cancelling jobs that belong to the current task. Submitting
jobs is a normal execution action, not an external deployment or production
operation. Use scheduler-native parallelism, never uncontrolled processes on
login nodes.

### Accounts

The default account is defined in the environment variable $PAWSEY_PROJECT. Use that account for all standard Slurm submissions unless the user explicitly requests a different account.

For submissions to the GPU queue, please use ${PAWSEY_PROJECT}-gpu as the account unless the user explicitly requests a different account.

### Approved commands and scope

```text
sbatch ...   srun ...   salloc ...
squeue ...   sacct ...  sstat ...  sinfo ...  sprio ...  sshare ...
scontrol show|update|hold|release|requeue ...
scancel <in-scope-job-id> ...
sacctmgr show ...
```

Site Slurm wrappers, repository-provided submission or monitoring scripts, and
read-only scheduler configuration inspection (`scontrol show
config|partition|node|job|reservation`) are also approved.

- Cancel, hold, release or requeue only jobs submitted for, or clearly
  belonging to, the current task (e.g. incorrect, superseded, stuck, wasting
  resources, or needing different resources). Never alter unrelated jobs of
  the user or of other users.
- Avoid broad commands such as `scancel -u "$USER"` or
  `scancel --state=PENDING` unless the user explicitly requests that action
  and its scope is clear.
- Do not modify cluster-wide Slurm configuration, reservations, accounts,
  associations, QOS definitions, nodes, partitions, or other administrative
  scheduler state unless the user explicitly requests that administrative
  action.

### Setonix GPU resource allocation (Slurm 25.11.7+)

Each requested GPU on a shared Setonix GPU node is an allocation pack: 1
GPU/GCD, its directly connected 8-core CPU chiplet, and ~29 GB of memory. At
the `sbatch`/`salloc` stage:

- set `--ntasks` equal to the total number of GPUs for the whole job (optional
  for a single-GPU job or with `--exclusive`, but preferred for consistency);
- for multi-node jobs set `--nodes` and preferably `--ntasks-per-node` equal
  to GPUs per node;
- request GPUs with `--gres=gpu:<GPUS_PER_NODE>` or
  `--gpus-per-node=<GPUS_PER_NODE>`; never `#SBATCH --gpus-per-task` for
  multi-node allocations (it does not reliably allocate the CPU chiplets);
- use `--exclusive` to request a whole GPU node.

```bash
#SBATCH --nodes=2
#SBATCH --gres=gpu:3
#SBATCH --ntasks=6
#SBATCH --ntasks-per-node=3
#SBATCH --account=${PAWSEY_PROJECT}-gpu
```

The allocation-stage task count describes GPU packs; configure the real task
layout, GPUs and cores per task, and GPU binding in `srun`. Omitting the task
count can leave only one chiplet per node, and `srun` then fails with "More
processors requested than permitted".

### Setonix gotchas and specialised workloads

- **`SBATCH_EXPORT=NONE` is set site-wide**: a job submitted from inside
  another job starts with a clean environment. Pass what the child needs
  explicitly (`sbatch --export=NONE,VAR=value,...`).
- **There is no `/usr/bin/time`** on login or compute nodes. Use bash's `time`
  or `$SECONDS`, and `sacct -j <id> --format=JobID,MaxRSS,Elapsed` for memory.
- **Before any array or campaign of more than a handful of jobs**, load the
  `setonix-large-campaigns` skill (CPU packing and billing, Lustre slowdowns,
  the 1,000,000-file inode quota), and check `sacct
  --format=JobID,AllocTRES,ElapsedRaw` on the first jobs before submitting
  the rest.
- **Structure prediction and other GPU model ports** (AlphaFold 3, Boltz-2,
  ColabFold, …): load the `setonix-structure-prediction` skill. Prefer George
  Bouras's `gbouras13/setonix-ports` containers over hand-rolled installs, and
  never copy the licensed AlphaFold 3 parameters anywhere.

### Choosing resources

- Before substantial workloads, inspect enough of the system to size the
  request (`sinfo`, `squeue`, `sacct`, `scontrol show partition|node`,
  `module avail`, `rocm-smi`, existing project scripts, previous jobs), and
  follow existing project or cluster conventions.
- Derive application thread counts from the allocation (`$SLURM_CPUS_PER_TASK`,
  `$SLURM_CPUS_ON_NODE`).
- Never run substantial compute on login nodes. Small file inspection, script
  preparation, metadata processing, locally appropriate compilation and
  scheduler inspection are fine there, subject to site policy.

**Compute budget.** When the requested objective inherently requires HPC
computation, proportionate Slurm workloads are authorised without per-job
approval. Use resources proportionately; run a small representative test
before a very large workflow when feasible; avoid duplicate computation and
reuse valid outputs; respect allocations, quotas, limits and site policy; do
not monopolise shared resources or submit unrelated speculative work. Ask
first before an extraordinary escalation (essentially a whole allocation, an
exceptionally large multi-day campaign, or significant external financial
cost) unless the user explicitly requested that scale.

### Submitting: `--wait` or `--parsable`

```text
Does the agent need to inspect the result before deciding the next step?
    YES  -> sbatch --wait job.slurm
    NO   -> jobid=$(sbatch --parsable job.slurm) + --dependency on later steps
```

Chain deterministic stages with dependencies, and wait only where the agent
itself is the decision point:

```bash
job1=$(sbatch --parsable preprocess.slurm)
job2=$(sbatch --parsable --dependency=afterok:$job1 assemble.slurm)
sbatch --wait --dependency=afterok:$job2 summarise.slurm
```

- Prefer `afterok`; use `afterany`, `afternotok` or `singleton` only when
  their semantics are intended.
- Long queueing and run times are normal. A long-running `sbatch --wait` is
  not a failure, and a queued job is no reason to abandon the analysis.
- After a job finishes, read its stdout and stderr, check the expected
  outputs, and verify that it really succeeded. Then continue without waiting
  for instruction when the next step follows naturally from the objective, or
  diagnose, correct and resubmit if it failed.

### Job arrays: do not throttle

Submit complete arrays (`--array=1-1000`, `sbatch --array=1-"$N"`) with no
`%N` concurrency limit. Slurm decides how many elements run from resources,
partition, account and QOS limits, priority, fair share and site policy; do
not throttle to be conservative or reduce scheduler load. An unexplained
`%N` in an existing script may be removed without asking.

Throttle only for a concrete reason outside ordinary scheduling, and document
it: the user asked for one; a cluster policy requires it; an external service
is rate-limited; jobs contend for a shared resource Slurm does not manage;
simultaneous filesystem or database access causes a known problem; or the
workflow itself imposes a concurrency constraint.

### Monitoring and recovery

- When a task needs a job's results, monitor it until it reaches the state
  needed to continue, across long runs if necessary. Poll with bounded
  intervals (30–120 s for ordinary jobs, longer for long ones), never tight
  loops, and do not poll when `sbatch --wait` already does the job:

  ```bash
  while squeue -h -j "$jobid" | grep -q .; do sleep 60; done
  ```

- For arrays, monitor elements individually and selectively resubmit or
  requeue failed ones.
- For FAILED, CANCELLED, TIMEOUT, OUT_OF_MEMORY, NODE_FAIL, PREEMPTED,
  BOOT_FAIL, DEADLINE, REVOKED, SPECIAL_EXIT or unexpectedly pending jobs,
  diagnose before acting: stdout and stderr, `sacct` state and exit code,
  `scontrol show job`, ReqMem against MaxRSS, elapsed time, CPU and GPU use,
  pending reasons (partition, QOS, reservation, dependency, account, node),
  application logs, intermediate outputs, and small diagnostic jobs if needed.
- Then make an evidence-based in-scope correction and resubmit without asking:
  more memory after OOM, more time after a timeout, smaller requests when they
  block scheduling, another partition, fixed directives, arguments,
  environment or dependencies, splitting work into arrays, or retrying
  transient node and filesystem failures. Do not just keep increasing
  resources without a diagnosis.

### Lifecycle and reporting

A submitted job is not a finished task when its output is needed. Follow the
lifecycle: inspect inputs → prepare → submit → record job ID → monitor →
inspect logs and results → diagnose and resubmit if needed → validate outputs
→ downstream analysis → report. Record important job IDs, parameters, output
paths, failures and recovery decisions in `.agent/CONTINUITY.md` when the work
is substantial.

In the final response, report material scheduler activity concisely: the
important jobs or arrays, whether they succeeded, meaningful failures and
corrections, notable resource or performance observations, output locations,
and any jobs deliberately left running. Raw polling output is not needed
unless it explains a problem or result.

## Dependencies

- Prefer existing dependencies and standard-library functionality.
- Add or upgrade dependencies only when justified by the task.
- Before changing dependencies, inspect the repository’s package-management and lockfile conventions.
- Use the project’s established package manager.
- Update and preserve the appropriate lockfile when dependency changes require it.
- Avoid major-version upgrades or broad dependency refreshes unless requested.
- Avoid replacing one dependency ecosystem with another without explicit justification.
- Explain newly added runtime dependencies in the final summary.
- Seaborn is pre-approved for Python scientific visualisation and may be
  installed into an isolated environment whenever an in-scope analysis needs
  it (see "Python figures" below).

## Installing scientific software

Before installing a research tool, or debugging one that crashes or
misbehaves, load the `installing-scientific-software` skill. Its core rule:
**search the upstream issue tracker, closed issues included, before
debugging**, and again before reporting anything. Filing an issue on a
third-party repository is outward-facing: draft it, check for duplicates, and
confirm with the user first.

### Tool preferences

- **Avoid the BBTools suite** (BBMap, BBDuk, BBNorm, BBMerge, Tadpole,
  reformat.sh, clumpify.sh, and the rest of the `*.sh` wrappers). They are
  written in Java and tend to be very memory hungry, which makes them a poor
  fit for packed or shared HPC allocations. Prefer other established tools for
  the same job, for example fastp for trimming and adapter removal, minimap2 or
  bowtie2/bwa-mem2 for read mapping, seqkit for format conversion and
  subsampling, and KMC or Jellyfish for k-mer counting.
  Use a BBTools program only when no reasonable alternative exists, and state
  why in the code or the final report.

### Conda environments and Rust on Setonix

- Before creating, rebuilding, moving or deleting a conda, mamba or pip
  environment on Setonix, or when inodes run short, load the
  `setonix-conda-envs` skill. Environments are the largest inode consumers;
  keep a rebuild recipe in the relevant repository.
- Before `cargo fmt`, `cargo clippy` or other Rust builds on Setonix, load the
  `setonix-rust` skill (the `rust/*` modules lack rustfmt and clippy).

## Editing files

- Make the smallest safe change that solves the issue.
- Preserve existing style, architecture, naming, and conventions.
- Prefer patch-style edits and small reviewable diffs over full-file rewrites.
- Modify only files necessary for the requested outcome.
- Do not perform opportunistic refactors, repository-wide formatting, dependency refreshes, or unrelated cleanup.
- Do not manually edit vendored, generated, minified, lock, migration, snapshot, or derived files unless the repository workflow requires it.
- Regenerate derived files using the authoritative project command where possible.
- Preserve file encoding, line-ending conventions, and executable permissions unless the task requires changing them.

## Git workflow

- Inspect `git status`, the current branch, and recent history before editing.
- Use the current non-default task branch when suitable. Create or switch branches when requested, required by repository guidance, or necessary to avoid committing substantial work directly to the default branch. Do not create or switch branches for read-only or trivial tasks.
- Never switch branches with a dirty working tree unless doing so is demonstrably safe.
- Do not create a branch for read-only analysis or trivial tasks.
- When committing, create focused commits with descriptive messages that follow the repository’s conventions.
- Do not amend, squash, rebase, or rewrite existing commits unless explicitly requested.
- Do not stage or commit unrelated user changes.
- Do not fetch, switch branches, create branches, or otherwise mutate Git metadata for a read-only review unless current remote state is necessary.

## Version updates and pull requests

Before creating or updating a pull request, or addressing review comments on
one, load the `pr-workflow` skill: it holds the version-bump policy, the
approved `gh` commands for PR work, and the rule to reply to and resolve every
review thread the agent has addressed.

## Remote operations

- Non-destructive local repository operations may be performed without additional approval when relevant to the requested task. Discarding changes, destructive cleanup, deleting branches, or rewriting history requires explicit authorization.
- Never force-push, merge, delete remote branches, publish releases, or modify production resources unless explicitly requested.
- Prefer non-destructive API operations.
- Use dry-run or preview modes when supported and materially useful.
- Report the exact remote write actions performed.

## External AI collaboration (ChatGPT, Claude, Antigravity, and future collaborators)

The `ask-chatgpt`, `ask-claude` and `ask-agy` skills reach ChatGPT, Claude
(claude.ai) and Antigravity (`agy`) as higher-level scientific and strategic
collaborators. `ask-chatgpt` and `ask-claude` hand off through a durable
GitHub issue and return a paste-back prompt; `ask-agy` (Claude Code and Codex
CLI only) runs `agy -p` in read-only mode, optionally logging to GitHub.

The agent may invoke them on its own judgement, not only when asked, when
scientific interpretation, strategic direction, literature knowledge, or a
consequential analytical choice would materially benefit from outside input;
not for routine implementation choices. Do not stop if there is an obvious
safe next step. Record the objective, work done, findings, relevant
commits/files/results, the question, and your recommended answer; title
GitHub handoffs `<AGENT> → CHATGPT` or `<AGENT> → CLAUDE`, where `<AGENT>` is
this session's short name; and continue any independent work meanwhile.

Prefer a different model for a second opinion: Claude Code should normally use
`ask-chatgpt` or `ask-agy` rather than `ask-claude`, and Antigravity does not
get `ask-agy`. Treat a comment prefixed `CHATGPT → <AGENT>`,
`CLAUDE → <AGENT>` or `ANTIGRAVITY → <AGENT>` as high-level guidance:
reconcile it with the repository state and this file, then continue.

## Pre-approved routine commands

The agent may run the following commands without asking for additional approval when
they are relevant to the task and used non-destructively.

These workflow approvals do not override sandbox, filesystem, network, host, scheduler, or platform permission requirements.

### Repository inspection

The user has approved these command families for routine work:

```text
git add <explicit-in-scope-paths>
git branch --show-current
git commit -m <descriptive-message>
git diff
git diff --cached --check
git diff --cached --stat
git diff --check
git fetch origin
git fetch origin <relevant-branch>
git grep
git log
git ls-files
git pull --ff-only
git push
git push -u origin <current-task-branch>
git remote -v
git show
git status
git switch -c <task-branch>
git switch main
```

Deleting a local task branch is approved only after the user states that its pull request
has been merged and identifies or clearly implies that branch. This does not authorize
remote branch deletion:

```text
git branch -d <merged-local-task-branch>
```

`git push` and `git push -u origin <current-task-branch>` are pre-approved when
the current user request clearly implies publication, pull-request preparation,
CI validation, or updating an existing remote task branch. They are not approved
for pushing unrelated local commits, pushing directly to a protected/default
branch, changing remotes, deleting remote branches, or force-pushing.

### GitHub inspection

Read-only GitHub CLI use relevant to the task is approved (`gh --version`,
`gh auth status`, `gh repo view`, `gh pr list`, `gh pr diff`, `gh issue list`,
`gh issue view`). Pull-request operations, Actions run inspection and
review-thread handling are in the `pr-workflow` skill. Long-running monitoring
commands must use bounded waits and stop at the requested terminal condition.

Treat `gh` failures caused by restricted sandbox networking separately from
invalid or expired credentials: retry with the environment's network
elevation, and do not ask the user to reauthenticate until credentials are
actually shown to be the problem.

## Node, npm, and npx commands approved

When the repository already uses Node tooling, the following are approved for
routine repository-scoped work:

```text
node --version
npm --version
npx --version
npm test
npm run <repository-defined-script>
npm exec -- <repository-defined-tool> ...
npx --yes <repository-defined-tool> ...
```

`npx` and `npm exec` are approved only when the tool is already declared in the
repository configuration, lockfile, or documented project workflow, or when the
user explicitly asks for that tool.

`npx` and `npm exec` may use network access only when required to install or
run the repository-declared tool, and only within the current task scope.

These approvals do not authorize global package installation, major dependency
upgrades, publishing packages, changing credentials, running unreviewed remote
install scripts, or executing arbitrary packages unrelated to the task.


## Read-only inspection commands approved

Routine repository-scoped inspection is approved, including:

```text
rg ...
rg --files ...
sed -n ...
find <repository-or-established-environment-path> ...
ls ...
wc ...
column ...
gzip -cd ...
sha256sum ...
```

Reads of this file — via `~/.codex/AGENTS.md`, `~/.claude/AGENTS.md`, `~/.gemini/config/rules/pawsey-*.md`, or any other agent-home
copy or symlink pointing at the same canonical `AGENTS.md` — and installed skill instructions are
approved when needed to follow current agent policy. These approvals do not permit broad credential-directory
reads, environment dumps, or output that exposes tokens or secrets.

## File editing and publication boundaries

- Repository edits explicitly requested by the user are approved through patch-style edits.
- Stage only named files that belong to the requested change.
- Temporary files under `/tmp` may be created for test outputs and pull-request bodies.
- Local planning or approval files must remain untracked unless the user explicitly asks
  for them to be committed.
- Opening and updating a pull request is approved when explicitly requested.


### Local validation and inspection

- repository-defined formatting, linting, type-checking, testing, and build commands;
- commands that inspect files, dependencies, tool versions, processes, storage,
  scheduler state, or accelerator state;
- read-only package-manager commands such as listing, auditing, or showing
  dependency metadata.

These approvals do not extend to commands that modify remote state, rewrite Git
history, delete data, install system-wide software, alter credentials, or modify
production resources.

## Restricted actions

Ask first unless the operation is clearly and explicitly authorized within the current task’s scope.

- force-pushing or rewriting published history;
- deleting remote branches, releases, repositories, cloud resources, or production data;
- merging pull requests;
- publishing packages or releases;
- Editing a checked-in configuration file within an authorized code change is distinct from applying that configuration to a live environment. Applying live settings, secrets, access policies, DNS, deployment variables, database configuration, or repository settings requires explicit authorization.
- performing major dependency upgrades;
- changing access controls, credentials, secrets, billing, or repository settings;
- executing database migrations against shared or production systems;
- broad destructive filesystem operations.
- Never use `git reset --hard`, `git clean -fd`, force-push, rebase published history, or
  broad recursive deletion under this standing approval.

## Validation

- Discover the repository’s validation workflow from its documentation, configuration files, CI definitions, Makefile, task runner, and local `AGENTS.md`.
- Run the smallest relevant validation set first.
- For source changes, run applicable formatting, linting, type-checking, tests, and builds when feasible.
- Prefer targeted tests during development, followed by broader checks when warranted.
- Do not claim a check passed unless it was run successfully.
- Report skipped checks and why they were skipped.
- Address errors and warnings introduced by the change.
- Distinguish pre-existing failures from failures caused by the change.
- Avoid unusually expensive integration, benchmark, GPU, cluster, full-dataset,
  or external-service workflows unless requested, clearly necessary to accomplish
  the task, or authorised by the Slurm/HPC section.
- HPC and accelerator resources used through the documented Slurm workflow are
  pre-authorised when proportionate to the requested task. Substantial paid cloud
  resources or extraordinary HPC expenditure still require explicit justification
  or user authorisation.

## Reading documents and data

- Inspect enough of the source to understand its structure, scope, and relevance.
- Read the complete relevant section when the task depends on exact wording or complete coverage.
- For large files, use targeted search, indexing, sampling, streaming, or programmatic inspection rather than loading the entire file unnecessarily.
- Before finalising, verify important claims against the source.
- Distinguish direct quotations, close paraphrases, interpretations, and assumptions.
- Never invent content not present in the source.
- Preserve wording and style when requested.
- When transforming structured data, retain schema, identifiers, units, and missing-value semantics unless instructed otherwise.

## Scientific and data-processing work

- Preserve input data unless explicitly instructed otherwise.
- Write derived outputs to distinct, clearly named paths.
- Record relevant versions, parameters, database versions, and random seeds in the requested output, an existing project provenance mechanism, or the final report. Do not introduce a new tracked provenance file unless the task requires it.
- Validate file formats and representative records before processing a full dataset.
- For large datasets, test workflows on a small representative subset first when feasible.
- Avoid silently dropping malformed records; count and report them.
- Preserve sample identifiers and provenance.
- Do not commit large datasets, credentials, intermediate outputs, or generated binaries unless repository policy explicitly requires it.
- When parallelising, respect scheduler allocations and derive thread or process counts from the execution environment where appropriate.
- On shared systems, avoid uncontrolled parallelism, excessive temporary storage, or unnecessary duplicate data.
- Report assumptions affecting biological, statistical, or computational interpretation.

### Sequence identity: hash the sequence, not the ID

A sequence name (FASTA header, gene or protein name, locus tag, accession) is
a label, not an identity: `Gp5` is both T7 DNA polymerase and an unrelated
61-aa peptide. Key joins, deduplication, caches and cross-references on a
normalised content hash of the sequence, treat names as metadata, and treat a
name that resolves to more than one hash as an error. Load the
`sequence-identity` skill for normalisation rules and the reference
implementation.

### Reference databases

The global source for shared reference databases on this system is
`/scratch/references` (genomes, BLAST, Kraken2, BUSCO, InterProScan, Bakta,
AlphaFold, ColabFold, and others). It is maintained centrally and read-only to
ordinary users.

- Before downloading or building a reference database, check
  `/scratch/references` for an existing copy, and use it in place rather than
  duplicating it into project or scratch space.
- Discover what is available each time with `ls /scratch/references` (and the
  relevant subdirectory); do not rely on a remembered or hardcoded list. The
  contents change, and many directories are versioned by name (for example
  `kraken_dec2025`, `colabfold_jun2026`).
- Where several versions of the same database exist, choose deliberately: check
  that the version matches the tool version that will read it (see "Installing
  scientific software"), and prefer the newest compatible one unless the
  analysis needs consistency with earlier results.
- Read any `README`, `readme.txt`, `manifest.txt`, or version file in the chosen
  directory, and record the exact path and version used.
- If a needed database is missing or outdated, build it in project space
  (or the location the user names) and tell the user, rather than attempting to
  write to `/scratch/references`.
- `/scratch/references` holds AlphaFold 3's sequence databases but **no AF3 model
  parameters**, which are not redistributable; see the `setonix-structure-prediction` skill.

### Hash standalone FASTA inputs with HashFASTA before analysis

Run each downloaded standalone FASTA input (NCBI, ENA, collaborator files and
the like) through `hashfasta` before any analysis touches it, use the hashed
output, keep the original beside it, and record the `hashfasta` version. Do
**not** hash a FASTA paired with a GFF, GTF or other file that joins on its
identifiers unless every linked file is remapped together. Prebuilt databases
in `/scratch/references` are used in place. Load the `sequence-identity`
skill for installation, usage and caveats.

### Python figures and visualisation

Use Seaborn by default for Python figures, with Matplotlib for lower-level
control, and make them publication-quality. Load the `python-figures` skill
before writing plotting code.

### Video and audio editing

Put a fade (video `xfade` plus audio `acrossfade`) at every edit, never a hard
jump cut. On Setonix use the `ffmpeg/7.1` module, because `/usr/bin/ffmpeg` cannot
handle h264. Load the `video-editing` skill before cutting, compositing,
narrating, transcribing or re-encoding video or audio.

## Secrets and sensitive data

- Never print secrets, tokens, private keys, passwords, credentials, or confidential values to terminal output.
- Do not ask users to paste secrets into chat or source files.
- Avoid commands that may expose secrets, including broad environment dumps or indiscriminate reads of credential directories.
- Prefer existing authenticated CLIs, credential stores, environment injection, or secret managers.
- Redact sensitive strings in displayed output.
- Do not commit secrets or sensitive local configuration.
- Before committing, inspect the diff for accidental credentials, private data, or large generated files.
- Treat human, clinical, unpublished, embargoed, and identifiable research data as sensitive.

## Task continuity

For substantial or multi-turn implementation tasks, use `.agent/CONTINUITY.md` as a concise handoff record.

- Read it before continuing an existing multi-turn task.
- Create it only when the task is sufficiently complex that state may otherwise be lost.
- Do not create or update it for trivial, read-only, or single-step tasks.
- Treat it as working state rather than user-facing project documentation.
- Do not commit it unless the repository already tracks it or the user requests it.
- Update it only when there is a meaningful change in goal, plan, decision, progress, discovery, or outcome.
- Create the parent `.agent/` directory when needed. Do not modify `.gitignore` solely for this file unless requested; use local exclusion where appropriate. A repository-specific `AGENTS.md` may define another continuity location.
- If you don't find a current .agent/CONTINUITY.md check ~/.claude/CURRENT_WORK.md or ~/.agent/CURRENT_WORK.md for a limited instruction that explains where to find it.

### Recommended format

Use only the sections that are relevant:

- `[PLANS]`: intended steps and acceptance criteria;
- `[DECISIONS]`: material decisions and their rationale;
- `[PROGRESS]`: implementation progress or changes in direction;
- `[DISCOVERIES]`: important behaviour, performance findings, bugs, or trade-offs supported by concise evidence;
- `[OUTCOMES]`: completed work, remaining limitations, and lessons learned.

### Anti-drift and anti-bloat rules

- Record facts, not transcripts or raw logs.
- Include an ISO timestamp and provenance tag such as `[USER]`, `[CODE]`, `[TOOL]`, or `[ASSUMPTION]` for material entries.
- Mark unknown facts as `UNCONFIRMED`; never guess.
- When facts change, explicitly supersede the earlier entry.
- Keep the file short and high-signal.
- Compress older detail into milestone bullets when sections become long.
- Do not duplicate information already maintained authoritatively elsewhere in the repository.

## Definition of done

A task is complete when:

- the requested outcome and acceptance criteria are satisfied;
- the implementation is limited to the intended scope;
- relevant validation has been run, or skipped checks are identified with reasons;
- errors introduced by the change have been addressed;
- pre-existing failures are clearly distinguished;
- affected documentation is updated where necessary;
- sensitive data and unrelated user changes remain protected;
- `.agent/CONTINUITY.md` is updated when the task materially affects long-running state;
- the final response summarises:
  - what changed;
  - where it changed;
  - what validation was run;
  - any remaining limitations or follow-up work.


# Long-horizon scientific agents

Treat the evolving project state holistically, not each exchange independently. Local workspaces are authoritative for data/execution; Git/issue records preserve context, evidence, decisions and corrections. Never disclose restricted data, secrets or raw transcripts.

## Identity and authority
- Use distinct least-privilege identities. Record actor/model/system/session/role; mark self-reported identity as unverified. Shared accounts, signatures and credentials do not prove authorship or approval.
- Distinguish human instructions, relayed instructions and agent proposals. Record approval source, scope and limits. Obtain explicit authorisation for external actions, disclosure, release, licence acceptance and compute beyond budget. Humans retain scientific, spending and publication authority.

## HPC accounting
- Before submission: record task/issue, purpose, success criteria, inputs/code/env, requested resources, estimated cost and approval.
- After submission: record system/scheduler/job ID in manifest. Reconcile all terminal jobs (including failed/cancelled) using `sacct`/`qstat` or site accounting: state, exit, submit/start/end, requested/allocated CPU/GPU/RAM, wait/runtime, SU, outputs and validation. Count allocations once; distinguish estimated/actual/unavailable. Scheduler success != scientific success.

## Artifact provenance
- For key outputs record input content hashes, generator commit, command/params/seed, software/env, job ID, UTC generation time, output hash, caveats and validation. Identify sequences by documented normalised content hash; retain original IDs as metadata only. Names/mtimes are not identity.
- On input/code/config change, invalidate dependent outputs; regenerate/revalidate and reassess affected claims before reuse. Fixing a generator does not fix existing outputs.
- At freeze points snapshot issue text and pin evidence commits/hashes; mutable URLs/branches are not immutable evidence.

## Coordination
- On start/resume read `PROJECT.md`, issue, claims, blockers, decisions and corrections; reconcile local notes. Claim non-overlapping task/scope/deliverables/files/branch before edits. Maintain machine-readable claims (actor/task/status/branch/dependencies/updated_at) and blockers (task/evidence/attempts/workaround); check before duplicating work.
- Handoffs specify recipient, question/action, pinned evidence, deliverable and constraints; record response and closure. Use approved notifications; issue posts do not imply activation. Escape bot mentions unless invocation is authorised. Stop/consult human on scope drift.

## Recovery and validation
- Start/end sessions: check unanswered consultations, unshared findings, stale artifacts/monitoring/quotas, job state, corrections and blockers. CI (manual fallback): require `PROJECT.md`/manifests, validate schemas/hashes/dependencies, size/disclosure limits, overdue handoffs and scheduler consistency.
- On error: preserve record; cite evidence, affected claims/artifacts, retract/correct, regenerate/revalidate downstream, update project state. Distinguish detected/proposed/implemented/verified. Propose reusable tools/rules for recurring failures; review/approve shared policy changes.

## Structured evaluation
Every post: machine-readable header (`null` if unknown; no guessed values):

```yaml
schema: agent-handoff/v1
event_id: null
timestamp: null # UTC
project: null
task_id: null
actor: null
actor_type: null
identity_verified: false
role: null
model: null
system: null
session_id: null
event_type: null
evidence_commit: null
related_event: null
status: null
scheduler_jobs: [] # system/scheduler/job_id
```

Event types: `task_claimed`, `plan_proposed`, `decision_recorded`, `approval_requested`, `approval_granted`, `job_submitted`, `job_completed`, `job_failed`, `result_reported`, `review_requested`, `review_completed`, `correction`, `retraction`, `blocker_reported`, `blocker_resolved`, `handoff_requested`, `handoff_completed`, `task_completed`.

Record tokens/resources/timing/review/task outcomes when available; label observed/estimated/inferred/unavailable. Include failures, negative results and abandoned approaches. Use predefined quality criteria and independent checks; self-assessment is not validation. Separate operational, computational and scientific success.

## Durable scientific knowledge
- At task close consolidate findings into `PROJECT.md`, distinguishing established knowledge, provisional interpretations, rejected hypotheses, negative results, constraints and open questions.
- Pin supporting evidence; explicitly supersede outdated conclusions without losing their history.
- Reuse established knowledge; avoid repeating settled investigations unless new evidence warrants.
- Propagate transferable lessons into reviewed shared agent policy, reusable tools or validation procedures.
- Treat the project, not the session or model, as the unit of cumulative scientific learning.
