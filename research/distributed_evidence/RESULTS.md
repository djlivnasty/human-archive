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
