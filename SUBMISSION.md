# The Human Archive

**Macro-scale AI archaeology over Mediterranean and Near Eastern antiquity.**

The Human Archive holds a deterministically tagged 3.5M-token corpus of ancient
texts in attention at once. It is built for *indirect tradition*: reconstructing
lost arguments, testing hypotheses on fragmentary scrolls, and correlating
records across civilizations. Every claim it makes is tied to a
`[DOC_ID:SECTION]` citation and audited by a second model before it is shown.

**Judge in two minutes:** `cd web && npm run dev` → `/city` → follow the case
brief → erase Plato's books → open one changed line → scroll to the comparison.

---

## The City That Forgot Plato

`/city` is the entry's playable case. Plato's books vanish; you are the
archivist deciding what Athens can honestly carve about him. You open exact
passages, remove a tempting One-and-Dyad clue that turns out to be Pythagoras,
and erase the four Platonic works in the archive. A second whole-archive Savant
1.4 run rebuilds the plaque from what survives, and every line opens both
versions. The case records 3,092,187 and 3,015,145 actual prompt tokens, an
audit pass that flags its own Pythagorean misattribution, and a four-question
long-context vs BM25 comparison reported honestly: a tie on reference recall
(0.667 each) at low effort, with long context producing fewer unsupported
citations (1 vs 3); at high effort the same conditions give **0.778 vs 0.667**
with **0 vs 2** unsupported citations, the difference being the multi-document
question.
The repository's frozen Distributed Evidence Challenge - five questions built
for dispersed evidence - is the stronger long-context result: **0.564** citation
recall native at 3.5M vs **0.400** hybrid retrieval (n=3). Full case write-up:
`research/plato/city/README.md`.

Screenshots for the post: `docs/screenshots/01-city-opening.jpeg`,
`02-one-and-dyad-pythagoras.jpeg`, `03-plaque-after-erasure.jpeg`,
`04-long-context-comparison.jpeg`, `05-audit.jpeg`.


## 1. Why this exists

Character-level epigraphy is a different problem. We are not trying to read
individual strokes on a surface. We are asking what a model can do when
hundreds of ancient documents are in context simultaneously: connect a lacunose
Stoic column to a parallel argument elsewhere, test whether an eclipse omen
matches an observed record, and say exactly which passages it used.

SubQ Savant 1.4's 4M-token window makes that a direct question instead of a
retrieval pipeline.

## 2. The archive

| Slice | Tokens (3.5M pack) | Source |
|---|---:|---|
| Perseus English | 2,395,004 | `PerseusDL/canonical-greekLit`, `canonical-latinLit` (TEI) |
| Oracc / SAAo English | 598,774 | SAAo HTML text pages (JSON exports have no English) |
| Greek witnesses | 499,209 | `First1KGreek`, Perseus `perseus-grc` |
| PHerc. 1667 | 6,916 | arXiv 2606.29085v2 transcription + translation |
| **Total** | **3,499,903** | 34,343 sections |

Design rules:

- Every section renders as `[DOC_ID:SECTION] text`.
- Document IDs are neutral (`PER-TLG0061-001-ENG1`, `ORA-SAA-08-P240140`) and
  never contain entity names, so the counterfactual arm cannot leak through a
  citation tag.
- Loci are unique within a document (repeated TEI labels get `#2`, `#3`).
- Packs are nested: 100K ⊂ 500K ⊂ 1.5M ⊂ 3.5M. The ladder is a pure
  context-length ablation and reuses provider prefix caches.
- Documents are interleaved by a stable hash, not lexicographic order, so one
  sub-collection cannot consume a source's entire budget.

## 3. The Lost Library Lab

Four controls separate in-context reading from pretraining memorization:

1. **Zero-context ablation** — the same prompt with an empty archive. Measures
   what the weights already know.
2. **Counterfactual entity swap** — a clone of every pack in which 25 historical
   figures, cities and treatises are consistently renamed (case-preserving,
   single-pass, collision-checked against the corpus). Memorized answers fail;
   in-context reading survives.
3. **RAG baseline** — BM25 over the same pack, top passages under a 100K-token
   budget. Shows where native long context beats retrieval.
4. **Savant scaling ladder** — identical queries at 100K, 500K, 1.5M and 3.5M
   with evidence present at every rung, so the measurement is dilution
   resistance rather than retrieval luck.

Metrics: citation precision/recall against gold tags, fact recall against
checkable gold facts (the primary metric for long reconstructions), token F1,
cached tokens and latency. Each cell is sampled n=3.

## 4. Results (corpus r3, 7 queries, n=3)

| Arm | Citation recall | Fact recall | Mean latency |
|---|---:|---:|---:|
| base (3.5M, n=45) | 0.891 | 0.883 | 73.7s |
| counterfactual (3.5M, n=45) | 0.863 | 0.850 | 74.6s |
| RAG BM25 (100K, n=45) | 0.567 | 0.581 | 13.0s |
| zero-context (n=45) | 0.000 | 0.177 | 2.9s |

Scaling ladder (base):

| Pack | Citation recall | Fact recall |
|---|---:|---:|
| 100K | 0.900 | 0.958 |
| 500K | 0.933 | 0.979 |
| 1.5M | 0.967 | 0.958 |
| 3.5M | 0.900 | 0.958 |

Calibration: a `3800k` rung (3.8M proxy tokens) was added without changing the
3.5M packs. One Q-0001 run recorded **3,356,198 actual prompt tokens** (the
proxy overestimates by ~11%), 1,511s cold, citation recall 1.00 and fact recall
0.80. That exercises the 4M window near its top without altering the benchmark.
(The measurement was taken on the r3 revision; r4 differs by ~7K tokens of
papyrus text.)

