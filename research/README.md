# Research index

Everything produced in the discovery/research phase, in reading order.

## Reports

- `PHASE1_REPORT.md` - the Phase 1-6 report: findings, ranked results, what
  failed and why, API usage.
- `FOUNDER_REPORT.md` - the founder-facing report: what was discovered, what
  was not, and what is uncertain.
- `TEN_OUT_OF_TEN.md` - full assessment against the literature (HELMET,
  LongBench v2, FActScore, ALCE, LaRA, Ithaca, Apollo Restore, papyrology
  usability) with a prioritized roadmap.

## Investigations

- `investigation_a/` - cross-author parallel sweep over the 3.5M archive
  (`cross_author_sweep.py`, `CANDIDATES.md`, `candidates.json`, `FINDINGS.md`).
- `investigation_b/FINDINGS.md` - indirect witnesses for Heraclitus and
  Chrysippus in the actual archive.
- `doxography/` - whole-shelf source collation (`run_doxography.py`,
  `result.json`, `result-gated.json`, `result-cross-compiler.json`) and the
  developed case `EMPEDOCLES.md`.
- `plato/` - Plato source inventory (`INVENTORY.md`), the investigation
  (`REAL_PLATO.md`) and the interactive prototype (`index.html`,
  `build_prototype.py`).
- `distributed_evidence/` - the Distributed Evidence Challenge:
  `questions.jsonl` (frozen), `RESULTS.md`, raw result files, `analysis.json`,
  `gate_analysis.json`, `quality-de05.json`.

## Tools written for research

- `gate_candidate.py` - gate any claim against archive citations.
- `../scripts/build_catalog.py` - catalogue the full corpus.
- `../scripts/build_shelf.py` - select a shelf of whole works.
- `../scripts/route.py` - retrieval-first, escalate-to-native routing.
- `../scripts/citation_quality.py` - ALCE-style citation quality and atomic
  fact precision.
- `../scripts/export_dossier.py` - Markdown dossier export.

## Standing rules

- Similarity is not contact; embedding parallels are hypotheses only.
- No claim of novelty without a documented literature search.
- Every citation resolves or is visibly rejected.
- Failed hypotheses stay in the ledger.
