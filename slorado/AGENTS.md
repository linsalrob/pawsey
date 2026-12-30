# AGENTS.md — Nanopore basecalling with slorado on Setonix

Operating notes for an agent installing or running Oxford Nanopore basecalling on Pawsey Setonix's AMD Instinct MI250X GPUs using `slorado`, `blue-crab`, and `slow5tools`. `README.md` in this directory has the human overview and legacy script templates; this file records what the scripts do not tell you and the Setonix gotchas that otherwise waste hours.

The nearest repository or subdirectory `AGENTS.md` and any explicit user instruction take precedence over this file.

## Why slorado on Setonix

Setonix GPUs are AMD Instinct MI250X (ROCm, 4 GPUs = 8 GCDs per node, 64 GB HBM2e per GCD). ONT's `dorado` basecaller does not support AMD ROCm GPUs, so GPU basecalling on Setonix uses [`slorado`](https://github.com/BonsonW/slorado) (built on `libtorch` + ROCm + S/BLOW5). Note that CPU-only `dorado demux` *does* run on Setonix CPU nodes if you need ONT demultiplexing later.

## Before you run anything

**Verify the binaries and models actually exist.** `/scratch` purges files 21 days after their last modification/access time, leaving behind empty directory skeletons (`bin/`, `models/`, `lib/`). Check executables and models explicitly before queueing work:

```bash
ROOT="/scratch/${PAWSEY_PROJECT}/${USER}/slorado"
for f in \
  slorado-v0.7.0/bin/slorado \
  slorado-v0.7.0/models/dna_r10.4.1_e8.2_400bps_sup@v5.0.0 \
  slow5tools-v1.5.0/slow5tools \
  blue-crab-0.6.0-venv/bin/blue-crab; do
  [ -e "$ROOT/$f" ] && echo "OK      $f" || echo "MISSING $f"
done
```

**Install on the `copy` partition and pass `tar --touch`.** Compute nodes lack internet access; `copy` nodes have fast internet and 64 cores. Crucially, the upstream `slorado` and `slow5tools` release tarballs carry archive timestamps that are already >21 days old — extracting without `tar --touch` causes `/scratch`'s next purge sweep to wipe the fresh install immediately.

```bash
# Run on partition=copy (module load python/3.11.6; system /usr/bin/python3 is 3.6.15!)
ROOT="/scratch/${PAWSEY_PROJECT}/${USER}/slorado"
mkdir -p "$ROOT" && cd "$ROOT"

# 1. slorado v0.7.0 ROCm binaries + bundled models (~3.6 GB tarball, ~15 GB / 11.8k files extracted)
curl -fLO "https://cdn.bioinf.science/slorado/slorado-v0.7.0-x86_64-rocm-linux-binaries.tar.xz"
tar --touch -I "xz -T${SLURM_CPUS_PER_TASK:-8}" -xf slorado-v0.7.0-x86_64-rocm-linux-binaries.tar.xz
rm -f slorado-v0.7.0-x86_64-rocm-linux-binaries.tar.xz

# 2. slow5tools v1.5.0 (~2.5 MB tarball, 5 files)
curl -fLO "https://github.com/hasindu2008/slow5tools/releases/download/v1.5.0/slow5tools-v1.5.0-x86_64-linux-binaries.tar.gz"
tar --touch -xzf slow5tools-v1.5.0-x86_64-linux-binaries.tar.gz
rm -f slow5tools-v1.5.0-x86_64-linux-binaries.tar.gz

# 3. blue-crab 0.6.0 in a Python 3.11 venv (~339 MB / 5.4k files; --no-cache-dir saves inodes)
module load python/3.11.6
python3 -m venv blue-crab-0.6.0-venv
source blue-crab-0.6.0-venv/bin/activate
python3 -m pip install --no-cache-dir --upgrade pip
python3 -m pip install --no-cache-dir blue-crab==0.6.0
```

Check upstream releases (`gh api repos/BonsonW/slorado/releases/latest`) before installing if newer models or fixes are needed. As of `v0.7.0` (2026-10-28), bundled models are:

