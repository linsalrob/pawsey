#!/usr/bin/env python3
"""Run one question set twice: model alone, and model with retrieved passages.

  paired_experiment.py --root DIR --embed-url URL --chat-url URL --chat-model M \
      --questions questions.jsonl --out-dir DIR [--conditions A,B] [--k 8]

The point of the pair is that only one thing differs between the two runs: the
presence of retrieved passages and their source metadata. Everything else -
model, prompts, decoding settings, seed, token budget - is held identical, and
each answer starts a fresh conversation so nothing carries over between
questions.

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

# Condition A must not imply that sources were supplied, and must not invite
# the model to invent citations; condition B is rag.py's cited-answer prompt.
SYSTEM_ALONE = (
    "You are a careful microbiology research assistant. Answer from your own knowledge. "
    "You have not been given any source passages, so do not cite passage numbers and do not "
    "invent references. Distinguish what is established from what is your own speculation, and "
    "say so when the available information is insufficient to answer.")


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


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    for a in ("--root", "--embed-url", "--chat-url", "--chat-model", "--questions", "--out-dir"):
        ap.add_argument(a, required=True)
    ap.add_argument("--embed-key-file")
    ap.add_argument("--chat-key-file")
    ap.add_argument("--conditions", default="A,B")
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

    idx = ans = None
    if "B" in conds:
        idx = rag.Index(a.root, rag.Embedder(a.embed_url, rag._key(a.embed_key_file)))
        ans = rag.Answerer(idx, a.chat_url, a.chat_model, chat_key, a.think,
                           max_tokens=a.max_tokens)

    if a.evidence_only:
        # Used to establish, before any answer is generated, whether the corpus
        # can support a question at all. Keeping this separate matters: a model
        # that abstains is only interesting once you know the evidence was
        # genuinely absent rather than merely unretrieved.
        rows = []
        for q in qs:
            ps = idx.search(q["question"], a.k)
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
                   "max_tokens": a.max_tokens, "k": a.k if cond == "B" else 0}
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
                    r = ans(q["question"], a.k)
                    rec.update(answer=r["answer"], reasoning=r.get("reasoning", ""),
                               usage=r.get("usage", {}), ok=True, cited=r["cited"],
                               invalid_citations=r["invalid_citations"],
                               uncited_sentences=r["uncited_sentences"],
                               n_passages=len(r["passages"]), abstained=r["abstained"],
                               search_s=round(r.get("search_s", 0), 3))
                    for i, p in enumerate(r["passages"], 1):
                        passages.append({"qid": q["qid"], "n": i, "passage_id": p["id"],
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
