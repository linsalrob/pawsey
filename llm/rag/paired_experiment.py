#!/usr/bin/env python3
"""Run one question set under matched conditions: alone, retrieved, curated.

  paired_experiment.py --root DIR --embed-url URL --chat-url URL --chat-model M \
      --questions questions.jsonl --out-dir DIR [--conditions A,B,C] [--k 8] \
      [--curated curated_passages.jsonl]

  A  model alone, no passages
  B  model plus the top k passages from automatic hybrid retrieval
  C  model plus passages named in --curated, hand-picked from the same index

The point of the pairing is that only one thing differs between the runs: which
passages, if any, the model is given. Everything else - model, prompts, decoding
settings, seed, token budget - is held identical, and each answer starts a fresh
conversation so nothing carries over between questions.

B and C share one system prompt and one passage layout, so a difference between
them is a difference in the passages, not in how they were presented. C is
capped at k passages for the same reason; if a curated list is longer, the run
stops rather than quietly giving C a larger budget than B.

Writes answers.jsonl (every attempt, including failures, with timings) and
retrieved_passages.jsonl (what condition B was actually given). Failures are
recorded rather than dropped: a condition that quietly answered fewer questions
than the other would bias any comparison between them.

The question file holds no answer key. Keys are never read here, so the
answering process cannot see them.
"""
import argparse
import json
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import rag  # noqa: E402

# Both conditions share one task framing. Only the passage paragraph differs.
#
# rag.py's own system prompt is deliberately NOT used for condition B here. It
# tells the model to answer only from the passages and to abstain otherwise,
# which is right for cited question answering over a corpus that should contain
# the answer. Used in an experiment like this it is a second treatment: asked
# to generate a hypothesis about work the corpus predates, the model obeys and
# abstains, and the comparison then measures prompt strictness rather than the
# value of retrieval. The passages must be offered as evidence to use, not as
# the only permitted source.
SYSTEM_BASE = (
    "You are a careful microbiology research assistant. Distinguish what is established "
    "evidence from your own speculation, and say so when the available information is "
    "insufficient. Do not invent sources, citations, names or numbers.")
SYSTEM_ALONE = SYSTEM_BASE + (
    " You have not been given any source passages, so do not cite passage numbers.")
SYSTEM_RETRIEVAL = SYSTEM_BASE + (
    " You are given numbered passages from the published literature. Use them wherever they "
    "are relevant and cite them by number in square brackets, for example [2]. The passages "
    "may not cover the question: where they do not, say briefly what they do and do not "
    "support, then answer from your own knowledge, marking clearly which parts the passages "
    "do not support. Do not refuse to answer merely because the passages are incomplete.")


def _chat(url, model, key, system, user, max_tokens, think):
    """Identical request shape to rag.Answerer, minus the passages.

    The decoding settings, token budget and thinking switch are copied from
    there deliberately: if they drifted apart, a difference between the two
    conditions could come from sampling rather than from retrieval.
    """
    body = {"model": model, "temperature": 0, "top_p": 1, "seed": 42,
            "max_tokens": max_tokens if not think else 6000,
            "messages": [{"role": "system", "content": system},
                         {"role": "user", "content": user}],
            "chat_template_kwargs": {"enable_thinking": think}}
    if not think:
        body["reasoning_effort"] = "none"
    d = rag._post(url.rstrip("/") + "/chat/completions", body, key)
    msg = d["choices"][0]["message"]
    text = re.sub(r"<think>.*?</think>", "", msg.get("content") or "", flags=re.S).strip()
    return (text, msg.get("reasoning_content") or msg.get("reasoning") or "",
            d.get("usage", {}))


