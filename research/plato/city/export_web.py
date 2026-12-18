#!/usr/bin/env python3
"""Assemble the recorded case for the web experience.

Reads the validated Savant runs (before/after/review) and the comparison,
resolves every passage id against the stored pack, and writes
``web/data/city/case.json``. Nothing here invents evidence: passages whose ids
do not resolve are dropped with a warning.

    python research/plato/city/export_web.py
"""

from __future__ import annotations

import difflib
import json
from datetime import date

from pipeline import (
    DATA,
    HERE,
    ROOT,
    load_metadata,
    load_records,
    passage_meta,
    partition,
    passages_of,
)

WEB_DATA = ROOT / "web" / "data" / "city" / "case.json"

SLOT_TITLES = {
    "will": "The will",
    "academy": "The Academy",
    "disciples": "The circle",
    "birth": "The birth story",
    "soul": "The soul",
    "goal": "The goal of philosophy",
    "unwritten": "The unwritten question",
    "one_dyad": "The One and the Dyad",
    "other": "Other testimony",
}

PLACES = [
    {
        "id": "academy",
        "name": "The Academy",
        "epigraph": "The garden where the school outlived the man.",
        "slots": ["will", "academy", "disciples"],
    },
    {
        "id": "marketplace",
        "name": "The Marketplace",
        "epigraph": "Where Athens repeats what it has heard about Plato.",
        "slots": ["birth", "soul", "goal"],
    },
    {
        "id": "archive",
        "name": "The Archive",
        "epigraph": "The shelves where the testimony is kept - and questioned.",
        "slots": ["unwritten", "one_dyad", "other"],
    },
]

LEAD = {
    "title": "The One and the Dyad",
    "citation": "PER-TLG0004-001-ENG2:8.1.25",
    "context_citation": "PER-TLG0004-001-ENG2:8.1.1",
    "claim": (
        "A later source says the first principle is the One, and that the "
        "indefinite Dyad is its material. Could this be the doctrine Plato "
        "never wrote down?"
    ),
    "reveal": (
        "The passage never names Plato. Diogenes places it in book 8 of the "
        "Lives - the life of Pythagoras - and the book opens by naming "
        "Pythagoras as its subject (8.1.1). The attribution belongs to "
        "Pythagoras, not Plato."
    ),
    "caveat": (
        "This finding applies to this passage. It does not settle the broader "
        "historical debate about Plato's unwritten teachings, which rests on "
        "Aristotle and first-generation Academy testimony that is not in this "
        "archive."
    ),
}


def load(name: str) -> dict:
    return json.loads((DATA / name).read_text(encoding="utf-8"))


def key_evidence(finding: dict | None) -> list[str]:
    if not finding:
        return []
    return [e["passage_id"] for e in finding.get("evidence") or []]


def classify(before: dict | None, after: dict | None) -> str:
    if before and not after:
        return "lost"
    if after and not before:
        return "new"
    if not before and not after:
        return "unresolved"
    assert before and after
    if after.get("status") == "disputed" and before.get("status") != "disputed":
        return "disputed"
    if after.get("status") == "later_testimony" and before.get("status") != "later_testimony":
        return "later_testimony"
    if before.get("status") == "direct_text" and after.get("status") in ("unresolved", "unsupported", "inference"):
        return "lost"
    if not after.get("evidence") and before.get("evidence"):
        return "lost"
    similarity = difflib.SequenceMatcher(
        None, before.get("claim", "").lower(), after.get("claim", "").lower()
    ).ratio()
    if after.get("status") == before.get("status") and similarity >= 0.35:
        return "survived"
    if after.get("status") == "unresolved" and before.get("status") == "unresolved":
        return "unresolved"
    return "changed"


OUTCOME_ORDER = ["survived", "later_testimony", "disputed", "lost", "changed", "new", "unresolved"]

# The plaque leads with what changed; the summary strip keeps OUTCOME_ORDER.
DISPLAY_ORDER = ["later_testimony", "disputed", "lost", "changed", "survived", "new", "unresolved"]