- DNA R10.4.1 E8.2 400 bps (5 kHz): `dna_r10.4.1_e8.2_400bps_{fast,hac,sup}@v5.0.0`
- DNA methylation (experimental, `--mod 5mCG_5hmCG@v3`): `dna_r10.4.1_e8.2_400bps_{hac,sup}@v5.0.0_5mCG_5hmCG@v3`
- RNA004: `rna004_130bps_{fast,hac,sup}@v5.1.0`, `rna004_sup@v6.0.0`, `rna004_sup@v6.0.0_m6A_DRACH@v1`

Confirm the input run's chemistry (`FLO-PRO114M` / `FLO-MIN114`, `sample_rate: 5000`, `400bps`) from `final_summary_*.txt` and `report_*.json` before choosing a model.

## Legacy script traps in this directory

Do **not** copy the older `*.slurm` templates in this directory verbatim onto Setonix without fixing these known issues:

- **Slurm 25.11.7+ GPU pack mismatch (`slorado*.slurm`):** requesting `#SBATCH --gres=gpu:8` with `#SBATCH --ntasks=1` allocates only one 8-core CPU chiplet (~29 GB RAM) instead of all 8 chiplets, causing `-t 64` or `srun -c 64` to fail or severely oversubscribe 8 cores. Always set `--ntasks` equal to the number of GPUs (`--gres=gpu:1 --ntasks=1` for 1 GCD, or `--gres=gpu:8 --ntasks=8 --exclusive` for a whole node), and never pass `--cpus-per-task` to `sbatch` on Setonix GPU allocations.
- **Missing `/usr/bin/time` (`slorado_array.slurm`):** Setonix has no `/usr/bin/time` on login or compute nodes; calling it exits 127 immediately. Time with bash `$SECONDS` and read peak memory from `sacct -j <id> --format=JobID,MaxRSS,Elapsed`.
- **Unsorted `find` in array indexing (`slorado*_array.slurm`):** `INPUTS=($(find ... -name "*.blow5"))` without `| sort` can return different orders across array tasks on Lustre, duplicating some files and skipping others. Always build a deterministic sorted manifest file before submitting arrays.
- **`blue_crab.slurm` inefficiency:** uses `--cpus-per-task=1 --mem=128GB --compress zlib` and assumes a flat `pod5/` directory. Use `-c zstd -s svb-zd` instead (1:1 size with POD5 and much faster to read in `slorado`), and size threads and memory properly (see below).
- **`dorado.slurm` typo:** references `$PAWSEY_ACCOUNT` instead of `$PAWSEY_PROJECT`.
- **`SBATCH_EXPORT=NONE` is site-wide:** pass required variables explicitly (`--export=NONE,PAWSEY_PROJECT=${PAWSEY_PROJECT},...`).

## Stage 1: POD5 (or FAST5) → BLOW5 conversion

`slorado` reads S/BLOW5 only. Convert POD5 with `blue-crab p2s` (or legacy FAST5 with `slow5tools f2s` + ONT VBZ HDF5 plugin).

### Rules for `blue-crab p2s`

- **Check input completeness first.** Compare the on-disk `.pod5` count against `pod5_files_in_final_dest` in `final_summary_*.txt` and check for active transfer temp files (`.*.pod5.*`). Never start converting a run mid-rsync.
- **Check `pod5/` vs `pod5_pass/` + `pod5_fail/`.** Live-basecalled runs may split POD5s into `pod5_pass/` and `pod5_fail/` barcode subdirectories with thousands of small files (1–200 MB). Include **both** `pod5_pass` and `pod5_fail` when re-basecalling with a better model (e.g. `hac` → `sup` rescues reads that previously failed Q-score filtering), and bin-pack small POD5 files into uniform ~5–6 GB BLOW5 shards using `blue-crab p2s -o shard_NNNN.blow5 <pod5_files...>` (provided all files in a shard share the same run/read group; `blue-crab` currently writes 1 read group per BLOW5 header).
- **Use `-c zstd -s svb-zd`.** Measured on a 5.94 GB R10.4.1 POD5 (553,363 reads): produces a 5.97 GB BLOW5 (1.004× POD5 size) in ~8.1 min with `-p 1 -t 8`.
- **Size `-p` and `-t` explicitly.** `blue-crab p2s` defaults to `-p 4 -t 8` (32 threads). For single-output `-o` calls, pass `-p 1 -t <threads>`.
- **Budget ~32–48 GB RAM per concurrent `blue-crab p2s` process.** Measured `MaxRSS` on a 5.94 GB POD5 file was **14.9 GiB** for 1 worker (`-p 1 -t 8`), and **62.1–64.0 GiB** for 2 concurrent `-p 1 -t 16` workers on 5.8–6.4 GB files (nearly hitting a 64 GB limit). On Setonix `work`, request `--cpus-per-task=32 --mem=96G` for 2 concurrent `-p 1 -t 16` workers so 7–9 GB POD5 files have comfortable headroom and still backfill onto `mix-` nodes.
- **Temp-file suffix trap:** `blue-crab p2s -o` rejects filenames that do not end in `.blow5` or `.slow5`. For atomic writes, write to `.tmp_<name>.blow5` and `mv` to `<name>.blow5` on success.
- **Run `slow5tools stats` immediately after every conversion** (~2.6 s, 2 MB RAM per ~6 GB file) and record `shard_name`, `blow5_bytes`, and `number of records` in a compact per-task TSV manifest (do not create thousands of tiny per-file stats files on `/scratch`).

