#!/usr/bin/env python3
"""Keyword search over a built index, without the embedding server.

  lexical.py --root DIR "iron acquisition siderophore airway" [-n 20] [--chars 600]
  lexical.py --root DIR --show passage_id [passage_id ...]

`rag.py search` needs a running embedding endpoint because it fuses dense and
sparse rankings. This is the sparse half alone: BM25 over the FTS5 table that
`build_index` already writes. It exists so a person (or a separate session) can
browse the corpus and hand-pick passages for a curated condition, on a login
node, while no GPU job is running.

It is deliberately not a retrieval mode for answering. Anything it selects is a
manual choice and should be recorded as one.
"""
import argparse
import json
import re
import sqlite3
import sys
from pathlib import Path

COLS = "n, id, pmcid, doi, year, title, section, text"


def connect(root):
    db = Path(root) / "index.sqlite"
    if not db.exists():
        sys.exit(f"no index at {db}")
    return sqlite3.connect(f"file:{db}?mode=ro", uri=True)


def search(con, query, n=20):
    terms = [t for t in re.findall(r"\w+", query.lower()) if len(t) > 2]
    if not terms:
        return []
    expr = " OR ".join(f'"{t}"' for t in terms)
    rows = con.execute(
        "select rowid, bm25(fts, 2.0, 1.0, 1.0) from fts where fts match ? "
        "order by bm25(fts, 2.0, 1.0, 1.0) limit ?", (expr, n)).fetchall()
    out = []
    for rowid, score in rows:
        r = con.execute(f"select {COLS} from passages where n = ?", (rowid,)).fetchone()
        out.append(dict(zip(COLS.split(", "), r), bm25=round(score, 3)))
    return out


def show(con, ids):
    out = []
    for pid in ids:
        r = con.execute(f"select {COLS} from passages where id = ?", (pid,)).fetchone()
        if r is None:
            print(f"no passage {pid}", file=sys.stderr)
            continue
        out.append(dict(zip(COLS.split(", "), r)))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("query", nargs="*")
    ap.add_argument("--root", required=True)
    ap.add_argument("-n", type=int, default=20)
    ap.add_argument("--chars", type=int, default=600, help="0 for the whole passage")
    ap.add_argument("--show", nargs="+", metavar="ID", help="print these passage ids in full")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    con = connect(a.root)
    if a.show:
        rows, a.chars = show(con, a.show), 0
    elif a.query:
        rows = search(con, " ".join(a.query), a.n)
    else:
        ap.error("give a query or --show")

    if a.json:
        for r in rows:
            print(json.dumps(r, ensure_ascii=False))
        return
    for r in rows:
        head = f"{r['id']}  {r.get('pmcid') or ''}  {r.get('year') or '?'}"
        if "bm25" in r:
            head += f"  bm25={r['bm25']}"
        print(f"\n=== {head}\n{r['title']}\n[{r['section']}]")
        print(r["text"] if not a.chars else r["text"][:a.chars])


if __name__ == "__main__":
    main()
