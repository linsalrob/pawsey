---
name: setonix-conda-envs
description: "Where conda/pip environments live on Setonix (/software/projects vs /scratch), their inode cost, how to free inodes, and when an agent may delete an environment. Use before creating, rebuilding, moving or deleting a conda/mamba/pip environment on Setonix, or when inodes run short."
---

# Conda environments on Setonix

Part of the shared Pawsey agent guidance (`agents/AGENTS.md` in linsalrob/pawsey); loaded on demand to keep startup context small.

## Conda environments on Setonix

A single conda or pip environment is typically 10k–60k files, so environments
are the largest consumer of inodes. Both places to keep them are tight:

- **`/software/projects/$PAWSEY_PROJECT`** holds a few **permanent**
  environments, the ones in regular use. It is close to full and has a
  *smaller* inode quota than `/scratch`, so do not move environments there to
  relieve `/scratch`, and do not add new environments there casually.
- **`/scratch/$PAWSEY_PROJECT/$USER`** (e.g. `software/envs/`,
  `software/miniconda3/`) holds **temporary** environments. Treat them as
  disposable: build one when a task needs it, delete it when the task is done
  or inodes run short, and rebuild it from its recipe later. Keep the recipe
  (an `environment.yml`, install script, or the exact `mamba create` command)
  in the relevant repository so a rebuild is cheap. Scratch is also purged
  after 21 days.

When inodes run short (see "Inodes, not bytes, run out first" in the
`setonix-large-campaigns` skill), the
cheapest wins are usually package caches (`conda clean --all -y`, stale
`pkgs` directories no longer listed in `pkgs_dirs`, pip caches), leftover
`*.purged-*` / `*.purge-broken-*` / `*.incomplete-*` environment copies, and
unused pip install trees. Files in a conda package cache that are hardlinked
into a live environment (`find <dir> -type f -links +1`) do not free inodes
when deleted, so count only the unlinked ones.

Agents are **approved to delete a conda environment in
`/scratch/$PAWSEY_PROJECT/$USER` once they have built and checked a
working replacement for it** (e.g. a rebuilt or upgraded version of the same
environment). Do not delete one there that has no replacement without asking.
