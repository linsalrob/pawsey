#!/bin/bash
# Stage PDF attachments from a cloud reference library onto scratch, then
# extract their text. Runs on the copy partition, which is the site's workflow
# for data transfer; compute partitions must not be used for it.
#
#   LIB_REMOTE='GoogleDrive:Paperpile/All Papers' LIB_DIR=/scratch/.../paperpile \
#   LIB_LIST=$LIB_DIR/pilot.tsv \
#       sbatch --account="$PAWSEY_PROJECT" --export=ALL llm/rag/stage_library.slurm
#
# LIB_LIST is the TSV written by `library.py select` (key, year, store path).
# The source collection is only ever read: rclone copy never deletes, and the
# library's own files are left untouched.
#SBATCH --job-name=llm-rag-library
#SBATCH --partition=copy
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=8G
#SBATCH --time=12:00:00
#SBATCH --output=%x-%j.out
set -euo pipefail
: "${LIB_REMOTE:?Set LIB_REMOTE to the rclone path of the attachment store}"
: "${LIB_DIR:?Set LIB_DIR to the working directory on scratch}"
: "${LIB_LIST:?Set LIB_LIST to the TSV from library.py select}"
HERE=${LLM_DIR:-${SLURM_SUBMIT_DIR:-.}/llm}
module load rclone/1.68.1 cray-python

mkdir -p "$LIB_DIR/pdf"
cut -f3 "$LIB_LIST" > "$LIB_DIR/.files-from"
# --local-no-set-modtime: scratch copies need no round-trip to set timestamps.
# --transfers 8 keeps well inside Drive's per-user rate limits.
rclone copy "$LIB_REMOTE" "$LIB_DIR/pdf" --files-from "$LIB_DIR/.files-from" \
    --local-no-set-modtime --transfers 8 --checkers 8 --stats 60s --stats-one-line

staged=$(cut -f3 "$LIB_LIST" | while read -r f; do [[ -s $LIB_DIR/pdf/$f ]] && echo x; done | wc -l)
echo "staged $staged of $(wc -l < "$LIB_LIST") listed attachments"

python3 "$HERE/rag/library.py" extract --list "$LIB_LIST" --pdf-dir "$LIB_DIR/pdf" \
    --out "$LIB_DIR/extracted"
du -sh "$LIB_DIR/pdf" "$LIB_DIR/extracted"
