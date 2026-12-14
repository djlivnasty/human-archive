#!/usr/bin/env python3
"""Self-Route prototype: retrieval first, escalate to the full archive on doubt.

Stage 1: hybrid retrieval over the pack, answer under a token budget.
Stage 2: if that answer declines or lacks citations, re-run the same question
against the whole archive with Savant.

    python scripts/route.py --queries benchmarks/queries/seed.jsonl --query Q-0001

Writes research/routing/<query>.json. Development experiment, not confirmation.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from run_benchmarks import (
    SYSTEM_PROMPT,
    extract_citations,
    load_pack,
    make_retriever,
    render,
    retrieve,
)
from subq_client import SubqClient, build_messages, message_text

OUTPUT = ROOT / "research" / "routing"
DECLINE = (
    "insufficient",
    "cannot determine",
    "can't determine",
    "cannot answer",
    "can't answer",
    "not in the archive",
    "no evidence",
    "does not contain",
    "does not support",
)


DECOMPOSE_SYSTEM = (
    "You plan research over a large archive. Split the question into at most three "
    "targeted sub-questions that can each be answered by searching the archive, and "
    "cover the whole question. Prefer sub-questions that name concrete entities, "
    "texts or passages over general ones. Return one sub-question per line, no numbering."
)
SYNTHESIZE_SYSTEM = (
    "You synthesize research. Combine the sub-answers into one answer to the original "
    "question. Keep every [DOC_ID:SECTION] citation attached to the claim it supported. "
    "Mark what is uncertain or missing. Do not invent citations."
)
ABSENCE = (
    "no evidence",
    "contains no",
    "does not contain",
    "nothing in the archive",
    "no testimony",
)


def claims_absence(answer: str) -> bool:
    lowered = answer.lower()
    return any(phrase in lowered for phrase in ABSENCE)


def decompose(client: SubqClient, question: str) -> list[str]:
    messages = [
        {"role": "system", "content": DECOMPOSE_SYSTEM},
        {"role": "user", "content": question},
    ]
    response = client.chat(messages, reasoning_effort="low", max_tokens=16_000)
    lines = [
        line.strip(" -•\t")
        for line in (message_text(response) or "").splitlines()
        if line.strip()
    ]
    return lines[:3]


def ask(client: SubqClient, archive: str, query: str, effort: str) -> dict:
    started = time.time()
    response = client.chat(
        build_messages(SYSTEM_PROMPT, archive, query),
        reasoning_effort=effort,
        max_tokens=64_000,
        input_tokens=max(1, len(archive) // 3),
        prompt_cache_key="route:shared",
    )
    answer = message_text(response) or ""
    return {
        "answer": answer,
        "citations": extract_citations(answer),
        "latency_s": round(time.time() - started, 1),
        "usage": response.get("usage"),
        "declined": any(phrase in answer.lower() for phrase in DECLINE),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--queries", required=True, type=Path)
    parser.add_argument("--query", required=True, help="query id")
    parser.add_argument("--pack", default="3500k")
    parser.add_argument("--rag-tokens", type=int, default=100_000)
    parser.add_argument("--effort", default="low", choices=("low", "high", "max"))
    parser.add_argument(
        "--decompose",
        action="store_true",
        help="split into sub-questions, answer each natively, then synthesize",
    )
    args = parser.parse_args(argv)

    queries = [
        json.loads(line)
        for line in args.queries.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    query = next((item for item in queries if item["id"] == args.query), None)
    if query is None:
        raise SystemExit(f"unknown query {args.query}")

    records = load_pack(args.pack)
    client = SubqClient()

    if args.decompose:
        sub_questions = decompose(client, query["query"])
        archive = render(records)
        sub_answers = []
        for sub in sub_questions:
            result = ask(client, archive, sub, args.effort)
            sub_answers.append({"question": sub, **result})
        combined = "\n\n".join(
            f"Sub-question: {item['question']}\nAnswer: {item['answer']}"
            for item in sub_answers
        )
        synthesis = client.chat(
            [
                {"role": "system", "content": SYNTHESIZE_SYSTEM},
                {
                    "role": "user",
                    "content": f"Original question: {query['query']}\n\n{combined}",
                },
            ],
            reasoning_effort=args.effort,
            max_tokens=64_000,
        )
        answer = message_text(synthesis) or ""
        # A synthesis may assert absence while a sub-answer found evidence.
        reconciled = None
        if claims_absence(answer) and any(item["citations"] for item in sub_answers):
            guard = (
                f"Original question: {query['query']}\n\n{combined}\n\n"
                "Instruction: at least one sub-answer cites evidence relevant to the "
                "question. Do not claim that the archive contains no evidence. Reconcile "
                "the sub-answers: state exactly what is evidenced (with citations), what "
                "is only inferred, and what is missing."
            )
            retry = client.chat(
                [
                    {"role": "system", "content": SYNTHESIZE_SYSTEM},
                    {"role": "user", "content": guard},
                ],
                reasoning_effort=args.effort,
                max_tokens=64_000,
            )
            reconciled = message_text(retry) or ""
            answer = reconciled
        payload = {
            "query_id": args.query,
            "pack": args.pack,
            "mode": "decompose",
            "sub_questions": sub_questions,
            "sub_answers": sub_answers,
            "answer": answer,
            "reconciled": reconciled is not None,
            "citations": extract_citations(answer),
        }
        OUTPUT.mkdir(parents=True, exist_ok=True)
        path = OUTPUT / f"{args.query}-decompose.json"
        path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"{args.query}: decomposed into {len(sub_questions)} sub-questions, "
              f"{len(payload['citations'])} citations in the synthesis -> {path}")
        return 0

    retriever = make_retriever("hybrid", records, args.pack)
    selected = retrieve(retriever, records, query["query"], args.rag_tokens, None)
    stage_a = ask(client, render(selected), query["query"], args.effort)

    result = {
        "query_id": args.query,
        "pack": args.pack,
        "rag_sections": len(selected),
        "stage_a_retrieval": stage_a,
        "escalated": False,
    }
    if stage_a["declined"] or not stage_a["citations"]:
        result["escalated"] = True
        result["stage_b_native"] = ask(
            client, render(records), query["query"], args.effort
        )

    OUTPUT.mkdir(parents=True, exist_ok=True)
    path = OUTPUT / f"{args.query}.json"
    path.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    stage = "escalated" if result["escalated"] else "retrieval only"
    print(f"{args.query}: {stage} | A latency {stage_a['latency_s']}s "
          f"citations {len(stage_a['citations'])}")
    if result["escalated"]:
        stage_b = result["stage_b_native"]
        print(f"  B latency {stage_b['latency_s']}s citations {len(stage_b['citations'])}")
    print(f"wrote {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