## Stage 2: GPU basecalling with `slorado`

### Allocation and launch

- **Account:** always `--account=${PAWSEY_PROJECT}-gpu`.
- **Partitions on Setonix** (note Setonix rejects multi-partition requests when an association specifies partitions — target one partition per job):
  - `gpu-dev`: up to 4 h, max 2 nodes, `MaxJobs=1` per user. Best for pilots, benchmarks, and quick bursts.
  - `gpu`: up to 24 h, `MaxJobs=64` per user. Best for production arrays or 1-GPU / 8-GPU workers.
  - `gpu-highmem`: up to 48 h, `MaxJobs=8` per user. Useful for long whole-node worker waves.
- **1 GCD per `slorado` process vs whole-node multi-GPU:**
  - Single-GCD job: `#SBATCH --nodes=1 --gres=gpu:1 --ntasks=1` → 1 MI250X GCD (64 GB HBM2e), its directly connected 8-core chiplet, ~29 GB RAM. Run with `-t 8 -x cuda:all`.
  - Whole-node job: `#SBATCH --nodes=1 --gres=gpu:8 --ntasks=8 --exclusive` → launch **8 independent 1-GCD workers in parallel** (one per GCD, `-t 8`), each pinned to its own GCD and 8-core chiplet, pulling shards from a shared `flock`-protected queue. This avoids multi-GPU scaling overhead, warms shared libraries once per node (`find "$SLORADO_DIR/lib" -name '*.so*' -size +10M -print0 | xargs -0 cat > /dev/null`), and makes every worker idempotent and resumable across `gpu`, `gpu-highmem`, and `gpu-dev`.
- **Isolate `TMPDIR` per job (or per worker):** MIOpen writes compiled kernel caches under `/tmp` and can fail with `MIOpen(HIP): Error [FlushUnsafe] File is unwritable` on shared nodes. Always create and export a per-job (or per-GCD) `TMPDIR`, e.g. `export TMPDIR="/tmp/slorado_${SLURM_JOB_ID}_${GCD}"`, and clean it up on `EXIT`.
- **Device flag:** `slorado` uses PyTorch/HIP's CUDA-compat naming, so pass `-x cuda:all` (when 1 GCD is visible via `ROCR_VISIBLE_DEVICES`) or `-x cuda:0`.
- **Batch size (`-C`) and `v0.7.0` flags:**
  - `slorado >= v0.6.0` auto-selects `-K` and `-C` by default (`auto GPU batch size: 1024`, `chunk size: 12288`, `overlap: 600` for `dna_r10.4.1_e8.2_400bps_sup@v5.0.0` on a 64 GB MI250X GCD). If you hit GPU OOM, fall back to explicit `-C` (safe values: `2000` for `fast`, `500` for `hac`, `100–200` for `sup`).
  - **Use `--flash=yes --async=yes` for `sup@v5.0.0` (transformer) on Setonix MI250X.** Verified 1.81× faster with lower host RAM and 0 read-ID differences (see benchmarks below). Note `--async=yes` outputs reads unordered, which is fine for FASTQ workflows.
