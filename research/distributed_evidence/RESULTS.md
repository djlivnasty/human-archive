# Distributed Evidence Challenge - pilot results

**Corpus:** r4, 3.5M proxy tokens (hash `f3681cc1…`)
**Questions:** 5 frozen in `questions.jsonl` (DE-01…DE-05; DE-05 is unanswerable)
**Samples:** 1 per question per arm (this is a pilot, not a final measurement)
**Raw results:** `results.jsonl`, `results-rag-bm25.jsonl`,
`results-rag-dense.jsonl`, `results-rag-hybrid.jsonl`

## Aggregate

| Arm | Context | Citation recall | Fact recall | Abstention |
|---|---|---:|---:|---:|
| zero | none | 0.000 | 0.083 | 0.00 |
| base | 100K | 0.000 | 0.188 | 1.00 |
| base | 500K | 0.067 | 0.354 | 1.00 |
| base | 1.5M | 0.347 | 0.708 | 1.00 |
| base | 3.5M | **0.540** | 0.500 | 1.00 |
| RAG BM25 | 100K retrieved | 0.067 | 0.271 | 1.00 |
| RAG dense | 100K retrieved | 0.267 | 0.479 | 1.00 |
| RAG hybrid | 100K retrieved | 0.333 | 0.542 | 0.00 |

## Per-question citation recall (native arms)

| Question | 100K | 500K | 1.5M | 3.5M |
|---|---:|---:|---:|---:|
| DE-01 substitute king vs scapegoat | 0.00 | 0.00 | 0.00 | **1.00** |
| DE-02 eclipse explanation vs ritual | 0.00 | 0.33 | 0.67 | **1.00** |
| DE-03 PHerc. 1667 and Chrysippus | 0.00 | 0.00 | 0.67 | 0.00 |
| DE-04 Plato vs Aristocreon | 0.00 | 0.00 | 0.40 | 0.20 |
| DE-05 unanswerable title | 0.00 | 0.00 | 0.00 | 0.50 |

## n=3 rerun (December 14, 2026)

Same frozen five questions, three samples per cell. Raw: `results-n3.jsonl`,
`results-hybrid-n3.jsonl`.

| Arm | Citation recall | Fact recall | Abstention |
|---|---:|---:|---:|
| native 3.5M | **0.564** | **0.736** | 0.33 |
| counterfactual 3.5M | 0.480 | 0.681 | 1.00 |
| hybrid retrieval | 0.400 | 0.542 | 1.00 |

Per-question citation recall (native / cf / hybrid):

| Question | Native | CF | Hybrid |
|---|---:|---:|---:|
| DE-01 substitute king | 1.00 | 0.89 | 0.33 |
| DE-02 eclipse | 0.89 | 0.67 | 0.67 |
| DE-03 Chrysippus | 0.33 | 0.44 | **1.00** |
| DE-04 Plato vs Aristocreon | 0.27 | 0.07 | 0.00 |
| DE-05 unanswerable | 0.33 | 0.33 | 0.00 |

What changes with proper sampling:

1. Native still leads, but the n=1 margin over retrieval was optimistic:
   0.564 vs 0.400, not 0.54 vs 0.33. The direction holds.
2. The counterfactual drop is larger here than in the main matrix
   (0.564 → 0.480, about 15%), so some pretraining contribution exists on
   these questions. It still beats hybrid.
3. Native abstention is a real weakness: it declined the unanswerable question
   in only 1 of 3 samples. CF and hybrid declined every time.
4. Hybrid wins DE-03 decisively (1.00 vs 0.33): the earlier counterexample is
   stable, not noise.
5. Variance is large (DE-03 native: 0.33, 0.67, 0.00). Per-question claims need
   many samples; the arm-level claim is the only reliable one.

## Extension set (December 14, 2026)

Three additional validated questions (DE-06 Anaximander's earth, DE-07 Empedocles's
death, DE-08 Hesperus/Phosphorus), one sample per cell. Raw:
`results-extension.jsonl`, `results-extension-hybrid.jsonl`.

| Arm | Citation recall | Fact recall |
|---|---:|---:|
| native 3.5M | 0.667 | 1.000 |
| counterfactual | 0.667 | 0.833 |
| hybrid retrieval | **0.833** | 1.000 |

These questions are narrower (a named conflict with specific citation pairs),
and retrieval is at least as good on them. Combined with the frozen five, the
pattern across all eight questions is: native long context wins on broad
multi-document synthesis, retrieval is competitive or better on targeted
lookup. That is the routing argument, not a winner-take-all one.

## Key findings

1. **This is the first benchmark where the full window is necessary.** Unlike
   the earlier ladder (where evidence was present at every rung and results
   were flat), citation recall rises monotonically 0.00 → 0.07 → 0.35 → 0.54
   from 100K to 3.5M. These questions genuinely require dispersed evidence.
2. **Native long context beats every retrieval baseline on citation recall**
   (0.54 vs 0.07 BM25, 0.27 dense, 0.33 hybrid). Hybrid retrieval matches native
   on fact recall (0.542 vs 0.500), so the retrieval baseline is strong, not
   strawman.
3. **Context can also hurt.** DE-03 scores 0.67 at 1.5M but 0.00 at 3.5M: more
   distractor material pulled it away from the right witnesses. Aggregate gains
   hide per-question regressions.
4. **Abstention works natively and fails for hybrid retrieval**: the native arms
   correctly declined DE-05 at every rung; hybrid answered anyway.
5. **Zero-context is not competitive** (0.000 citation recall, 0.083 fact
   recall).

## Limitations

- n=1 per question per arm; no uncertainty estimate. Differences of one
  question are noise-level.
- Five questions, authored by the system builder, not independently reviewed.
- The unanswerable question is scored by keyword-based abstention, a coarse
  check.
- Retrieval arms use a 100K-token budget at 3.5M, so they are not given the
  whole archive by design.
- No multi-step/agentic retrieval arm yet.

## What would make it a real benchmark

Multiple samples per cell, 15-25 independently reviewed questions, a
human-adjudicated answer rubric, and an agentic retrieval arm.

## Citation-format normalization (post hoc, December 14, 2026)

Two long-context runs cited the right passages without the source prefix
(`TLG0004-001-ENG2:8.2.69` instead of `PER-TLG0004-001-ENG2:8.2.69`). The frozen
prompt does not force the prefix, so the raw metric scored a formatting miss as
an evidence miss. `scripts/normalize_citations.py` repairs a tag only when
exactly one real archive tag matches it; the answer text and gold citations are
untouched. Full table: `CITATION_NORMALIZATION.md`.

| Arm | n | Raw citation recall | Normalized citation recall |
|---|---:|---:|---:|
| native 3.5M | 18 | 0.581 | **0.637** |
| counterfactual 3.5M | 18 | 0.511 | 0.511 |
| hybrid retrieval | 18 | 0.472 | 0.472 |

The extension set changes most: native 0.667 raw → **1.000** normalized, versus
hybrid 0.833. The earlier line that retrieval was "at least as good" on that set
was a formatting artifact on DE-07. Across all eight questions, normalized
native citation recall is ahead on five, tied on two (DE-06, DE-08) and behind
on one (DE-03: 0.33 native vs 1.00 hybrid). The routing argument survives; the
tie does not. Caveats: the repair is post hoc, the extension set is n=1, and
DE-05 is an abstention question where citation recall is not the right metric.