### Distributed evidence

Five frozen questions whose evidence spans distant documents, three samples per
arm: native **0.564** citation recall / **0.736** fact recall, counterfactual
0.480 / 0.681, hybrid retrieval 0.400 / 0.542. Native leads on grounding but
abstains least reliably (0.33 on the unanswerable question). On three narrower
extension questions retrieval matched or beat native (0.833 vs 0.667). The
defensible claim is therefore routing by task type - whole-archive reading for
synthesis, retrieval for targeted lookup - not universal superiority.

What the numbers say:

- **The counterfactual control holds.** Renaming every entity leaves fact
  recall at 0.940 (vs 0.896 base). The model is reading the archive.
- **Zero-context collapses.** No citations, fact recall 0.125. The answers are
  not memorized.
- **Native context beats every RAG variant.** Retriever ablation at n=1 per
  query (citation recall / fact recall): BM25 0.54/0.63, dense
  (`bge-small-en-v1.5`) 0.55/0.72, hybrid RRF 0.69/0.70, versus native 0.94/0.90.
  Dense and hybrid retrieve better than BM25, and hybrid is the strongest
  baseline, but none closes the gap on multi-hop reconstruction.
- **The per-query gap is the real story.** On the multi-column reconstruction
  (Q-0001) native context cites every gold column while BM25 cites none and
  hybrid one third; on a single-document question (Q-0008) every RAG variant
  matches it.
- **The ladder is flat.** 35× more context does not degrade grounded reading.

## 5. Dual-model citation gate

Savant's citations and verbatim passages are passed to SubQ Snap 1.3. Snap
returns two typed decisions per citation: a `noul` probability (does the passage
fail to support the claim?) and a `score` over
unsupported / partial / supported. The UI shows a badge:

- green: support ≥ 0.8 and normalized score ≥ 0.75
- amber: support ≥ 0.5
- red: otherwise, or the cited tag does not exist in the pack

The flagship PHerc. 1667 investigation resolves 11/11 citations with minimum
support 0.81.

### The hypothesis ledger

Every gated investigation is also a ledger entry with a proposition, a status
(`supported`, `contested`, `unresolved`), per-citation support, and the
citations that could not be resolved. The ledger is exposed at `/hypotheses`.
Discovery tools feed it: a parallel-passage finder and an author-attribution
ranker built on TEI author metadata propose candidate hypotheses, and the Snap
audit accepts or rejects them. Of nine entries, three are supported, two
contested and four unresolved. The rejection rate is the point: retrieval
similarity proposes, the audit disposes.

## 6. Engineering notes worth knowing

- **Chat Completions only**, pinned model IDs, no `temperature`,
  `reasoning_effort ∈ {low, high, max}`, `max_tokens ≥ 16000`.
- **Prefix caching is best-effort.** At 3.5M an identical repeat request cached
  3,122,688 tokens and fell from 2,156s to 123.6s; at small sizes it is
  intermittent. Requests carry a stable `prompt_cache_key` per (pack, arm) and
  a per-cell `seed`, and every run records `cached_tokens`.
- **One 3.5M request at a time** against the 5M concurrent-token limit, with
  full-jitter backoff (429s carry no `Retry-After`).
- **Snap quirk:** `/systemone` ignores `input`; context must go in `state`.
- Web routes are Node runtime with Fluid Compute, never Edge. The corpus stays
  server-side; the browser sends only a query string.

## 7. Limitations

- Nine queries, one pack size for the four-arm matrix, n=5 for base/cf and n=1
  for dense/hybrid retrieval. This is an early signal, not a final paper. The
  main matrix and ladder are on corpus r4; the retriever ablation and LOC-R are
  on r3.
- Blind held-out reconstruction (LOC-R) is a negative result so far: with one
  PHerc. 1667 column removed, the model cited the neighboring columns correctly
  (recall 1.00) but recovered almost none of that column's specific claims. A
  mismatch control with the adjacent columns also removed scored the same.
  This bounds the claim: the system reconstructs from surviving text; it does
  not predict a missing column's content.
- Token counts use a public-tokenizer proxy with headroom, not SubQ's tokenizer.
- Author attribution from embedding parallels is not stable: the same
  PHerc. 1667 column ranks Plato first with `bge-small` (English), Josephus and
  Epictetus with multilingual E5, and Lucian/Plutarch with multilingual E5 on
  the English translation alone. The multilingual model does place a Josephus
  passage with Josephus, so the instability comes from the fragmentary target,
  not a broken model. We treat attribution as hypothesis generation, not
  evidence.
- The citation gate is a heuristic: Snap can be confidently wrong.
- Dense and hybrid retrieval were run at n=1 per query; BM25 has n=3.
- PHerc. Paris 4's transcription is not in the corpus yet.

## 8. Reproducing

```bash
python scripts/build_corpus.py fetch       # + manual Oracc/Vesuvius downloads
python scripts/fetch_oracc.py
python scripts/extract_vesuvius.py
python scripts/build_corpus.py pack
python scripts/build_corpus.py counterfactual
python scripts/validate_queries.py benchmarks/queries/*.jsonl
python scripts/run_benchmarks.py --pack 3500k --arms zero,base,cf,rag --samples 3 \
  --reasoning-effort low --out benchmarks/results/matrix-3500k-r3.jsonl
python scripts/run_benchmarks.py --queries benchmarks/queries/ladder.jsonl --ladder \
  --arms base --samples 3 --reasoning-effort low --out benchmarks/results/ladder-r3.jsonl
python scripts/report_benchmarks.py benchmarks/results/*-r3.jsonl
```

## 9. Data and licenses

Repository code is MIT. Datasets keep their own licenses; see
`DATA_LICENSES.md` and the per-pack manifests.
