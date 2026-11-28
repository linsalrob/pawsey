#!/usr/bin/env python3
"""Ingest a personal reference library (BibTeX + PDF attachments) into passages.

  library.py match   --bib FILE --listing FILE --out records.jsonl
  library.py select  --records FILE --n 200 --before 2020 --out pilot.tsv
  library.py extract --list FILE --pdf-dir DIR --out DIR
  library.py report  --extracted DIR

This is the private-collection counterpart of corpus.py, which handles openly
licensed JATS articles. Nothing here is specific to one person's library: it
takes a BibTeX file and a listing of the attachment store, and the library
itself stays outside this repository.

`match` resolves each entry's `file` field against a real listing of the
attachment store (`rclone lsf --recursive --files-only`), because the two do
not agree character for character. Paperpile elides long names with " ... ",
and the elision point in the .bib is not always the one on the remote: the same
paper can be "...thermophi ... es..." in the bibliography and
"...thermoph ... ges..." in the store. Exact matching alone silently drops
those papers, so unmatched names are retried on the text either side of the
elision.

Publication dates come from the bibliography, never from a file's timestamp:
an upload date says when a PDF was filed, not when the work was published.
Entries with no usable year are reported, not quietly included or dropped.

Standard library only; extraction shells out to pdftotext (poppler).
"""
import argparse
import collections
import hashlib
import json
import random
import re
import subprocess
import sys
import unicodedata
from pathlib import Path

ELISION = " ... "
# Paperpile files supplements beside the article; they carry no abstract and
# their text is mostly table dumps, so they are marked and kept out of the
# default selection rather than deleted.
SUPPLEMENT = re.compile(
    r"(supplement|supporting[ _-]+information|^si[ _-]|[ _-]si$|appendix|"
    r"supp(l|lementary)?[ _-]*(data|table|fig|material|method|text|note)|data[ _-]?sheet)", re.I)


# ---- bibliography ----------------------------------------------------------
def _value(text, i):
    """Read one BibTeX value starting at i; return (value, index after it).

    Values are delimited by braces, by quotes, or by nothing at all (a bare
    number). Braces nest, so the end of a braced value cannot be found by
    searching for the next "}": a title like "{DNA}-{DNA} Reassociation" would
    end it early.
    """
    while i < len(text) and text[i].isspace():
        i += 1
    if i >= len(text):
        return "", i
    if text[i] == "{":
        depth, j = 0, i
        while j < len(text):
            if text[j] == "{":
                depth += 1
            elif text[j] == "}":
                depth -= 1
                if depth == 0:
                    return text[i + 1:j], j + 1
            j += 1
        return text[i + 1:], len(text)
    if text[i] == '"':
        depth, j = 0, i + 1
        while j < len(text):
            if text[j] == "{":
                depth += 1
            elif text[j] == "}":
                depth -= 1
            elif text[j] == '"' and depth == 0:
                return text[i + 1:j], j + 1
            j += 1
        return text[i + 1:], len(text)
    j = i
    while j < len(text) and text[j] not in ",}":
        j += 1
    return text[i:j].strip(), j


def parse_bib(path):
    """Yield one dict per BibTeX entry.

    The file is scanned by delimiter rather than by line, because the layout is
    not part of the format: a whole entry may sit on one line, and a value may
    wrap over several. An earlier line-oriented version silently produced
    records with no year and no attachments for single-line entries, which then
    looked merely ineligible rather than unparsed.

    Values are unwrapped and whitespace collapsed; a multi-valued `file` field
    is split on ';'.
    """
    text = Path(path).read_text(encoding="utf-8", errors="replace")
    pos = 0
    while True:
        at = text.find("@", pos)
        if at < 0:
            return
        head = re.compile(r"@(\w+)\s*\{\s*([^,\s}]+)\s*,").match(text, at)
        if not head:
            pos = at + 1
            continue
        rec = {"type": head.group(1).lower(), "key": head.group(2)}
        i = head.end()
        while i < len(text):
            while i < len(text) and (text[i].isspace() or text[i] == ","):
                i += 1
            if i >= len(text) or text[i] == "}":
                i += 1
                break
            name = re.compile(r"([\w-]+)\s*=").match(text, i)
            if not name:
                # Not a field: skip to the next comma rather than abandoning
                # the entry, so one oddity cannot cost us its year and files.
                nxt = text.find(",", i)
                end = text.find("}", i)
                if nxt < 0 or (0 <= end < nxt):
                    i = end + 1 if end >= 0 else len(text)
                    break
                i = nxt + 1
                continue
            raw, i = _value(text, name.end())
            # BibTeX concatenates with '#', and Paperpile uses it for dates:
            # month = "16~" # jul. Stopping at the '#' would silently discard
            # every later field of the entry, year and file among them.
            while True:
                j = i
                while j < len(text) and text[j].isspace():
                    j += 1
                if j >= len(text) or text[j] != "#":
                    break
                more, i = _value(text, j + 1)
                raw += " " + more
            rec[name.group(1).lower()] = re.sub(r"\s+", " ", raw).strip()
        rec["files"] = [f.strip() for f in rec.get("file", "").split(";") if f.strip()]
        pos = i
        yield rec


