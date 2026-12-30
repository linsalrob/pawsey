# Agent instructions

Shared instructions for AI coding agents (Claude Code, Codex CLI, and Antigravity) on Pawsey
systems. They cover things like how to use Slurm, git safety rules and where
to find reference databases.

## What's here

| File | What it is |
|---|---|
| `AGENTS.md` | The main instructions every agent follows. Start here. |
| `AGENTS.claude.md` | Extra instructions for Claude Code only. |
| `AGENTS.codex.md` | Extra instructions for Codex CLI only. |
| `AGENTS.antigravity.md` | Extra instructions for Antigravity (`agy`) only. |
| `skills/` | Guidance loaded only when relevant: second opinions from ChatGPT, Claude or Antigravity (`ask-*`), and topic detail moved out of `AGENTS.md` (large Setonix campaigns, structure prediction, conda environments, Rust, installing scientific software, sequence identity and HashFASTA, Python figures, video editing, pull requests). |
| `build.sh` | Installs everything into your home directory. |

## Install

### Optional

I use a private repository for handoffs between agents. If you want to use it, create a
GitHub repository called `agent-handoffs` and set it to private.

```bash
gh repo create agent-handoffs --private --clone
```

Then add the following lines to your `~/.bashrc`:

```bash
export AGENT_GH_OWNER=your-github-name
export AGENT_HANDOFF_REPO=your-github-name/agent-handoffs
```

Once you have done this you can connect ChatGPT and Claude Code to share instructions and code snippets. The handoff feature is optional, but it can be useful for sharing context between agents, and having them argue over the best solution to a problem.

(Note: if AGENT_HANDOFF_REPO is not set, the handoff feature will be disabled.)

### If you are already on setonix, the Pawsey HPC

```bash
~edwa0468/GitHubs/pawsey/agents/build.sh
```

### If that doesn't work, or you are on a different system, try this:

```bash
git clone git@github.com:linsalrob/pawsey.git
pawsey/agents/build.sh
```

This puts the instructions where each agent reads them:
`~/.claude/CLAUDE.md`, `~/.codex/AGENTS.md`, and (split into `<24 KB`
`always_on` rule chunks) `~/.gemini/config/rules/pawsey-*.md`, plus each
agent's `skills/` directory (`~/.claude/skills/`, `~/.codex/skills/`,
`~/.gemini/config/skills/`). If you already have your own copies there, they
are saved as `<file>.bak.<date>` first.


## Keeping startup small

Every agent reads the whole of `AGENTS.md` at the start of every session, but
only the one-line description of each skill. Put guidance that matters only for
one kind of task (a tool, a model, a workflow) in a skill under `skills/`, and
leave a short pointer and any always-applicable rule in `AGENTS.md`.

## Updating

Edit the files here, not the installed copies. Then run `build.sh` again.
After the first run, `git pull` reinstalls automatically.

Files are copied, not linked, because `/scratch` is purged after 21 days.

# Using llama

We use **llama.cpp, not Ollama**. 

Start llama.cpp yourself in an interactive allocation.

### 1. Get a GPU allocation (never on the login node)
```bash
salloc -p gpu-dev --account=${PAWSEY_PROJECT}-gpu \
       --nodes=1 --ntasks=1 --gres=gpu:1 --time=00:30:00
```
If the dev queue isn't long enough, the regular `gpu` partition with a longer `--time` is an option.

### 2a. Chat in the terminal
```bash
srun --pty <LLAMA_BIN>/llama-cli \
     -m <MODEL_DIR>/Qwen3-32B-Q4_K_M.gguf \
     -ngl 99 -c 8192 --jinja
```
- `-ngl 99` puts every layer on the GCD. The model is about 20 GB, so it fits.
- `--jinja` uses the chat template stored in the GGUF.
- Recent llama-cli builds open in conversation mode by default. If yours shows a raw prompt, add `-cnv`.
- Qwen3 thinks by default. Put `/no_think` in a message to turn it off.
- Ctrl-C or `/exit` quits.

### 2b. Or run the server and talk to it over HTTP
For regular use, prefer [llm/llama.cpp/serve.slurm](../llm/llama.cpp/serve.slurm), which picks a free port, generates a mode-600 API key, and prints the exact tunnel command. To run `llama-server` manually inside an interactive allocation:
```bash
# salloc keeps your shell on the login node; open a shell on the compute node first:
srun --pty bash
KEYFILE=$(mktemp)   # mode 600; keeps the key off the llama-server command line
head -c 24 /dev/urandom | base64 > "$KEYFILE"
<LLAMA_BIN>/llama-server -m <MODEL> -ngl 99 -c 8192 --jinja \
     --host 127.0.0.1 --port 8080 --api-key-file "$KEYFILE" &
# wait for "server is listening", then on the same compute node:
curl -s http://127.0.0.1:8080/v1/chat/completions \
  -H "Authorization: Bearer $(cat "$KEYFILE")" \
  -H 'Content-Type: application/json' \
  -d '{"messages":[{"role":"user","content":"Hello"}],"max_tokens":256}'
```
The server is OpenAI-compatible, and it also serves a basic web UI on that port.
- **Thinking output:** b12807 defaults to `--reasoning-format deepseek`, so the model's thinking comes back in `reasoning_content`, separate from `content`.
- **Browser access from your laptop:** forward to `127.0.0.1:8080` by terminating an SSH tunnel on the compute node through the login node (`ssh -N -L 8080:127.0.0.1:8080 -J USER@setonix.pawsey.org.au USER@<nid>`). Check that this is allowed on the site first.
- **Binding and auth:** keep the server on `127.0.0.1` **and** require `--api-key-file` (other users on a shared GPU node can reach loopback ports). Don't bind it to `0.0.0.0` on a shared node.


## An interactive script

We created an [interactive script](../llm/llama.cpp/interactive.sh) that is a launcher rather than an sbatch script, because a batch job has no terminal to chat in. Run it from the repo root on a login node:

```
cd ~/GitHubs/pawsey
LLM_ROOT=/scratch/$PAWSEY_PROJECT/$USER/llama bash llm/llama.cpp/interactive.sh
```

_Note:_ The `LLM_ROOT` is needed so that the llm knows where the models are