def main() -> int:
    before = load("before.json")
    after = load("after.json")
    review = load("review.json") if (DATA / "review.json").exists() else None
    comparison = load("comparison.json") if (DATA / "comparison.json").exists() else None

    records = load_records()
    all_passages = passages_of(records)
    _, surviving = partition(records)
    surviving_passages = passages_of(surviving)
    catalog, chronology = load_metadata()

    # -- match findings by slot --------------------------------------------
    def by_slot(run: dict) -> dict[str, dict]:
        out: dict[str, dict] = {}
        for finding in run.get("findings") or []:
            out.setdefault(finding["slot"], finding)
        return out

    before_slots = by_slot(before)
    after_slots = by_slot(after)
    slots = [slot for slot in SLOT_TITLES if slot in before_slots or slot in after_slots]
    changes = []
    for slot in slots:
        outcome = classify(before_slots.get(slot), after_slots.get(slot))
        changes.append(
            {
                "slot": slot,
                "title": SLOT_TITLES[slot],
                "outcome": outcome,
                "before": before_slots.get(slot),
                "after": after_slots.get(slot),
            }
        )
    changes.sort(key=lambda c: OUTCOME_ORDER.index(c["outcome"]))
    summary = {outcome: sum(1 for c in changes if c["outcome"] == outcome) for outcome in OUTCOME_ORDER}

    # -- resolve passages ---------------------------------------------------
    wanted: set[str] = {LEAD["citation"], LEAD["context_citation"]}
    for run in (before, after, review or {}):
        for finding in run.get("findings") or []:
            wanted.update(key_evidence(finding))
        for item in run.get("reviews") or []:
            wanted.update(key_evidence(item))
    if comparison:
        for condition in ("long", "short"):
            for answer in comparison[condition]["scores"].get("answers") or []:
                wanted.update(answer.get("valid_citations") or [])
    wanted.update({"PER-TLG0004-001-ENG2:3.1.86"})

    passages: dict[str, dict] = {}
    missing = []
    for citation in sorted(wanted):
        text = all_passages.get(citation)
        if text is None:
            missing.append(citation)
            continue
        doc_id, _, section = citation.partition(":")
        passages[citation] = {
            "citation": citation,
            "doc_id": doc_id,
            "section": section,
            "text": text,
            "survives_erasure": citation in surviving_passages,
            **passage_meta(doc_id, catalog, chronology),
        }
    if missing:
        print(f"WARNING: dropped unresolvable passages: {missing}")

    # Evidence the erasure removed or replaced, per change. A claim that only
    # looks stable because the model repeated itself is downgraded when every
    # passage behind it was removed and nothing new was cited.
    for change in changes:
        before_ids = key_evidence(change["before"])
        after_ids = key_evidence(change["after"])
        change["before_removed"] = [pid for pid in before_ids if pid not in surviving_passages]
        change["after_added"] = [pid for pid in after_ids if pid not in before_ids]
        if not after_ids and before_ids:
            change["evidence_shift"] = "lost"
        elif change["before_removed"] and change["after_added"]:
            change["evidence_shift"] = "replaced"
        elif change["before_removed"] and set(before_ids).isdisjoint(after_ids):
            change["evidence_shift"] = "replaced"
        elif change["before_removed"]:
            change["evidence_shift"] = "narrowed"
        elif change["after_added"]:
            change["evidence_shift"] = "gained"
        else:
            change["evidence_shift"] = "same"
        if change["outcome"] == "survived" and change["evidence_shift"] == "lost":
            change["outcome"] = "lost"
    changes.sort(key=lambda c: DISPLAY_ORDER.index(c["outcome"]))
    summary = {outcome: sum(1 for c in changes if c["outcome"] == outcome) for outcome in OUTCOME_ORDER}

    excluded = [r for r in records if "TLG0059" in r["doc_id"]]
    excluded_works: dict[str, dict] = {}
    for record in excluded:
        entry = excluded_works.setdefault(
            record["doc_id"],
            {
                "doc_id": record["doc_id"],
                "title": (catalog.get(record["doc_id"]) or {}).get("title") or record["doc_id"],
                "sections": 0,
                "tokens": 0,
            },
        )
        entry["sections"] += 1
        entry["tokens"] += int(record.get("tokens", 0))

    comparison_out = None
    comparison_high_out = None
    if comparison:
        questions = [
            json.loads(line)
            for line in (HERE / "questions.jsonl").read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        long_scores = comparison["long"]["scores"]
        short_scores = comparison["short"]["scores"]

        def row(scores: dict, qid: str) -> dict:
            return next((a for a in scores.get("answers") or [] if a["question_id"] == qid), {})

        diffs = []
        for question in questions:
            qid = question["id"]
            long_row, short_row = row(long_scores, qid), row(short_scores, qid)
            long_recall = long_row.get("reference_recall")
            short_recall = short_row.get("reference_recall")
            if long_recall is not None and short_recall is not None:
                diff = round(long_recall - short_recall, 3)
            else:
                diff = None
            diffs.append(
                {
                    "id": qid,
                    "type": question["type"],
                    "question": question["question"],
                    "note": question.get("note"),
                    "reference_ids": question.get("reference_ids") or [],
                    "long": long_row,
                    "short": short_row,
                    "recall_difference": diff,
                    "retrieval": comparison.get("retrieval", {}).get(qid),
                }
            )
        supported = [d for d in diffs if d["recall_difference"] is not None and d["recall_difference"] > 0]
        highlight = max(supported, key=lambda d: d["recall_difference"]) if supported else None
        comparison_out = {
            "settings": comparison["settings"],
            "questions": diffs,
            "long_aggregate": long_scores.get("aggregate"),
            "short_aggregate": short_scores.get("aggregate"),
            "highlight_question": highlight["id"] if highlight else None,
            "observed_difference": (
                f"{highlight['id']}: reference recall {highlight['long'].get('reference_recall'):.2f} long-context "
                f"vs {highlight['short'].get('reference_recall'):.2f} retrieval"
                if highlight
                else "No positive recall difference was observed; the demo reports the tie or failure as it is."
            ),
        }

        # A second, high-effort run of the same two conditions is kept alongside
        # the pre-registered low-effort one; neither replaces the other.
        high_path = DATA / "comparison-high.json"
        if high_path.exists():
            high = json.loads(high_path.read_text(encoding="utf-8"))
            high_long = high["long"]["scores"]
            high_short = high["short"]["scores"]
            high_diffs = []
            for question in questions:
                qid = question["id"]
                long_recall = row(high_long, qid).get("reference_recall")
                short_recall = row(high_short, qid).get("reference_recall")
                if long_recall is not None and short_recall is not None:
                    high_diffs.append((qid, long_recall, short_recall))
            best = max(high_diffs, key=lambda item: item[1] - item[2]) if high_diffs else None
            comparison_high_out = {
                "effort": high["settings"]["effort"],
                "long_aggregate": high_long.get("aggregate"),
                "short_aggregate": high_short.get("aggregate"),
                "observed_difference": (
                    f"{best[0]}: reference recall {best[1]:.2f} long-context vs {best[2]:.2f} retrieval"
                    if best and best[1] > best[2]
                    else "No positive recall difference was observed."
                ),
            }

    corpus = {
        "before": {
            "sections": before["corpus"]["sections"],
            "tokens_proxy_estimate": before["corpus"]["tokens_proxy_estimate"],
            "prompt_tokens": (before.get("usage") or {}).get("prompt_tokens"),
            "elapsed_seconds": before.get("elapsed_seconds"),
        },
        "after": {
            "sections": after["corpus"]["sections"],
            "tokens_proxy_estimate": after["corpus"]["tokens_proxy_estimate"],
            "prompt_tokens": (after.get("usage") or {}).get("prompt_tokens"),
            "elapsed_seconds": after.get("elapsed_seconds"),
            "excluded_sections": after["corpus"].get("excluded", {}).get("sections"),
            "excluded_tokens_proxy_estimate": after["corpus"].get("excluded", {}).get("tokens_proxy_estimate"),
            "exclusion_rule": after["corpus"].get("exclusion_rule"),
        },
    }

    payload = {
        "meta": {
            "title": "THE CITY THAT FORGOT PLATO",
            "subtitle": "An archive case for the Contextmaxxing Competition",
            "built": date.today().isoformat(),
            "model": before.get("model"),
            "recorded": True,
            "label": "Recorded Savant runs. Playback is labelled; the live follow-up field calls Savant.",
            "corpus": corpus,
            "usage_note": (
                "tokens_proxy_estimate is the repository's estimate, not a tokenizer count. "
                "prompt_tokens is what the API actually reported."
            ),
        },
        "passages": passages,
        "excluded_works": list(excluded_works.values()),
        "before": {
            "findings": before.get("findings") or [],
            "central_question": before.get("central_question"),
            "elapsed_seconds": before.get("elapsed_seconds"),
            "prompt_tokens": (before.get("usage") or {}).get("prompt_tokens"),
        },
        "after": {
            "findings": after.get("findings") or [],
            "central_question": after.get("central_question"),
            "elapsed_seconds": after.get("elapsed_seconds"),
            "prompt_tokens": (after.get("usage") or {}).get("prompt_tokens"),
        },
        "changes": changes,
        "summary": summary,
        "places": PLACES,
        "lead": LEAD,
        "review": review,
        "comparison": comparison_out,
        "comparison_high": comparison_high_out,
        "rejected_evidence": (before.get("rejected_evidence") or []) + (after.get("rejected_evidence") or []),
    }
    WEB_DATA.parent.mkdir(parents=True, exist_ok=True)
    WEB_DATA.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {WEB_DATA.relative_to(ROOT)}")
    print(f"passages={len(passages)} changes={json.dumps(summary)}")
    if comparison_out:
        print(f"comparison: {comparison_out['observed_difference']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