def year_of(rec):
    """Publication year from the bibliography, or None when it is unusable."""
    for field in ("year", "date", "issue_date"):
        m = re.search(r"\b(1[6-9]\d\d|20\d\d)\b", str(rec.get(field, "")))
        if m:
            return int(m.group(1))
    return None


# ---- matching attachments to the store -------------------------------------
def _norm(s):
    """Fold case, accents and whitespace so near-identical names compare equal."""
    s = unicodedata.normalize("NFKD", s)
    s = "".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", s).strip().lower()


def _ends(path, n=40):
    """Key a possibly elided name by its folder and its two intact ends.

    The elided middle is dropped entirely, because the bibliography and the
    store do not always cut at the same character.
    """
    # rpartition, not partition: a file directly under the store root has no
    # separator, and partition would put the whole filename in folder and leave
    # base empty, so the two ends being compared would both be empty and the
    # elision fallback would degrade to an exact name compare. rpartition also
    # keeps the full path as the folder when the store is nested.
    folder, _, base = path.rpartition("/")
    base = _norm(base.replace(ELISION, ""))
    return (_norm(folder), base[:n], base[-n:])


def match_files(records, listing, prefix="All Papers/"):
    """Resolve every entry's attachments against the real store listing.

    Returns (resolved, stats). resolved maps a bibliography path to a store
    path. Exact hits win; the rest are retried on their intact ends, and a key
    that could mean more than one file is left unmatched rather than guessed.
    """
    store = [l.rstrip("\n") for l in open(listing) if l.strip()]
    by_name, by_ends = set(store), collections.defaultdict(list)
    for s in store:
        by_ends[_ends(s)].append(s)
    resolved, stats = {}, collections.Counter()
    for rec in records:
        for f in rec["files"]:
            rel = f[len(prefix):] if f.startswith(prefix) else f
            if rel in by_name:
                resolved[f], _ = rel, stats.update(["exact"])
                continue
            hits = by_ends.get(_ends(rel), [])
            if len(hits) == 1:
                resolved[f], _ = hits[0], stats.update(["elided"])
            elif hits:
                stats.update(["ambiguous"])
            else:
                stats.update(["missing"])
    stats["store_files"] = len(store)
    stats["store_unreferenced"] = len(by_name - set(resolved.values()))
    return resolved, stats


def match(args):
    records = list(parse_bib(args.bib))
    resolved, stats = match_files(records, args.listing)
    years = collections.Counter()
    out, n_elig, n_undated, n_supp = [], 0, 0, 0
    for rec in records:
        y = year_of(rec)
        years[y] += 1
        if y is None:
            n_undated += 1
        atts = []
        for f in rec["files"]:
            store = resolved.get(f)
            is_pdf = f.lower().endswith(".pdf")
            supp = bool(SUPPLEMENT.search(Path(f).name))
            n_supp += supp and is_pdf
            atts.append({"bib_path": f, "store_path": store, "pdf": is_pdf, "supplement": supp})
        pdfs = [a for a in atts if a["pdf"] and a["store_path"] and not a["supplement"]]
        eligible = bool(pdfs) and y is not None and y < args.before
        n_elig += eligible
        out.append({"key": rec["key"], "type": rec["type"], "year": y,
                    "title": rec.get("title", ""), "doi": rec.get("doi", ""),
                    "pmid": rec.get("pmid", ""), "journal": rec.get("journal", ""),
                    "attachments": atts, "eligible": eligible})
    with open(args.out, "w") as fh:
        for r in out:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    dated = [y for y in years if y is not None]
    print(json.dumps({
        "entries": len(records),
        "store_files": stats["store_files"],
        "attachments_exact": stats["exact"], "attachments_elided": stats["elided"],
        "attachments_ambiguous": stats["ambiguous"], "attachments_missing": stats["missing"],
        "store_unreferenced": stats["store_unreferenced"],
        "undated_entries": n_undated, "supplement_pdfs": n_supp,
        "year_range": [min(dated), max(dated)] if dated else None,
        f"eligible_before_{args.before}": n_elig, "out": args.out}, indent=1))


