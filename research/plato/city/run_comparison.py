#!/usr/bin/env python3
"""Long-context vs retrieval comparison for THE CITY THAT FORGOT PLATO.

Same model (subq-savant-1.4), same four questions, same JSON output format:

  long  one request with the whole surviving archive (Plato's works excluded)
  short BM25-selected passages from the same surviving archive, 10K-token
        budget per question, using the repository's own retriever

Reference evidence for each question was verified by hand before the run and
is recorded in questions.jsonl. Scores compare correct source attribution,
coverage of the verified evidence, and unsupported citations.

    python research/plato/city/run_comparison.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from pipeline import (
    DATA,
    HERE,
    SYSTEM,
    ask_savant,
    load_records,
    partition,
    passages_of,
    render,
    write_json,
)

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts"))

from run_benchmarks import BM25, retrieve  # noqa: E402
from subq_client import SubqClient, estimate_tokens  # noqa: E402

OUTPUT = DATA / "comparison.json"
SHORT_BUDGET_PER_QUESTION = 10_000
HIGHER_IS_BETTER = "Higher reference recall is better; lower unsupported citations is better."

QUERY_TEMPLATE = """Answer each question using only the <archive>. Cite the exact tag [DOC_ID:SECTION] of every passage you use, copied character for character from the archive. Never abbreviate a document id: PER-TLG0004-001-ENG2 is not PER-TLG0004-ENG2. If the archive cannot answer a question, say "not in this archive" and cite nothing.

Questions:
{questions}

