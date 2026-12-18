#!/usr/bin/env python3
"""Run the two Savant reconstructions and the audit for THE CITY THAT FORGOT PLATO.

    python research/plato/city/run_case.py before   # full archive, Plato present
    python research/plato/city/run_case.py after    # same question, Plato excluded
    python research/plato/city/run_case.py review   # audit the surviving claims
    python research/plato/city/run_case.py all      # all three, in order

Every run is one request over the whole eligible archive. Outputs are saved in
research/plato/city/data/ with the exact corpus, token counts, usage and
elapsed time. Passage ids and quotes are validated against the stored source.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from pipeline import (
    DATA,
    QUERY,
    REVIEW_QUERY,
    ROOT,
    ask_savant,
    corpus_meta,
    is_plato,
    load_records,
    parse_json_object,
    partition,
    passages_of,
    render,
    validate_evidence,
    validate_findings,
    write_json,
)

sys.path.insert(0, str(ROOT / "scripts"))
from subq_client import SubqClient, estimate_tokens  # noqa: E402


def run(mode: str, effort: str, max_tokens: int) -> dict:
    records = load_records()
    all_records, surviving = partition(records)
    if mode == "before":
        eligible = all_records
        excluded = None
        cache_key = "city:before-erasure"
    elif mode in ("after", "review"):
        eligible = surviving
        excluded = [r for r in all_records if is_plato(r)]
        cache_key = "city:surviving"
    else:
        raise SystemExit(f"unknown mode {mode}")

    archive = render(eligible)
    passages = passages_of(eligible)
    query = QUERY
    if mode == "review":
        after_path = DATA / "after.json"
        if not after_path.exists():
            raise SystemExit("run `after` before `review`")
        after = json.loads(after_path.read_text(encoding="utf-8"))
        slim = [
            {
                "slot": f["slot"],
                "claim": f["claim"],
                "status": f["status"],
                "evidence": [
                    {"passage_id": e["passage_id"], "person_discussed": e["person_discussed"]}
                    for e in f["evidence"]
                ],
                "explanation": f["explanation"],
            }
            for f in after["findings"]
        ]
        query = REVIEW_QUERY.format(findings=json.dumps(slim, indent=2, ensure_ascii=False))

    input_tokens = sum(int(r.get("tokens", 0)) for r in eligible) + estimate_tokens(query) + 64
    result = ask_savant(
        SubqClient(max_retries=0),
        archive,
        query,
        input_tokens=input_tokens,
        effort=effort,
        max_tokens=max_tokens,
        cache_key=cache_key,
        metadata={"case": "city-that-forgot-plato", "run": mode},
    )
    answer = result.pop("content")
    payload = {
        "mode": mode,
        "recorded": True,
        "label": f"Recorded Savant run - {mode}",
        "model": result["model"],
        "reasoning_effort": result["reasoning_effort"],
        "max_tokens": result["max_tokens"],
        "corpus": corpus_meta(eligible, excluded),
        "elapsed_seconds": result["elapsed_seconds"],
        "usage": result["usage"],
        "cached_tokens": result["cached_tokens"],
        "reasoning_chars": result["reasoning_chars"],
        "raw_answer": answer,
    }

    try:
        parsed = parse_json_object(answer)
    except ValueError as exc:
        payload["parse_error"] = str(exc)
        write_json(DATA / f"{mode}.json", payload)
        raise SystemExit(f"could not parse Savant answer: {exc}") from exc

    if mode == "review":
        reviews = []
        rejected = []
        for raw in parsed.get("reviews") or []:
            kept, dropped = validate_evidence(raw.get("evidence"), passages)
            rejected.extend(dropped)
            reviews.append(
                {
                    "slot": str(raw.get("slot") or ""),
                    "verdict": str(raw.get("verdict") or "unresolved"),
                    "problem": raw.get("problem"),
                    "evidence": kept,
                    "correction": raw.get("correction"),
                }
            )
        payload["reviews"] = reviews
        payload["rejected_evidence"] = rejected
        payload["overall"] = parsed.get("overall")
    else:
        findings, rejected, central = validate_findings(parsed, passages)
        payload["findings"] = findings
        payload["rejected_evidence"] = rejected
        payload["central_question"] = central

    write_json(DATA / f"{mode}.json", payload)
    print(
        f"[{mode}] prompt={payload['usage'].get('prompt_tokens')} "
        f"cached={payload['cached_tokens']} elapsed={payload['elapsed_seconds']}s "
        f"rejected={len(payload['rejected_evidence'])}"
    )
    return payload


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("before", "after", "review", "all"))
    parser.add_argument("--effort", default="high", choices=("low", "high", "max"))
    parser.add_argument("--max-tokens", type=int, default=64_000)
    args = parser.parse_args()
    modes = ("before", "after", "review") if args.mode == "all" else (args.mode,)
    for mode in modes:
        run(mode, args.effort, args.max_tokens)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