def _retrieval_query(q):
    """The text to search the index with for question record `q`.

    The text sent to the model and the text used as the retrieval query are
    not necessarily the same string. Where questions share a long preamble of
    background the model needs, using the whole prompt as the query makes every
    query nearly identical and retrieval returns the same passages for every
    question. A question may therefore carry its own `retrieval_query`. The
    evidence check and condition B must both use this, or the check inspects
    different passages from those the model is given.
    """
    return q.get("retrieval_query") or q["question"]


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    for a in ("--root", "--embed-url", "--chat-url", "--chat-model", "--questions", "--out-dir"):
        ap.add_argument(a, required=True)
    ap.add_argument("--embed-key-file")
    ap.add_argument("--chat-key-file")
    ap.add_argument("--conditions", default="A,B")
    ap.add_argument("--curated", help="jsonl of {qid, passage_ids, rationale} for condition C")
    ap.add_argument("--think", action="store_true")
    ap.add_argument("--max-tokens", type=int, default=1536)
    ap.add_argument("-k", type=int, default=8)
    ap.add_argument("--label", default="")
    ap.add_argument("--evidence-only", action="store_true",
                    help="retrieve and record passages without answering, to check in advance "
                         "what the corpus actually holds for a question")
    a = ap.parse_args()

    out = Path(a.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    chat_key = rag._key(a.chat_key_file)
    qs = [json.loads(l) for l in open(a.questions) if l.strip()]
    conds = [c.strip() for c in a.conditions.split(",") if c.strip()]

    curated = {}
    if "C" in conds:
        if not a.curated:
            ap.error("condition C needs --curated")
        for line in open(a.curated):
            if line.strip():
                r = json.loads(line)
                ids = r["passage_ids"]
                if len(ids) > a.k:
                    ap.error(f"{r['qid']}: {len(ids)} curated passages exceeds k={a.k}; "
                             "C must not get a larger budget than B")
                curated[r["qid"]] = ids
        missing = [q["qid"] for q in qs if q["qid"] not in curated]
        if missing:
            ap.error(f"no curated passages for {missing}")

    idx = None
    if {"B", "C"} & set(conds):
        idx = rag.Index(a.root, rag.Embedder(a.embed_url, rag._key(a.embed_key_file)))

    if a.evidence_only:
        # Used to establish, before any answer is generated, whether the corpus
        # can support a question at all. Keeping this separate matters: a model
        # that abstains is only interesting once you know the evidence was
        # genuinely absent rather than merely unretrieved.
        rows = []
        for q in qs:
            ps = idx.search(_retrieval_query(q), a.k)
            rows.append({"qid": q["qid"], "n_passages": len(ps),
                         "passages": [{"passage_id": p["id"], "citekey": p.get("citekey",
                                       p.get("pmcid")), "year": p.get("year"),
                                       "section": p.get("section", ""),
                                       "title": p.get("title", ""), "score": p.get("score"),
                                       "text": p["text"]} for p in ps]})
            print(f"{q['qid']}: {len(ps)} passages", file=sys.stderr)
        with open(out / "boundary_evidence.jsonl", "w") as f:
            for r in rows:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
        print(f"evidence check for {len(rows)} questions -> {out}/boundary_evidence.jsonl")
        return

    answers, passages = [], []
    for q in qs:
        for cond in conds:
            rec = {"qid": q["qid"], "condition": cond, "task": q["task"], "area": q["area"],
                   "label": a.label, "model": a.chat_model, "think": a.think,
                   "max_tokens": a.max_tokens, "k": 0 if cond == "A" else a.k}
            t0 = time.time()
            try:
                if cond == "A":
                    text, reasoning, usage = _chat(a.chat_url, a.chat_model, chat_key,
                                                   SYSTEM_ALONE, q["question"],
                                                   a.max_tokens, a.think)
                    rec.update(answer=text, reasoning=reasoning, usage=usage, ok=True,
                               cited=[], n_passages=0,
                               abstained=bool(rag.ABSTAIN.search(text)))
                else:
                    t_s = time.time()
                    ps = (idx.search(_retrieval_query(q), a.k)
                          if cond == "B" else idx.by_ids(curated[q["qid"]]))
                    search_s = time.time() - t_s
                    ctx = "\n\n".join(
                        f"[{i}] ({p.get('citekey', p.get('pmcid'))}; {p['title']}; "
                        f"{p['section']})\n{p['text']}" for i, p in enumerate(ps, 1))
                    text, reasoning, usage = _chat(
                        a.chat_url, a.chat_model, chat_key, SYSTEM_RETRIEVAL,
                        f"Passages:\n\n{ctx}\n\n{q['question']}", a.max_tokens, a.think)
                    cited, invalid, uncited = rag.parse_citations(text, len(ps))
                    rec.update(answer=text, reasoning=reasoning, usage=usage, ok=True,
                               cited=[ps[i - 1]["id"] for i in cited],
                               invalid_citations=invalid, uncited_sentences=uncited,
                               n_passages=len(ps),
                               abstained=bool(rag.ABSTAIN.search(text)),
                               search_s=round(search_s, 3))
                    for i, p in enumerate(ps, 1):
                        passages.append({"qid": q["qid"], "condition": cond,
                                         "n": i, "passage_id": p["id"],
                                         "citekey": p.get("citekey", p.get("pmcid")),
                                         "section": p.get("section", ""), "year": p.get("year"),
                                         "doi": p.get("doi", ""), "title": p.get("title", ""),
                                         "text": p["text"]})
            except Exception as e:
                # Keep the failure: a missing answer is data about the run.
                rec.update(ok=False, error=f"{type(e).__name__}: {e}"[:400], answer="")
            rec["seconds"] = round(time.time() - t0, 2)
            answers.append(rec)
            print(f"{q['qid']} {cond}: ok={rec['ok']} {rec['seconds']}s", file=sys.stderr)

    with open(out / "answers.jsonl", "w") as f:
        for r in answers:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    if passages:
        with open(out / "retrieved_passages.jsonl", "w") as f:
            for p in passages:
                f.write(json.dumps(p, ensure_ascii=False) + "\n")
    ok = sum(r["ok"] for r in answers)
    print(f"{ok}/{len(answers)} answers ok; "
          f"{len({p['qid'] for p in passages})} questions retrieved for -> {out}")


if __name__ == "__main__":
    main()
