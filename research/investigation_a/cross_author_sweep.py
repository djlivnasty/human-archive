#!/usr/bin/env python3
"""Investigation A: cross-author parallel sweep over the 3.5M archive.

For a deterministic sample of seed documents spanning all four sources, embed a
seed section with multilingual E5 (cached vectors), retrieve nearest sections,
drop same-document and same-author neighbours, and keep cross-author pairs with
both semantic and lexical evidence.

Ranking uses IDF-weighted shared terms so formulaic greetings ("king", "bless")
do not dominate, and very long shared runs are treated as formulaic templates
rather than transmission. Outputs candidates.json and CANDIDATES.md here.

Similarity is not contact: every candidate is a hypothesis for the citation
gate, not a finding.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

from run_benchmarks import Dense, MODEL_NAMES, load_pack

AUTHORS = ROOT / "data" / "manifests" / "authors.json"
OUT = Path(__file__).resolve().parent
SOURCES = ("perseus_eng", "oracc_eng", "greek_wit", "vesuvius")
WORD = re.compile(r"[A-Za-z\u00c0-\u024f\u0370-\u03ff]+")
STOPWORDS = set(
    "about above after again against because before being below between could "
    "every their there these those through under until where which while would "
    "shall should might must other such same than then them they this very "
    "what when will with from have has had into over only also more most some "
    "many much been were was are is the and for not but you your our we".split()
)


def doc_hash(doc_id: str) -> str:
    return hashlib.sha256(doc_id.encode()).hexdigest()


def words(text: str) -> list[str]:
    return [word.lower() for word in WORD.findall(text)]


def content_words(text: str) -> list[str]:
    return [word for word in words(text) if len(word) >= 5 and word not in STOPWORDS]


def longest_common_run(first: list[str], second: list[str], cap: int = 220) -> int:
    a, b = first[:cap], second[:cap]
    best = 0
    previous = [0] * (len(b) + 1)
    for i in range(1, len(a) + 1):
        current = [0] * (len(b) + 1)
        for j in range(1, len(b) + 1):
            if a[i - 1] == b[j - 1]:
                current[j] = previous[j - 1] + 1
                if current[j] > best:
                    best = current[j]
        previous = current
    return best


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pack", default="3500k")
    parser.add_argument("--seeds-per-source", type=int, default=6)
    parser.add_argument("--neighbours", type=int, default=25)
    args = parser.parse_args(argv)

    index = json.loads(AUTHORS.read_text(encoding="utf-8")) if AUTHORS.exists() else {}
    records = load_pack(args.pack)
    by_doc: dict[str, list[dict]] = defaultdict(list)
    for record in records:
        by_doc[record["doc_id"]].append(record)

    # Document frequency over documents for IDF-weighted shared terms.
    doc_terms = {
        doc_id: set(content_words(" ".join(item["text"] for item in items)))
        for doc_id, items in by_doc.items()
    }
    document_frequency: Counter[str] = Counter()
    for terms in doc_terms.values():
        document_frequency.update(terms)
    total_docs = len(doc_terms)

    def idf(term: str) -> float:
        return math.log((1 + total_docs) / (1 + document_frequency.get(term, 0)))

    seeds = []
    for source in SOURCES:
        docs = sorted(
            (doc for doc in by_doc if by_doc[doc][0]["source"] == source),
            key=doc_hash,
        )
        taken = 0
        for doc_id in docs:
            section = max(by_doc[doc_id], key=lambda item: len(item["text"]))
            if len(section["text"]) < 300:
                continue
            seeds.append(section)
            taken += 1
            if taken >= args.seeds_per_source:
                break
    print(f"seeds: {len(seeds)}", file=sys.stderr)

    dense = Dense([record["text"] for record in records], args.pack, MODEL_NAMES["multilingual"])
    pairs: dict[tuple[str, str], dict] = {}

    for seed in seeds:
        seed_citation = f"{seed['doc_id']}:{seed['section']}"
        vector = dense.model.encode(
            [dense.query_prefix + seed["text"][:4000]], normalize_embeddings=True
        )[0]
        with dense._np.errstate(divide="ignore", over="ignore", invalid="ignore"):
            scores = dense.vectors @ vector
        top = dense._np.argsort(-scores)[: args.neighbours * 2]

        kept = 0
        for position in top:
            hit = records[int(position)]
            if hit["doc_id"] == seed["doc_id"]:
                continue
            hit_citation = f"{hit['doc_id']}:{hit['section']}"
            key = tuple(sorted((seed_citation, hit_citation)))
            cosine = float(scores[int(position)])
            if key in pairs and pairs[key]["cosine"] >= cosine:
                continue
            seed_author = (index.get(seed["doc_id"]) or {}).get("author") or ""
            hit_author = (index.get(hit["doc_id"]) or {}).get("author") or ""
            if seed_author and seed_author == hit_author:
                continue
            shared = sorted(
                set(content_words(seed["text"])) & set(content_words(hit["text"])),
                key=lambda term: -idf(term),
            )
            rare_score = sum(idf(term) for term in shared)
            run = longest_common_run(words(seed["text"]), words(hit["text"]))
            pairs[key] = {
                "a": seed_citation,
                "b": hit_citation,
                "cosine": round(cosine, 4),
                "a_source": seed["source"],
                "b_source": hit["source"],
                "a_author": seed_author,
                "b_author": hit_author,
                "shared_terms": shared[:8],
                "rare_score": round(rare_score, 3),
                "longest_run": run,
                "a_text": seed["text"][:280],
                "b_text": hit["text"][:280],
            }
            kept += 1
            if kept >= args.neighbours:
                break

    def rank_score(candidate: dict) -> float:
        cross_source = 1.0 if candidate["a_source"] != candidate["b_source"] else 0.0
        return (
            candidate["cosine"]
            + 0.05 * candidate["rare_score"]
            + 0.01 * min(candidate["longest_run"], 8)
            + 0.03 * cross_source
        )

    ranked = sorted(pairs.values(), key=rank_score, reverse=True)
    for candidate in ranked:
        candidate["rank_score"] = round(rank_score(candidate), 4)

    def is_formulaic(candidate: dict) -> bool:
        return candidate["longest_run"] >= 20

    buckets = {
        "cross_civilization_candidates": [
            c
            for c in ranked
            if c["a_source"] != c["b_source"]
            and not is_formulaic(c)
            and c["cosine"] >= 0.55
        ][:12],
        "same_phenomenon_different_wording": [
            c
            for c in ranked
            if c["cosine"] >= 0.6 and c["longest_run"] <= 2 and c["rare_score"] >= 4
        ][:10],
        "formulaic_templates": [c for c in ranked if is_formulaic(c)][:5],
    }
    payload = {
        "pack": args.pack,
        "seeds": len(seeds),
        "pairs": len(ranked),
        "top": ranked[:40],
        "buckets": buckets,
    }
    (OUT / "candidates.json").write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    lines = [
        "# Investigation A candidates",
        "",
        f"pack {args.pack}, {len(seeds)} seeds, {len(ranked)} cross-author pairs",
        "",
        "Similarity is not contact. These are hypotheses for the citation gate.",
        "",
        "## Cross-civilization candidates",
        "",
        "| score | cosine | rare | run | A | B |",
        "|---:|---:|---:|---:|---|---|",
    ]
    for candidate in buckets["cross_civilization_candidates"]:
        lines.append(
            f"| {candidate['rank_score']:.3f} | {candidate['cosine']:.3f} | "
            f"{candidate['rare_score']:.2f} | {candidate['longest_run']} | "
            f"{candidate['a']} | {candidate['b']} |"
        )
    for name in ("same_phenomenon_different_wording", "formulaic_templates"):
        lines += ["", f"## {name.replace('_', ' ')}", ""]
        for candidate in buckets[name]:
            lines.append(
                f"- **{candidate['a']}** ({candidate['a_author'] or candidate['a_source']}) "
                f"↔ **{candidate['b']}** ({candidate['b_author'] or candidate['b_source']}) "
                f"— cos {candidate['cosine']:.3f}, rare {candidate['rare_score']:.2f}, run {candidate['longest_run']}"
            )
            lines.append(f"  - A: {candidate['a_text'][:180]}")
            lines.append(f"  - B: {candidate['b_text'][:180]}")
    (OUT / "CANDIDATES.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote {OUT/'CANDIDATES.md'} ({len(ranked)} pairs)", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