# ---- pilot selection -------------------------------------------------------
def select(args):
    """Reproducible sample spread across years, so the pilot is not all recent.

    Entries are bucketed by year and drawn round-robin from a fixed seed, which
    gives the same sample for the same inputs and avoids a 2019-heavy pilot
    that would say nothing about how 1990s scans extract.
    """
    recs = [json.loads(l) for l in open(args.records)]
    pool = [r for r in recs if r["eligible"] and (args.before is None or r["year"] < args.before)]
    buckets = collections.defaultdict(list)
    for r in pool:
        buckets[r["year"]].append(r)
    rng = random.Random(args.seed)
    for v in buckets.values():
        rng.shuffle(v)
    picked, years = [], sorted(buckets)
    while len(picked) < args.n and any(buckets.values()):
        for y in years:
            if buckets[y] and len(picked) < args.n:
                picked.append(buckets[y].pop())
    picked.sort(key=lambda r: (r["year"], r["key"]))
    with open(args.out, "w") as fh:
        for r in picked:
            path = next(a["store_path"] for a in r["attachments"]
                        if a["pdf"] and a["store_path"] and not a["supplement"])
            fh.write(f"{r['key']}\t{r['year']}\t{path}\n")
    print(f"{len(picked)} of {len(pool)} eligible, {len(set(r['year'] for r in picked))} years "
          f"({picked[0]['year']}-{picked[-1]['year']}) -> {args.out}")


