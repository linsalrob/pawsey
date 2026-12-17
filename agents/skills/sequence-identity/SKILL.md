---
name: sequence-identity
description: "Rules and tooling for identifying biological sequences by content hash instead of by name: normalisation before hashing, joins keyed by hash, and running downloaded FASTA through hashfasta (install, usage, header format, paired GFF/GTF caveats). Use before analysing downloaded FASTA, joining or deduplicating tables of sequences, or any lookup keyed by gene, protein or contig names."
---

# Sequence identity

Part of the shared Pawsey agent guidance (`agents/AGENTS.md` in linsalrob/pawsey); loaded on demand to keep startup context small.

## Sequence identity: hash the sequence, not the ID

A sequence ID (a FASTA header, gene or protein name, locus tag, even an
accession pasted beside a sequence) is a label, not an identity. The same name
routinely refers to different sequences: `Gp5` is both T7 DNA polymerase (704
aa) and an unrelated 61-aa peptide, two different Ung inhibitors are both called
`p56`, and a sequence labelled `MciZ_4U39` that was not MciZ went unnoticed for
a month because the name looked right. A join or lookup on such a name returns
the wrong molecule without any error.

- Wherever practical, identify a sequence by a hash of the sequence itself
  (`md5sum`, SHA-256 or similar) and use that as the key for joins,
  deduplication, caching and cross-referencing results. Treat names as
  metadata for humans.
- Normalise before hashing, and record how: at minimum uppercase and remove
  whitespace and line breaks. State whether a trailing stop (`*`) is dropped.
  Do not strip alignment gaps (`-`, `.`): a gapped string is an alignment row,
  not a sequence, so reject it instead of keying it. Keep ambiguity codes
  (`X`, `N`, …); dropping them merges distinct sequences.
- A truncation, construct or variant is a different sequence and should get a
  different hash. Do not collapse it onto the parent by name.
- When combining tables that are keyed by name, map each name to its sequence
  hash first. Treat a name that resolves to more than one hash as an error to
  resolve by hand before using the table. One hash with several names is
  ordinary aliasing and is harmless.
- Where a sequence is cited alongside an accession, check that the sequence
  actually matches that accession rather than trusting either.
- A reference implementation for proteins (`sq1_` + the first 16 hex digits of
  SHA-256, with registry build/check tooling) is
  `projects/phage_interactions/scripts/seqkey.py` in `linsalrob/agent-handoffs`
  (added in agent-handoffs#39).

## Hash standalone FASTA inputs with HashFASTA before analysis

FASTA identifiers are not unique: many phage proteins are called `gp5`, many
contigs `node_1`, and merging files from different sources produces name
collisions that silently corrupt downstream joins, lookups, and tables. To
prevent this, **hash standalone FASTA inputs before analysis**: run each
downloaded FASTA file through `hashfasta` before any analysis touches it, and
use the hashed output, not the original.

**If a FASTA is paired with a GFF, GTF, or other file that joins on its
identifiers, do not hash it alone.** Keep the pair unchanged unless every
linked file is remapped together and the mapping is preserved. Hashing only
the FASTA breaks the join: PADLOC, for example, aborts when protein IDs do not
match the GFF, and the original name kept in the header description is not a
join key.

- `hashfasta` is installed at
  `/software/projects/$PAWSEY_PROJECT/$USER/bin/hashfasta` (on `PATH` via the
  `~/software` symlink). If it is missing, get the
  current release from <https://github.com/linsalrob/HashFASTA/releases>
  (python-v0.2.1, 2026-11-05, at the time of writing; check for newer with
  `gh api repos/linsalrob/HashFASTA/releases/latest --jq .tag_name`). Each
  release has statically linked Linux binaries
  (`hashfasta-X.Y.Z-linux-x86_64.tar.gz`, checked against `SHA256SUMS`); the
  `hashfasta-rust`, `hashfasta-c` and `hashfasta-cpp` binaries in it behave
  identically. `pip install hashfasta` also works.
- Usage: `hashfasta INPUT [-o OUTPUT] [--threads N]`. `hashfasta x.fna.gz`
  writes `x.hash.fasta.gz` beside the input. Input may be plain, gzip, bzip2
  or xz; output is always gzip.
- Each record becomes `>sha256_<hash of the sequence> [<original definition
  line>]`, so the original name stays recoverable from the header. Keep the
  downloaded original alongside the hashed file; do not delete it.
- Identical sequences get identical identifiers, and duplicate records are
  kept. Deduplicate deliberately if a tool requires unique IDs; do not assume
  that two records with the same key came from the same source.
- Sequences are uppercased. Lowercase soft-masking (e.g. repeat-masked genomes)
  is lost, so run any step that depends on it on the original, and say so.
- Some tools limit identifier length (the key is 71 characters). If a tool
  rejects or truncates them, map to short IDs with an explicit, saved lookup
  table rather than reverting to the original names.
- This applies to sequences downloaded as analysis inputs (NCBI, ENA,
  collaborator files, and the like). It does not apply to prebuilt reference
  databases in `/scratch/references`, which are used in place.
- Record the `hashfasta` version (release tag) used in the final report.
