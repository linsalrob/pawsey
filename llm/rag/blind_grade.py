#!/usr/bin/env python3
"""Prepare answers for blind grading, and score a returned grading sheet.

  blind_grade.py prepare --answers answers.jsonl --out blind.jsonl --seed 42
  blind_grade.py reveal  --blind blind.jsonl --grades grades.tsv --out graded.tsv
  blind_grade.py sample  --graded graded.tsv --n 6 --seed 7 --out human_review.tsv

`prepare` strips the condition label, shuffles the answers under a recorded
seed, and gives each a blind id. A grader who can see which answers came from
retrieval will tend to credit those answers, so the label has to go.

Citations are the giveaway: a bracketed [3] marks a retrieval answer at a
glance. `prepare` therefore also writes a `scientific_text` field with the
citation markers removed, so the scientific criteria can be graded on content
alone, while citation quality is graded separately from the full text.
"""
import argparse
import csv
import json
import random
import re
from pathlib import Path

CITE = re.compile(r"\s*\[\d+(?:\s*[,;–-]\s*\d+)*\]")


def prepare(args):
    rows = [json.loads(l) for l in open(args.answers) if l.strip()]
    rng = random.Random(args.seed)
    rng.shuffle(rows)
    out = []
    for i, r in enumerate(rows, 1):
        out.append({"blind_id": f"X{i:03d}", "qid": r["qid"], "task": r["task"],
                    "area": r["area"],
                    # kept in the file, never shown in the grading view
                    "_condition": r["condition"], "ok": r.get("ok", False),
                    "answer": r.get("answer", ""),
                    "scientific_text": CITE.sub("", r.get("answer", "")),
                    "n_passages": r.get("n_passages", 0),
                    "seconds": r.get("seconds")})
    Path(args.out).write_text("".join(json.dumps(o, ensure_ascii=False) + "\n" for o in out))
    print(f"{len(out)} answers shuffled with seed {args.seed} -> {args.out}")
    print("grade from 'scientific_text'; 'answer' carries the citation markers")


def reveal(args):
    blind = {json.loads(l)["blind_id"]: json.loads(l) for l in open(args.blind) if l.strip()}
    with open(args.grades) as f:
        grades = list(csv.DictReader(f, delimiter="\t"))
    with open(args.out, "w", newline="") as f:
        cols = ["blind_id", "qid", "condition", "task", "area"] + \
               [c for c in grades[0] if c != "blind_id"]
        w = csv.DictWriter(f, cols, delimiter="\t", lineterminator="\n")
        w.writeheader()
        for g in grades:
            b = blind[g["blind_id"]]
            row = {"blind_id": g["blind_id"], "qid": b["qid"], "condition": b["_condition"],
                   "task": b["task"], "area": b["area"]}
            row.update({c: g[c] for c in g if c != "blind_id"})
            w.writerow(row)
    print(f"{len(grades)} grades revealed -> {args.out}")


def sample(args):
    """Pick whole papers for human review, not individual answers.

    Both questions from one paper, in both conditions, are reviewed together:
    they are not independent observations, and a reviewer judging one in
    isolation cannot see whether retrieval helped that paper overall.
    """
    with open(args.graded) as f:
        rows = list(csv.DictReader(f, delimiter="\t"))
    papers = sorted({r["qid"].split("-")[0] for r in rows if not r["qid"].startswith("E")})
    rng = random.Random(args.seed)
    picked = sorted(rng.sample(papers, min(args.n, len(papers))))
    sel = [r for r in rows if r["qid"].split("-")[0] in picked]
    with open(args.out, "w", newline="") as f:
        cols = list(rows[0]) + ["human_score", "human_agrees", "human_notes", "reviewed_by"]
        w = csv.DictWriter(f, cols, delimiter="\t", lineterminator="\n")
        w.writeheader()
        for r in sel:
            w.writerow({**r, "human_score": "", "human_agrees": "", "human_notes": "",
                        "reviewed_by": ""})
    print(f"papers {picked} (seed {args.seed}): {len(sel)} answers -> {args.out}")


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("prepare")
    s.add_argument("--answers", required=True); s.add_argument("--out", required=True)
    s.add_argument("--seed", type=int, default=42)
    s = sub.add_parser("reveal")
    s.add_argument("--blind", required=True); s.add_argument("--grades", required=True)
    s.add_argument("--out", required=True)
    s = sub.add_parser("sample")
    s.add_argument("--graded", required=True); s.add_argument("--out", required=True)
    s.add_argument("--n", type=int, default=6); s.add_argument("--seed", type=int, default=7)
    a = ap.parse_args()
    {"prepare": prepare, "reveal": reveal, "sample": sample}[a.cmd](a)


if __name__ == "__main__":
    main()