Return JSON only, no code fences:
{{"answers":[{{"question_id":"Q1","answer":"short answer","citations":["DOC_ID:SECTION"],"can_answer":true}}]}}"""


def load_questions() -> list[dict]:
    return [
        json.loads(line)
        for line in (HERE / "questions.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def parse_answers(text: str) -> dict:
    from pipeline import parse_json_object

    try:
        return parse_json_object(text)
    except ValueError:
        return {"answers": [], "parse_error": text[:500]}


def score(answers: list[dict], questions: list[dict], available: set[str]) -> dict:
    by_id = {q["id"]: q for q in questions}
    rows = []
    for answer in answers:
        qid = str(answer.get("question_id") or "")
        question = by_id.get(qid)
        if not question:
            continue
        citations = [str(c).strip() for c in (answer.get("citations") or [])]
        valid = [c for c in citations if c in available]
        invalid = [c for c in citations if c not in available]
        reference = question.get("reference_ids") or []
        context = question.get("context_ids") or []
        acceptable = set(reference) | set(context)
        forbidden = set(question.get("forbidden_ids") or [])
        hit = [c for c in valid if c in reference]
        unsupported = [c for c in valid if c not in acceptable]
        answer_text = str(answer.get("answer") or "")
        row = {
            "question_id": qid,
            "type": question["type"],
            "answer": answer_text,
            "citations": citations,
            "valid_citations": valid,
            "invalid_citations": invalid,
            "reference_ids": reference,
            "reference_hits": hit,
            "reference_recall": (len(hit) / len(reference)) if reference else None,
            "unsupported_citations": unsupported,
            "can_answer": answer.get("can_answer"),
        }
        if question["type"] == "attribution":
            row["correct_attribution"] = bool(
                "pythagoras" in answer_text.casefold() and "PER-TLG0004-001-ENG2:8.1.25" in valid
            )
        if question["type"] == "unresolved":
            refusal = any(
                marker in answer_text.casefold()
                for marker in ("not in this archive", "cannot", "no testimony", "does not", "unknown")
            )
            cited_forbidden = [c for c in valid if c in forbidden]
            row["correct_refusal"] = bool(refusal and not cited_forbidden)
            row["cited_catalogue_title_as_lecture"] = cited_forbidden
        rows.append(row)

    scored = [r for r in rows if r["reference_recall"] is not None]
    return {
        "answers": rows,
        "aggregate": {
            "questions_answered": len(rows),
            "mean_reference_recall": (
                round(sum(r["reference_recall"] for r in scored) / len(scored), 3) if scored else None
            ),
            "total_unsupported_citations": sum(len(r["unsupported_citations"]) for r in rows),
            "total_invalid_citations": sum(len(r["invalid_citations"]) for r in rows),
            "correct_attribution_Q1": next((r.get("correct_attribution") for r in rows if r["question_id"] == "Q1"), None),
            "correct_refusal_Q3": next((r.get("correct_refusal") for r in rows if r["question_id"] == "Q3"), None),
        },
    }


def run_condition(name: str, archive: str, available: set[str], questions: list[dict], effort: str) -> dict:
    question_block = json.dumps(
        [{"id": q["id"], "question": q["question"]} for q in questions], indent=2
    )
    query = QUERY_TEMPLATE.format(questions=question_block)
    result = ask_savant(
        SubqClient(max_retries=0),
        archive,
        query,
        input_tokens=estimate_tokens(archive) + estimate_tokens(query) + 64,
        effort=effort,
        max_tokens=32_000,
        cache_key=f"city:comparison:{name}",
        metadata={"case": "city-that-forgot-plato", "run": f"comparison-{name}"},
    )
    answer = result.pop("content")
    parsed = parse_answers(answer)
    scored = score(parsed.get("answers") or [], questions, available)
    return {
        "condition": name,
        "recorded": True,
        "model": result["model"],
        "reasoning_effort": result["reasoning_effort"],
        "elapsed_seconds": result["elapsed_seconds"],
        "usage": result["usage"],
        "cached_tokens": result["cached_tokens"],
        "available_passages": len(available),
        "raw_answer": answer,
        "scores": scored,
    }


def main() -> int:
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--effort", default="low", choices=("low", "high", "max"))
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()
    output: Path = args.output

    questions = load_questions()
    records = load_records()
    _, surviving = partition(records)
    passages = passages_of(surviving)
    archive_long = render(surviving)

    retriever = BM25([r["text"] for r in surviving])
    selected: list[dict] = []
    seen: set[str] = set()
    retrieval: dict[str, dict] = {}
    for question in questions:
        hits = retrieve(
            retriever, surviving, question["question"], SHORT_BUDGET_PER_QUESTION, None
        )
        ids = [f"{r['doc_id']}:{r['section']}" for r in hits]
        reference = set(question.get("reference_ids") or [])
        retrieval[question["id"]] = {
            "selected": ids,
            "reference_retrieved": sorted(reference & set(ids)),
            "reference_missed": sorted(reference - set(ids)),
            "tokens": sum(int(r.get("tokens", 0)) for r in hits),
        }
        for record in hits:
            key = f"{record['doc_id']}:{record['section']}"
            if key not in seen:
                seen.add(key)
                selected.append(record)

    archive_short = render(selected)
    available_short = {f"{r['doc_id']}:{r['section']}" for r in selected}

    settings = {
        "model": "subq-savant-1.4",
        "effort": args.effort,
        "questions": len(questions),
        "surviving_sections": len(surviving),
        "surviving_tokens_proxy_estimate": sum(int(r.get("tokens", 0)) for r in surviving),
        "short_budget_per_question": SHORT_BUDGET_PER_QUESTION,
        "short_selected_passages": len(selected),
        "short_tokens_proxy_estimate": sum(int(r.get("tokens", 0)) for r in selected),
        "retriever": "BM25 (scripts/run_benchmarks.py, k1=1.5, b=0.75)",
        "reproduction": "python research/plato/city/run_comparison.py",
        "note": (
            "The model, questions and JSON output format are identical in both "
            "conditions; only the context differs. Reference ids were verified "
            "by hand before the run (questions.jsonl)."
        ),
    }

    long_run = run_condition("long", archive_long, set(passages), questions, args.effort)
    short_run = run_condition("short", archive_short, available_short, questions, args.effort)

    payload = {
        "settings": settings,
        "retrieval": retrieval,
        "long": long_run,
        "short": short_run,
    }
    write_json(output, payload)

    lines = [
        "# Long context vs retrieval",
        "",
        f"- model: `{settings['model']}`, effort `{settings['effort']}`, {settings['questions']} questions",
        f"- long condition: {settings['surviving_sections']:,} sections, "
        f"{settings['surviving_tokens_proxy_estimate']:,} proxy tokens (estimate)",
        f"- short condition: BM25, {SHORT_BUDGET_PER_QUESTION:,} tokens per question, "
        f"{settings['short_selected_passages']} unique passages, "
        f"{settings['short_tokens_proxy_estimate']:,} proxy tokens (estimate)",
        f"- {HIGHER_IS_BETTER}",
        "",
        "| Question | Type | Long recall | Short recall | Long unsupported | Short unsupported |",
        "|---|---|---:|---:|---:|---:|",
    ]
    for question in questions:
        qid = question["id"]
        long_row = next((r for r in long_run["scores"]["answers"] if r["question_id"] == qid), {})
        short_row = next((r for r in short_run["scores"]["answers"] if r["question_id"] == qid), {})
        fmt = lambda value: "n/a" if value is None else f"{value:.2f}"
        lines.append(
            f"| {qid} | {question['type']} | {fmt(long_row.get('reference_recall'))} | "
            f"{fmt(short_row.get('reference_recall'))} | {len(long_row.get('unsupported_citations') or [])} | "
            f"{len(short_row.get('unsupported_citations') or [])} |"
        )
    lines += [
        "",
        "## Aggregate",
        "",
        f"- long: {json.dumps(long_run['scores']['aggregate'])}",
        f"- short: {json.dumps(short_run['scores']['aggregate'])}",
        "",
        "## Retrieval coverage",
        "",
    ]
    for qid, info in retrieval.items():
        lines.append(
            f"- {qid}: retrieved {len(info['selected'])} passages; reference retrieved "
            f"{info['reference_retrieved']}; missed {info['reference_missed']}"
        )
    (output.with_suffix(".md")).write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
