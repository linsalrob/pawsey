#!/bin/bash
# Chat with the pinned GGUF interactively (llama-cli) on one MI250X GCD.
# Interactive counterpart of serve.slurm: same build, model and matched settings,
# but a terminal conversation instead of an HTTP server. Run it from the repo
# root on a login node; it asks Slurm for the allocation itself:
#
#   bash llm/llama.cpp/interactive.sh                # chat (thinking on: Qwen3 default)
#   LLM_REASONING=off bash llm/llama.cpp/interactive.sh
#   LLM_SYSTEM="You are terse." LLM_CTX=16384 bash llm/llama.cpp/interactive.sh
#   LLM_TIME=01:00:00 LLM_PARTITION=gpu bash llm/llama.cpp/interactive.sh
#   bash llm/llama.cpp/interactive.sh -- --temp 0.6  # extra llama-cli arguments
#
# In the chat: type a message and press Enter; /exit or Ctrl-D quits (releases
# the GPU); Ctrl-C interrupts a reply. Set LLM_ROOT if your installs are not
# under the versions.env default, e.g. LLM_ROOT=/scratch/$PAWSEY_PROJECT/$USER/llama.
set -euo pipefail
HERE=${LLM_DIR:-$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)}
export LLM_DIR=$HERE
[[ ${1:-} == -- ]] && shift

if [[ -z ${SLURM_JOB_ID:-} ]]; then
    # Login node: get one GPU pack (1 GCD + its 8-core chiplet) and re-enter.
    exec salloc --job-name=llm-llamacpp-chat \
        --partition="${LLM_PARTITION:-gpu-dev}" \
        --account="${LLM_ACCOUNT:-${PAWSEY_PROJECT:?Set PAWSEY_PROJECT}-gpu}" \
        --nodes=1 --ntasks=1 --gres=gpu:1 --time="${LLM_TIME:-00:30:00}" \
        bash "${BASH_SOURCE[0]}" "$@"
fi

# shellcheck source=../versions.env
source "$HERE/versions.env"
cli=$LLAMA_PREFIX/bin/llama-cli
[[ -x $cli ]] || { echo "Missing $cli; run llm/llama.cpp/build.slurm (or set LLM_ROOT)" >&2; exit 1; }
[[ -r $MODEL_GGUF ]] || { echo "Missing $MODEL_GGUF; run llm/fetch_model.slurm (or set LLM_ROOT)" >&2; exit 1; }
echo "job=$SLURM_JOB_ID model=$MODEL_GGUF ctx=$LLM_CTX llama.cpp=$LLAMA_REF"

# Same matched settings as serve.slurm. Load ROCm and compute physical cores
# on the compute node (salloc re-enters this script on the login node).
args=(--model "$MODEL_GGUF" --n-gpu-layers 999 --ctx-size "$LLM_CTX" --flash-attn on
      --batch-size 512 --ubatch-size 512 --jinja --reasoning "${LLM_REASONING:-auto}")
[[ -n ${LLM_SYSTEM:-} ]] && args+=(--system-prompt "$LLM_SYSTEM")

srun --ntasks=1 --gpus-per-task=1 --pty bash -c '
    set -euo pipefail
    rocm=$1 cli=$2; shift 2
    module load "$rocm"
    tpc=$(lscpu | awk -F: "/Thread\\(s\\) per core/ {gsub(/ /, \"\", \$2); print \$2}")
    exec "$cli" --threads "${LLM_THREADS:-$(( $(nproc) / ${tpc:-1} ))}" "$@"' \
    _ "$LLAMA_ROCM_MODULE" "$cli" "${args[@]}" "$@"
