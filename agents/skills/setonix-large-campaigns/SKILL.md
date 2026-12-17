---
name: setonix-large-campaigns
description: "Lessons for large Slurm campaigns on Setonix: billing follows the allocation (pack single-threaded tasks), Lustre /scratch slowdowns and page-cache warming, the 1,000,000-file inode quota, SBATCH_EXPORT=NONE in nested submissions, and the missing /usr/bin/time. Use before submitting a job array or campaign of more than a handful of jobs, before packing many processes into one allocation, when jobs stall on their first unit, or when writes fail with 'Disk quota exceeded'."
---

# Setonix large campaigns

Part of the shared Pawsey agent guidance (`agents/AGENTS.md` in linsalrob/pawsey); loaded on demand to keep startup context small.

## Setonix lessons from large array workloads

Learned the hard way on the LOGAN metagenome run (genome_entropy #102,
October 2026). Check `sacct --format=JobID,AllocTRES,ElapsedRaw` on the
first few jobs of any large campaign and confirm the billing is what you
expect before submitting the rest.

**CPU packing: billing follows the allocation, not the work.** A `work`
job with `--cpus-per-task=64` is allocated 128 hardware threads and billed
`billing=128` (128 SU per hour), the same as a whole node. Running 12
mostly single-threaded tools inside it billed ~10.7 SU per process-hour.
The 12 slots were busy throughout; the allocation was simply 10× bigger
than the work. For many independent single-threaded tasks (Prodigal,
Python parsers, per-sample scripts):

- pack as many concurrent tasks per allocation as memory allows. Measure
  peak RSS per task on a pilot (`sacct ... MaxRSS`) and size concurrency
  from the worst case, not the median;
- or request small allocations (a few cores, matching memory) and let the
  scheduler pack them. Do not request a half or whole node for 12 serial
  processes;
- deal list items to array elements round-robin, not in contiguous
  blocks. Input lists sorted by size otherwise put all the largest
  items in the same elements. Here 19 elements hit the 12 h limit, while
  each of their items took 30–40 min when run alone.

**Filesystem slowdowns: `/scratch` (Lustre) can degrade for hours.** Reads
fell to ~12–20 MB/s for about an hour. A Python/ROCm conda environment
on `/scratch` holds several GB of shared libraries (`libtorch*`,
`librccl`, MIOpen, …). Every process that imports it pages those in, so
32 encoder processes starting together on one GPU node read ~200 GB
between them. Every GPU stream started in that window stalled ~2.7 h on its
first work unit, then ran at full speed. Mitigations:

- before launching many processes on a node, warm the page cache once.
  The processes then share it:
  `find "$ENV/lib" -name '*.so*' -size +10M -print0 | xargs -0 cat > /dev/null`
- keep worker processes alive across work units (a persistent pool), so
  the environment loads once per node rather than once per unit;
- a process stuck in `cl_sync_io_wait` (see `ps -o wchan`, or
  `srun --jobid=<id> --overlap ps ...` on the node) is waiting on Lustre,
  not computing. Do not misread a slow first unit as a data-dependent
  slowdown until a control run on the same node rules this out.

**Inodes, not bytes, run out first on `/scratch`.** The per-user quota
is **1,000,000 files** (`lfs quota -u $USER /scratch`), even where the
byte quota is effectively unlimited. Two 25k-accession tranches with a few
files each (state JSON, a lock file, a log, work tables, chunk manifests)
reached it. Every write then failed with `Errno 122 Disk quota exceeded`:
outputs, uploads, orchestrators, even Slurm's own log files. Jobs died
within seconds with exit codes like `0:53`. Budget files per work unit
before scaling:

- check `lfs quota -u $USER /scratch` (the `files` column) before and
  during a campaign, and keep the planned file count well under the free
  inodes;
- use shared lock stripes (e.g. 256 lock files hashed by key) rather than
  one lock file per item;
- archive per-item logs into one tar.zst per array element. Pack small
  per-item outputs into per-chunk bundles rather than leaving one directory
  of small files per item.

**`SBATCH_EXPORT=NONE` is set site-wide.** A job submitted from inside
another job (an orchestrator, a pipeline driver) starts with a clean
environment, not the parent's. Pass anything the child needs
explicitly (`sbatch --export=NONE,VAR=value,...`). Otherwise a "test" run
under a non-default root silently acts on production defaults.

**Setonix has no `/usr/bin/time`** (neither login nor compute nodes). A job
script calling `/usr/bin/time -v cmd` fails at that line with exit 127
("No such file or directory"). Time a step with bash's
`time` keyword or `$SECONDS`, and get peak memory from
`sacct -j <id> --format=JobID,MaxRSS,Elapsed` after the job ends.