- **Atomic output + compression:** write to `.tmp_<shard>.fastq`, verify read count, compress to `<shard>.fastq.gz` (`gzip` or `pigz`), and atomically move into place. Concatenating valid `.fastq.gz` files with `cat` produces a valid multi-member `.fastq.gz` (RFC 1952) without recompression.

### Measured Setonix MI250X benchmarks (`slorado v0.7.0`, 2026-12-29)

Measured on Setonix AMD Instinct MI250X (`gfx90a`, 64 GB HBM2e, 1 GCD + 8 CPU cores, `-t 8 -x cuda:all`, auto `-C 1024`) with `dna_r10.4.1_e8.2_400bps_sup@v5.0.0` on R10.4.1 E8.2 5 kHz PromethION data (`zstd+svb-zd` BLOW5):

1. **Flag A/B test on 12,288 reads (10.38 Mbp, job `55958400`):**

| Flags | Walltime | Speedup | Host `MaxRSS` | Reads out | Mean Phred | Read-ID diff vs default |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| default (`--flash=no --async=no`) | 139 s | 1.00× | 3.48 GiB | 12,288 / 12,288 | 34.777 | — |
| `--flash=no --async=yes` | 85 s | 1.64× | 2.16 GiB | 12,288 / 12,288 | 34.777 | 0 |
| `--flash=yes --async=yes` | **77 s** | **1.81×** | **2.16 GiB** | **12,288 / 12,288** | **34.979** | **0** |

2. **Full-shard throughput on 1 MI250X GCD (`--flash=yes --async=yes`, job `55958400.3`):**
   - Input: 5.97 GB BLOW5 (`553,363` reads) → Output: `553,363 / 553,363` reads (100.00%), `501.49 Mbp` (1.03 GB uncompressed FASTQ).
   - Walltime: **43m 57s (`2,637 s`)** → **190.2 kb/s (~0.685 Gbp/GCD-hr, ~5.48 Gbp per 8-GCD node-hour)**, host `MaxRSS = 3.42 GiB`.
   - For comparison, default mode (`--flash=no --async=no`) on ~5.53 GB shards (`~475 Mbp` each, jobs `55958775_1..4`) took ~38 min/shard (~1.5 shards/GCD-hr) plus ~14 s for `pigz -p 8` compression.

## Stage 3: Verification, merging, and cleanup

**Exit 0 is not success.** `slorado` has previously skipped whole files or dropped a small fraction of reads silently.

1. **Per-shard check:** compare FASTQ read count (`lines / 4`) against `slow5tools stats` `number of records`. A small drop (typically <0.5% for very short/unusable signals) can occur in `slorado`, but anything missing >2% (or 0 reads) must fail the shard and be diagnosed.
2. **Per-run reconciliation:** sum verified `blow5_reads` and `fastq_reads` across every shard in `shards.tsv` and compare against `final_summary_*.txt` / `throughput_*.csv`. Confirm 100% of shards are present and non-empty.
3. **Merging split runs (e.g. power-outage restarts):** before merging two runs into one sample FASTQ, verify they are distinct acquisition runs (`acquisition_run_id` / `protocol_run_id` in `final_summary_*.txt`) and check that there is no filename or read-ID overlap (do not accidentally concatenate a re-export that already contains the first run).
4. **Validate merged `.fastq.gz`:** run `gzip -t` on each final merged file, record total reads, bases, bytes, and `sha256sum`.
5. **Cleanup intermediate BLOW5s:** only delete a run's `blow5/` directory *after* the merged `.fastq.gz` passes `gzip -t` and read-count reconciliation. On multi-TB campaigns, freeing per-run `blow5/` prevents `/scratch` bloat and keeps inode usage well below the 1,000,000-file user limit.

## Provenance to record with every basecalling campaign

- `slorado`, `blue-crab`, `slow5tools`, and `python` versions and install paths.
- Exact model directory name (e.g. `dna_r10.4.1_e8.2_400bps_sup@v5.0.0`) and CLI flags (`-t`, `-C`, `--flash`, `--async`, `--mod`).
- Per-run input POD5 count/bytes, BLOW5 read count (`slow5tools stats`), output FASTQ read count, total bases, and drop percentage.
- Slurm job IDs, partitions, `AllocTRES`, walltime, and `MaxRSS` from `sacct`.