# ---- extraction ------------------------------------------------------------
def extract_pdf(path, timeout=120):
    """Text per page via pdftotext, with the numbers needed to judge quality.

    Default (non -layout) mode is used deliberately: it applies poppler's
    reading-order heuristics, which keep two-column articles in reading order,
    whereas -layout preserves physical position and interleaves the columns.
    """
    try:
        p = subprocess.run(["pdftotext", "-q", str(path), "-"],
                           capture_output=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return {"ok": False, "error": "timeout"}
    if p.returncode != 0:
        return {"ok": False, "error": (p.stderr.decode(errors="replace").strip() or
                                       f"pdftotext exit {p.returncode}")[:200]}
    text = p.stdout.decode("utf-8", errors="replace")
    pages = text.split("\f")
    if pages and not pages[-1].strip():
        pages.pop()
    words = text.split()
    alpha = sum(c.isalpha() for c in text)
    return {"ok": True, "pages": len(pages), "words": len(words),
            "words_per_page": round(len(words) / max(len(pages), 1), 1),
            # A scan with no text layer returns almost nothing; a broken
            # encoding returns bytes that are not letters. Both need OCR.
            "alpha_ratio": round(alpha / max(len(text), 1), 3),
            "needs_ocr": len(words) / max(len(pages), 1) < 50,
            "page_words": [len(x.split()) for x in pages], "text": text}


def _safe_name(key, limit=250):
    """A filename for a citation key, short enough for the filesystem.

    Citation keys are unique, so the key itself is the filename and stays
    readable. The only constraint is length: Paperpile builds a key from every
    author, and a 19-author paper produced a 257-byte key, past the 255-byte
    limit (the 4 bytes of ".txt" count too). Just one key in 3,557 needs this,
    so the fallback keeps as much of the key as fits and appends a hash of the
    whole key, which preserves uniqueness. The record always carries the full
    key as the identifier.
    """
    # A key is an identifier, not a path. Most are already safe, but a
    # DOI-shaped key such as "10.1000/example" carries a separator that would
    # be read as a directory and raise FileNotFoundError, and other characters
    # are unsafe on other filesystems. Substituting them could make two keys
    # collide, so anything substituted also gets a hash of the original.
    safe = re.sub(r"[^A-Za-z0-9._-]", "_", key)
    if safe != key or len(safe.encode()) + len(".txt") > limit:
        return f"{safe[:limit - 18]}-{hashlib.sha1(key.encode()).hexdigest()[:12]}"
    return key


def extract(args):
    out = Path(args.out)
    (out / "text").mkdir(parents=True, exist_ok=True)
    rows = [l.rstrip("\n").split("\t") for l in open(args.list) if l.strip()]
    seen, results = {}, []
    for i, (key, year, rel) in enumerate(rows, 1):
        try:
            rec = _extract_one(args, out, seen, key, year, rel)
        except Exception as e:  # one unreadable document must not lose the run
            rec = {"key": key, "year": int(year), "path": rel, "ok": False,
                   "error": f"{type(e).__name__}: {e}"[:300]}
        results.append(rec)
        if i % 25 == 0:
            print(f"{i}/{len(rows)}", file=sys.stderr)
    # The manifest is written whatever happened, so a run that hit trouble is
    # still auditable instead of leaving nothing behind.
    with open(out / "extraction.jsonl", "w") as fh:
        for r in results:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(summarise(results))


def _extract_one(args, out, seen, key, year, rel):
    pdf = Path(args.pdf_dir) / rel
    rec = {"key": key, "year": int(year), "path": rel}
    if not pdf.exists():
        rec.update(ok=False, error="not staged")
        return rec
    data = pdf.read_bytes()
    rec["sha256"] = hashlib.sha256(data).hexdigest()
    rec["bytes"] = len(data)
    # Content identity, not filename: the same paper is filed under several
    # names, and two entries can legitimately share one PDF.
    if rec["sha256"] in seen:
        rec.update(ok=True, duplicate_of=seen[rec["sha256"]])
        return rec
    seen[rec["sha256"]] = key
    r = extract_pdf(pdf)
    text = r.pop("text", "")
    rec.update(r)
    if r["ok"]:
        rec["text_file"] = _safe_name(key) + ".txt"
        (out / "text" / rec["text_file"]).write_text(text, encoding="utf-8")
    return rec


def summarise(results):
    ok = [r for r in results if r.get("ok") and "duplicate_of" not in r]
    bad = [r for r in results if not r.get("ok")]
    dup = [r for r in results if "duplicate_of" in r]
    ocr = [r for r in ok if r.get("needs_ocr")]
    lines = [f"attempted {len(results)}: extracted {len(ok)}, duplicates {len(dup)}, failed {len(bad)}",
             f"needs OCR (under 50 words/page) {len(ocr)}"]
    if ok:
        wp = sorted(r["words_per_page"] for r in ok)
        lines.append(f"words/page median {wp[len(wp) // 2]:.0f} "
                     f"(p10 {wp[len(wp) // 10]:.0f}, p90 {wp[9 * len(wp) // 10]:.0f}); "
                     f"pages total {sum(r['pages'] for r in ok)}")
    for r in bad[:10]:
        lines.append(f"  FAILED {r['key']}: {r.get('error')}")
    for r in ocr[:10]:
        lines.append(f"  OCR? {r['key']} ({r['year']}): {r['words_per_page']} words/page")
    return "\n".join(lines)


# ---- chunking --------------------------------------------------------------
def strip_running_text(pages, threshold=0.5):
    """Remove the running headers and footers a PDF repeats on every page.

    pdftotext keeps them, so "Vitkin and Shlomi Genome Biology 2012, 13:R111"
    lands in the middle of the extracted text once per page. Left in, it is
    retrieved as if it were a sentence of the article. Page numbers differ, so
    lines are compared with their digits removed, and a line is dropped only
    when it recurs on at least `threshold` of the pages.
    """
    if len(pages) < 3:
        return pages
    counts = collections.Counter()
    for p in pages:
        # Every line, not just the first and last few: publishers also stamp a
        # download watermark down the side of the page, which pdftotext emits
        # in the middle of the text. Long lines are left alone, because a
        # repeated line that long is more likely to be real text.
        for l in {re.sub(r"\d+", "#", l.strip()) for l in p.splitlines()
                  if 0 < len(l.strip()) <= 120}:
            counts[l] += 1
    common = {l for l, c in counts.items() if c >= threshold * len(pages)}
    out = []
    for p in pages:
        keep = [l for l in p.splitlines()
                if re.sub(r"\d+", "#", l.strip()) not in common]
        out.append("\n".join(keep))
    return out


def paragraphs(page):
    """Join wrapped lines into paragraphs, undoing end-of-line hyphenation."""
    text = re.sub(r"(\w)-\n(\w)", r"\1\2", page)      # re-join split words
    text = re.sub(r"(?<![\n.])\n(?![\n])", " ", text)  # unwrap lines
    for para in re.split(r"\n\s*\n", text):
        para = re.sub(r"\s+", " ", para).strip()
        if len(para.split()) >= 8:
            yield para


def chunk_text(key, meta, text, target=220, limit=380):
    """Passages with page provenance, so every citation points at a page."""
    pages = strip_running_text(text.split("\f"))
    units = [(i, p) for i, page in enumerate(pages, 1) for p in paragraphs(page)]
    out, cur, first_page, last_page = [], [], None, None
    def flush():
        if cur:
            out.append((first_page, last_page, " ".join(cur)))
    for page_no, para in units:
        for piece in _split_long(para, limit):
            n = len(piece.split())
            if first_page is None or (cur and len(" ".join(cur).split()) + n > target):
                flush()
                first_page, cur = page_no, []
            # Paragraphs either side of a page break are still merged, because
            # cutting there would split a sentence that runs over the page. But
            # the passage then covers two pages and must say so: labelling it
            # with the first page alone sends a reader to the wrong page for
            # text that only appears on the second.
            last_page = page_no
            cur.append(piece)
    flush()
    for i, (page_no, end_page, body) in enumerate(out):
        span = f"p. {page_no}" if end_page == page_no else f"pp. {page_no}-{end_page}"
        yield {"id": f"{key}:{i:03d}",
               # rag.py groups and caps passages by "pmcid"; for a personal
               # library the citation key plays that role, so it goes in that
               # field and the real identifiers travel alongside it.
               "pmcid": key, "citekey": key, "page": page_no, "last_page": end_page,
               "doi": meta.get("doi", ""), "year": str(meta.get("year") or ""),
               # BibTeX braces protect capitalisation; they are not part of the
               # title and would otherwise be embedded and shown in citations.
               "license": "private", "title": meta.get("title", "").replace("{", "").replace("}", ""),
               "section": span, "text": body}


def _split_long(text, limit):
    words = text.split()
    if len(words) <= limit:
        return [text]
    sents = re.split(r"(?<=[.!?])\s+(?=[A-Z(\[])", text)
    out, cur = [], []
    for s in sents:
        if cur and len(" ".join(cur + [s]).split()) > limit:
            out.append(" ".join(cur))
            cur = []
        cur.append(s)
    if cur:
        out.append(" ".join(cur))
    # A reference list or a table dump can hold no sentence boundary at all, so
    # splitting on sentences leaves one enormous piece. Cut those by word count:
    # an over-long passage costs context and dilutes its own embedding.
    capped = []
    for piece in out:
        w = piece.split()
        if len(w) <= limit:
            capped.append(piece)
        else:
            capped += [" ".join(w[i:i + limit]) for i in range(0, len(w), limit)]
    return capped


def chunk(args):
    meta = {r["key"]: r for r in (json.loads(l) for l in open(args.records))}
    ext = Path(args.extracted)
    rows = [json.loads(l) for l in open(ext / "extraction.jsonl")]
    n_pass, n_doc, skipped = 0, 0, []
    with open(args.out, "w") as fh:
        for r in rows:
            if not r.get("ok") or "duplicate_of" in r or r.get("needs_ocr"):
                skipped.append(r["key"])
                continue
            f = ext / "text" / r.get("text_file", f"{r['key']}.txt")
            if not f.exists():
                skipped.append(r["key"])
                continue
            ps = list(chunk_text(r["key"], meta.get(r["key"], {}),
                                 f.read_text(encoding="utf-8", errors="replace")))
            if len(ps) < 3:
                skipped.append(r["key"])
                continue
            n_doc += 1
            for p in ps:
                fh.write(json.dumps(p, ensure_ascii=False) + "\n")
                n_pass += 1
    print(f"{n_pass} passages from {n_doc} documents -> {args.out}; "
          f"{len(skipped)} skipped (duplicate, no text layer or too short)")


def report(args):
    results = [json.loads(l) for l in open(Path(args.extracted) / "extraction.jsonl")]
    print(summarise(results))


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("match")
    s.add_argument("--bib", required=True); s.add_argument("--listing", required=True)
    s.add_argument("--out", required=True); s.add_argument("--before", type=int, default=2020)
    s = sub.add_parser("select")
    s.add_argument("--records", required=True); s.add_argument("--out", required=True)
    s.add_argument("--n", type=int, default=200); s.add_argument("--before", type=int)
    s.add_argument("--seed", type=int, default=42)
    s = sub.add_parser("extract")
    s.add_argument("--list", required=True); s.add_argument("--pdf-dir", required=True)
    s.add_argument("--out", required=True)
    s = sub.add_parser("chunk")
    s.add_argument("--records", required=True); s.add_argument("--extracted", required=True)
    s.add_argument("--out", required=True)
    s = sub.add_parser("report"); s.add_argument("--extracted", required=True)
    a = ap.parse_args()
    sys.exit({"match": match, "select": select, "extract": extract, "chunk": chunk,
              "report": report}[a.cmd](a) or 0)


if __name__ == "__main__":
    main()
