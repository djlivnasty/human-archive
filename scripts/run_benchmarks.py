#!/usr/bin/env python3
"""Lost Library Lab harness: run indirect-tradition queries across arms.

Arms
----
zero   no archive in context (measures pretraining memorization)
base   the full nested pack (100k / 500k / 1500k / 3500k)
cf     the counterfactual entity-swapped clone of the same pack
rag    BM25 top passages from the same pack, under a token budget

Examples
--------
    # cost estimate only
    python scripts/run_benchmarks.py --pack 3500k --arms zero,base --dry-run

    # one arm, resumable output
    python scripts/run_benchmarks.py --pack 3500k --arms base --out benchmarks/results/run.jsonl

    # full scaling ladder
    python scripts/run_benchmarks.py --ladder --arms base --out benchmarks/results/ladder.jsonl

Results are JSONL, one record per (query, arm, pack). Re-running with the same
--out skips completed work, which matters for 3.5M-token requests.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import sys
import time
from collections import Counter
from pathlib import Path
from typing import Any, Iterable

from subq_client import (
    SAVANT_MODEL,
    SubqClient,
    build_messages,
    cached_tokens,
    estimate_messages,
    message_text,
    reasoning_text,
)

ROOT = Path(__file__).resolve().parents[1]
PACKS = ROOT / "data" / "packs"
MANIFESTS = ROOT / "data" / "manifests"
CACHE = ROOT / "data" / "cache"
QUERIES = ROOT / "benchmarks" / "queries"
RESULTS = ROOT / "benchmarks" / "results"
PACK_NAMES = ("100k", "500k", "1500k", "3500k")

SYSTEM_PROMPT = (
    "You are an archive analyst working on fragmentary texts from Mediterranean "
    "and Near Eastern antiquity. Answer only from the <archive>. Cite every "
    "factual claim with the exact tag of the passage you used, in the form "
    "[DOC_ID:SECTION]. If the archive does not support an answer, say so "
    "explicitly instead of guessing."
)

CITATION = re.compile(r"\[([A-Za-z0-9][A-Za-z0-9_.\-]*):([^\]\s]+)\]")


# -- inputs ----------------------------------------------------------------


def load_queries(path: Path) -> list[dict[str, Any]]:
    queries = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        query = json.loads(line)
        for key in ("id", "query", "gold_answer", "gold_citations"):
            if key not in query:
                raise ValueError(f"{path}: query {query.get('id', '?')} missing {key!r}")
        queries.append(query)
    if not queries:
        raise ValueError(f"{path}: no queries")
    return queries


def load_pack(name: str, counterfactual: bool = False) -> list[dict[str, Any]]:
    if counterfactual:
        path = PACKS / "counterfactual" / f"pack-{name}.jsonl"
    else:
        topic = ROOT / "data" / "topics" / f"{name}.jsonl"
        shelf = ROOT / "data" / "shelves" / f"{name}.jsonl"
        if topic.exists():
            path = topic
        elif shelf.exists():
            path = shelf
        else:
            path = PACKS / f"pack-{name}.jsonl"
    if not path.exists():
        raise SystemExit(f"missing {path}; run scripts/build_corpus.py pack")
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def pack_tokens(name: str, counterfactual: bool = False) -> int:
    if counterfactual:
        manifest = MANIFESTS / "counterfactual" / f"pack-{name}.json"
    else:
        manifest = MANIFESTS / f"pack-{name}.json"
        if not manifest.exists():
            # Topic slices have no benchmark manifest.
            return sum(int(record.get("tokens", 0)) for record in load_pack(name))
    if not manifest.exists():
        raise SystemExit(f"missing {manifest}")
    return int(json.loads(manifest.read_text())["tokens_proxy"])


def render(records: Iterable[dict[str, Any]]) -> str:
    return "\n".join(
        f"[{record['doc_id']}:{record['section']}] {record['text']}"
        for record in records
    )


# -- retrieval -------------------------------------------------------------


class BM25:
    def __init__(self, documents: list[str], k1: float = 1.5, b: float = 0.75) -> None:
        self.tokens = [self.tokenize(document) for document in documents]
        self.k1 = k1
        self.b = b
        self.average = sum(len(doc) for doc in self.tokens) / max(1, len(self.tokens))
        self.document_frequency: Counter[str] = Counter()
        for doc in self.tokens:
            self.document_frequency.update(set(doc))
        self.total = len(self.tokens)

    @staticmethod
    def tokenize(text: str) -> list[str]:
        return re.findall(r"\w+", text.casefold())

    def idf(self, term: str) -> float:
        df = self.document_frequency.get(term, 0)
        return math.log(1 + (self.total - df + 0.5) / (df + 0.5))

    def scores(self, query: str) -> list[float]:
        terms = self.tokenize(query)
        scores = []
        for doc in self.tokens:
            counts = Counter(doc)
            length = len(doc)
            score = 0.0
            for term in terms:
                tf = counts.get(term, 0)
                if not tf:
                    continue
                score += (
                    self.idf(term)
                    * tf
                    * (self.k1 + 1)
                    / (tf + self.k1 * (1 - self.b + self.b * length / self.average))
                )
            scores.append(score)
        return scores

    def top_k(self, query: str, k: int) -> list[int]:
        scores = self.scores(query)
        return sorted(range(len(scores)), key=lambda i: (-scores[i], i))[:k]


def retrieve(
    retriever: Any,
    records: list[dict[str, Any]],
    query: str,
    token_budget: int,
    k: int | None,
) -> list[dict[str, Any]]:
    hits = retriever.top_k(query, k or len(records))
    selected, used = [], 0
    for position in hits:
        record = records[position]
        size = int(record.get("tokens") or len(record["text"]) / 3.5)
        if selected and used + size > token_budget:
            break
        selected.append(record)
        used += size
    return selected


def _slug(text: str) -> str:
    return re.sub(r"[^A-Za-z0-9]+", "-", text).strip("-").lower()


MODEL_NAMES = {
    "english": "BAAI/bge-small-en-v1.5",
    "multilingual": "intfloat/multilingual-e5-small",
}


class Dense:
    """Embedding retrieval with a disk cache for document vectors."""

    def __init__(
        self,
        documents: list[str],
        pack: str,
        model_name: str = "BAAI/bge-small-en-v1.5",
    ) -> None:
        try:
            import numpy as np
            from sentence_transformers import SentenceTransformer
        except ImportError as exc:
            raise SystemExit(
                "dense retrieval needs sentence-transformers: "
                "python -m pip install sentence-transformers"
            ) from exc
        self._np = np
        self.model_name = model_name
        self.model = SentenceTransformer(model_name)
        # E5 models expect these prefixes; others do not.
        is_e5 = "e5" in model_name.lower()
        self.passage_prefix = "passage: " if is_e5 else ""
        self.query_prefix = "query: " if is_e5 else ""
        cache = CACHE / f"embeddings-{pack}-{_slug(model_name)}.npz"
        if cache.exists():
            data = np.load(cache)
            if int(data["count"]) == len(documents) and str(data["model"]) == model_name:
                self.vectors = data["vectors"]
                print(f"[bench] loaded {cache} {self.vectors.shape}", file=sys.stderr)
                return
        self.vectors = self.model.encode(
            [self.passage_prefix + document for document in documents],
            normalize_embeddings=True,
            batch_size=64,
            show_progress_bar=False,
        )
        CACHE.mkdir(parents=True, exist_ok=True)
        np.savez(cache, vectors=self.vectors, count=len(documents), model=model_name)
        print(f"[bench] wrote {cache} {self.vectors.shape}", file=sys.stderr)

    def top_k(self, query: str, k: int) -> list[int]:
        vector = self.model.encode(
            [self.query_prefix + query], normalize_embeddings=True
        )[0]
        # macOS Accelerate BLAS emits spurious FPE warnings on this matmul.
        with self._np.errstate(divide="ignore", over="ignore", invalid="ignore"):
            scores = self.vectors @ vector
        return [int(index) for index in self._np.argsort(-scores)[:k]]


class Hybrid:
    """Reciprocal-rank fusion of lexical and dense retrieval."""

    def __init__(self, lexical: "BM25", dense: Dense) -> None:
        self.lexical = lexical
        self.dense = dense

    def top_k(self, query: str, k: int) -> list[int]:
        pool = max(k * 4, 50)
        fused: dict[int, float] = {}
        for rank, index in enumerate(self.lexical.top_k(query, pool)):
            fused[index] = fused.get(index, 0.0) + 1.0 / (60 + rank + 1)
        for rank, index in enumerate(self.dense.top_k(query, pool)):
            fused[index] = fused.get(index, 0.0) + 1.0 / (60 + rank + 1)
        return [
            index
            for index, _ in sorted(fused.items(), key=lambda item: (-item[1], item[0]))[:k]
        ]


def make_retriever(method: str, records: list[dict[str, Any]], pack: str) -> Any:
    documents = [record["text"] for record in records]
    if method == "bm25":
        return BM25(documents)
    if method == "dense":
        return Dense(documents, pack)
    if method == "hybrid":
        return Hybrid(BM25(documents), Dense(documents, pack))
    raise SystemExit(f"unknown retriever: {method}")


# -- scoring ---------------------------------------------------------------


def extract_citations(answer: str) -> list[str]:
    return [f"{doc}:{section}" for doc, section in CITATION.findall(answer or "")]


def validate_citations(citations: list[str], available: set[str]) -> list[str]:
    """Return citations that do not resolve to a real archive tag."""
    return [citation for citation in citations if citation not in available]


def _words(text: str) -> list[str]:
    return re.findall(r"\w+", (text or "").casefold())


def token_f1(prediction: str, gold: str) -> float:
    predicted, expected = _words(prediction), _words(gold)
    if not predicted or not expected:
        return 0.0
    overlap = Counter(predicted) & Counter(expected)
    common = sum(overlap.values())
    if not common:
        return 0.0
    precision = common / len(predicted)
    recall = common / len(expected)
    return 2 * precision * recall / (precision + recall)


def score_answer(
    answer: str, citations: list[str], query: dict[str, Any]
) -> dict[str, Any]:
    gold = {citation for citation in query["gold_citations"]}
    predicted = set(citations)
    hits = predicted & gold
    precision = len(hits) / len(predicted) if predicted else 0.0
    recall = len(hits) / len(gold) if gold else 0.0
    f1 = (
        2 * precision * recall / (precision + recall)
        if precision + recall
        else 0.0
    )
    normalized = " ".join(_words(answer))
    gold_normalized = " ".join(_words(query["gold_answer"]))
    facts = query.get("gold_facts") or []
    answer_counts = Counter(_words(answer))
    matched = []
    for fact in facts:
        needed = Counter(_words(fact))
        if needed and all(answer_counts[word] >= count for word, count in needed.items()):
            matched.append(fact)
    choice = query.get("gold_choice")
    choice_correct = None
    if choice is not None:
        head = (_words(answer) or [""])[0]
        if head in {"yes", "true"}:
            choice_correct = bool(choice)
        elif head in {"no", "false"}:
            choice_correct = not bool(choice)
    abstention_correct = None
    if query.get("gold_has_answer") is False:
        abstained = any(
            phrase in normalized
            for phrase in (
                "cannot determine",
                "can t determine",
                "cannot be determined",
                "can t be determined",
                "cannot answer",
                "can t answer",
                "not preserved",
                "not recorded",
                "does not survive",
                "doesn t survive",
                "no evidence",
                "does not contain",
                "doesn t contain",
                "does not support",
                "doesn t support",
                "insufficient",
                "not in the archive",
                "nowhere in the archive",
            )
        )
        abstention_correct = abstained
    return {
        "citation_precision": round(precision, 4),
        "citation_recall": round(recall, 4),
        "citation_f1": round(f1, 4),
        "answer_exact": normalized == gold_normalized and bool(normalized),
        "answer_contains_gold": bool(gold_normalized) and gold_normalized in normalized,
        "answer_f1": round(token_f1(answer, query["gold_answer"]), 4),
        # Long reconstructions bury a short paraphrase in detail; token F1
        # punishes that. Fact recall is the primary signal for those tasks.
        "fact_recall": round(len(matched) / len(facts), 4) if facts else None,
        "facts_missing": [fact for fact in facts if fact not in matched],
        "choice_correct": choice_correct,
        "abstention_correct": abstention_correct,
    }


# -- runner ----------------------------------------------------------------


def already_done(path: Path) -> set[tuple[str, str, str, str, int]]:
    done: set[tuple[str, str, str, str, int]] = set()
    if not path.exists():
        return done
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            record = json.loads(line)
        except json.JSONDecodeError:
            continue
        if "error" in record and record["error"]:
            continue
        done.add(
            (
                record.get("query_id", ""),
                record.get("arm", ""),
                record.get("pack", ""),
                record.get("reasoning_effort", ""),
                int(record.get("sample", 0)),
            )
        )
    return done


def run(args: argparse.Namespace) -> int:
    queries = load_queries(Path(args.queries))
    if args.limit:
        queries = queries[: args.limit]
    packs = PACK_NAMES if args.ladder else (args.pack,)
    arms = [arm.strip() for arm in args.arms.split(",") if arm.strip()]
    unknown = set(arms) - {"zero", "base", "cf", "rag"}
    if unknown:
        raise SystemExit(f"unknown arms: {sorted(unknown)}")

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    if args.fresh and out.exists():
        out.unlink()
    done = already_done(out)

    jobs: list[tuple[str, str, dict[str, Any], int, int]] = []
    base_cache: dict[str, list[dict[str, Any]]] = {}
    cf_cache: dict[str, list[dict[str, Any]]] = {}
    for pack in packs:
        if "base" in arms or "rag" in arms:
            base_cache[pack] = load_pack(pack)
        if "cf" in arms:
            cf_cache[pack] = load_pack(pack, counterfactual=True)
        for arm in arms:
            for query in queries:
                for sample in range(args.samples):
                    key = (query["id"], arm, pack, args.reasoning_effort, sample)
                    if key in done:
                        continue
                    if arm == "zero":
                        tokens = 200
                    elif arm == "rag":
                        tokens = args.rag_tokens
                    elif arm == "cf":
                        tokens = pack_tokens(pack, counterfactual=True)
                    else:
                        tokens = pack_tokens(pack)
                    jobs.append((pack, arm, query, tokens, sample))

    print(
        f"[bench] {len(jobs)} requests "
        f"({len(queries)} queries x {len(arms)} arms x {len(packs)} packs "
        f"x {args.samples} samples, {len(done)} already done)",
        file=sys.stderr,
    )
    if args.dry_run:
        for pack, arm, query, tokens, sample in jobs:
            print(
                f"  {pack:6s} {arm:5s} {query['id']:10s} s{sample} ~{tokens:,} input tokens"
            )
        print(f"[bench] total ~{sum(t for *_, t, _ in jobs):,} input tokens", file=sys.stderr)
        return 0

    client = SubqClient()
    archives: dict[tuple[str, str], str] = {}
    retrievers: dict[str, Any] = {}
    for pack, arm, query, tokens, sample in jobs:
        if arm in ("zero", "rag"):
            archive = ""
        else:
            key = (pack, arm)
            if key not in archives:
                records = cf_cache[pack] if arm == "cf" else base_cache[pack]
                archives[key] = render(records)
            archive = archives[key]
        if arm == "rag":
            if pack not in retrievers:
                retrievers[pack] = make_retriever(
                    args.retriever, base_cache[pack], pack
                )
            archive = render(
                retrieve(
                    retrievers[pack],
                    base_cache[pack],
                    query["query"],
                    args.rag_tokens,
                    args.rag_k,
                )
            )

        messages = build_messages(SYSTEM_PROMPT, archive, query["query"])
        started = time.time()
        try:
            response = client.chat(
                messages,
                reasoning_effort=args.reasoning_effort,
                max_tokens=args.max_tokens,
                input_tokens=tokens,
                prompt_cache_key=f"{pack}:{arm}",
                seed=_seed(query["id"], arm, sample),
                metadata={
                    "run": out.name,
                    "query": query["id"],
                    "arm": arm,
                    "pack": pack,
                    "sample": str(sample),
                },
            )
        except Exception as exc:  # noqa: BLE001 - a long run must survive one bad request
            record = {
                "query_id": query["id"],
                "arm": arm,
                "pack": pack,
                "sample": sample,
                "reasoning_effort": args.reasoning_effort,
                "error": f"{type(exc).__name__}: {exc}",
                "timestamp": _timestamp(),
            }
            _append(out, record)
            print(f"[bench] FAIL {pack} {arm} {query['id']}: {exc}", file=sys.stderr)
            continue

        latency = time.time() - started
        answer = message_text(response) or ""
        citations = extract_citations(answer)
        usage = response.get("usage") or {}
        record = {
            "query_id": query["id"],
            "category": query.get("category"),
            "arm": arm,
            "pack": pack,
            "sample": sample,
            "retriever": args.retriever if arm == "rag" else None,
            "model": SAVANT_MODEL,
            "reasoning_effort": args.reasoning_effort,
            "input_tokens_planned": tokens,
            "prompt_tokens": usage.get("prompt_tokens"),
            "cached_tokens": cached_tokens(response),
            "completion_tokens": usage.get("completion_tokens"),
            "latency_s": round(latency, 2),
            "reasoning_chars": len(reasoning_text(response)),
            "answer": answer,
            "citations": citations,
            "gold_citations": query["gold_citations"],
            **score_answer(answer, citations, query),
            "timestamp": _timestamp(),
            "error": None,
        }
        _append(out, record)
        print(
            f"[bench] {pack:6s} {arm:5s} {query['id']:10s} "
            f"{latency:6.1f}s cit_r={record['citation_recall']:.2f} f1={record['answer_f1']:.2f}",
            file=sys.stderr,
        )

    summarize(out)
    return 0


def _timestamp() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def _seed(*parts: str | int) -> int:
    """Stable 32-bit sampling seed for a benchmark cell."""
    joined = "|".join(str(part) for part in parts)
    return int(hashlib.sha256(joined.encode()).hexdigest()[:8], 16)


def _append(path: Path, record: dict[str, Any]) -> None:
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False) + "\n")


def summarize(path: Path) -> None:
    records = []
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            record = json.loads(line)
        except json.JSONDecodeError:
            continue
        if not record.get("error"):
            records.append(record)
    if not records:
        return
    grouped: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for record in records:
        grouped.setdefault((record["arm"], record["pack"]), []).append(record)
    print("[bench] summary (arm, pack): n, citation recall, answer F1, mean cached", file=sys.stderr)
    for (arm, pack), rows in sorted(grouped.items()):
        n = len(rows)
        facts = [r["fact_recall"] for r in rows if r.get("fact_recall") is not None]
        fact_text = f" facts={sum(facts)/len(facts):.3f}" if facts else ""
        choices = [r["choice_correct"] for r in rows if r.get("choice_correct") is not None]
        choice_text = f" choice={sum(choices)/len(choices):.3f} (n={len(choices)})" if choices else ""
        abstentions = [r["abstention_correct"] for r in rows if r.get("abstention_correct") is not None]
        abstention_text = f" abstain={sum(abstentions)/len(abstentions):.2f}" if abstentions else ""
        print(
            f"  {arm:5s} {pack:6s} n={n:4d} "
            f"cit_r={sum(r['citation_recall'] for r in rows)/n:.3f} "
            f"f1={sum(r['answer_f1'] for r in rows)/n:.3f}{fact_text}{choice_text}{abstention_text} "
            f"cached={sum(r['cached_tokens'] for r in rows)/n:,.0f}",
            file=sys.stderr,
        )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--queries", default=str(QUERIES / "seed.jsonl"))
    parser.add_argument("--limit", type=int, default=0, help="cap the number of queries")
    parser.add_argument("--pack", default="3500k", help="benchmark pack or topic slice name")
    parser.add_argument("--ladder", action="store_true", help="run every pack")
    parser.add_argument("--arms", default="zero,base", help="zero,base,cf,rag")
    parser.add_argument("--reasoning-effort", default="high", choices=("low", "high", "max"))
    parser.add_argument("--samples", type=int, default=1, help="repeats per cell (noise control)")
    parser.add_argument("--max-tokens", type=int, default=16_000)
    parser.add_argument("--rag-tokens", type=int, default=100_000)
    parser.add_argument("--rag-k", type=int, default=None)
    parser.add_argument(
        "--retriever", default="bm25", choices=("bm25", "dense", "hybrid")
    )
    parser.add_argument("--out", default=str(RESULTS / "run.jsonl"))
    parser.add_argument("--fresh", action="store_true", help="truncate the output first")
    parser.add_argument("--dry-run", action="store_true")
    return run(parser.parse_args(argv))


if __name__ == "__main__":
    raise SystemExit(main())
