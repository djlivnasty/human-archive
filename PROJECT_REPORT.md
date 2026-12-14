# The Human Archive — Full Project Report

**Date:** December 11, 2026
**Contest:** SubQ Contextmaxxing Competition (deadline December 15, 2026, 11:59 p.m. PT)
**Repository:** local, staged (107 files); public push pending
**Deployment:** https://turbo-plateau-0yfetol-liv-929e.vercel.app (Vercel Authentication on)

---

## 1. Executive summary

The Human Archive is a macro-scale AI archaeology platform built around a
deterministically tagged **3.5M-token corpus** of Mediterranean and Near Eastern
antiquity, held in a single SubQ Savant request. It is designed for *indirect
tradition*: reconstructing arguments from fragmentary texts, correlating records
across civilizations, and auditing every claim against its sources.

What was built and measured:

- A four-slice corpus (Perseus English, Oracc/SAAo English, Greek witnesses,
  PHerc. 1667) with neutral `[DOC_ID:SECTION]` tags, nested 100K→3.5M packs,
  counterfactual entity-swapped clones, and unique citation loci.
- The **Lost Library Lab**, a four-control benchmark: zero-context ablation,
  counterfactual entity swap, RAG baseline (BM25 / dense / hybrid), and a
  scaling ladder.
- A **dual-model citation gate** in which SubQ Snap 1.3 audits each Savant
  citation and produces a grounding badge.
- A **hypothesis ledger** that records claims as explicitly labelled
  interpretations with status, confidence and unresolved citations.
- Discovery tools: parallel-passage search and author attribution from TEI
  metadata, plus a feedback loop that turns rankings into gated hypotheses.
- A deployed Next.js application with the archive, benchmark dashboard,
  workbench flagships and ledger.

Headline result on the final corpus (r4, 9 queries, n=5): native 3.5M context
scores **0.891 citation recall / 0.883 fact recall**, the counterfactual clone
**0.863 / 0.850**, RAG **0.567 / 0.581**, and zero-context **0.000 / 0.177**.
The scaling ladder is flat from 100K to 3.5M.

---

## 2. Thesis and positioning

Character-level epigraphy asks how to read individual strokes on a surface.
This project asks what a model can do when hundreds of ancient documents are in
context at once. The 4M-token window makes that a direct question rather than a
retrieval pipeline.

The platform is positioned as the **scholarly layer above a transcription**:
once text is recovered, the archive can identify, connect, reconstruct and
audit. It is not an ink-detection or unwrapping system, and the report is
explicit about that boundary.

---

## 3. Architecture and repository

```
data/
  raw/          source downloads (gitignored)
  interim/      normalized per-source JSONL (gitignored)
  packs/        nested packs + counterfactual clones (gitignored)
  topics/       curated topic slices (gitignored)
  cache/        embedding caches (gitignored)
  staging/      curated texts awaiting the next rebuild (tracked)
  manifests/    token counts, hashes, author index (tracked)
scripts/        corpus, benchmarks, gate, ledger, discovery tools
benchmarks/     queries, results, report
web/            Next.js 16.5.1 + React 19 + Tailwind 4 application
```

Key API rules are enforced in `scripts/subq_client.py` and mirrored in
`web/lib/subq.ts`: Chat Completions only, pinned model IDs, no `temperature`,
validated `reasoning_effort`, `max_tokens >= 16000`, no tool/structured-output
mixing, streams must end with `data: [DONE]`, and a 5M concurrent-token
semaphore with full-jitter retry.

---

## 4. Corpus

### 4.1 Sources and final composition (r4, 3.5M pack)

| Slice | Tokens | Source |
|---|---:|---|
| Perseus English | 2,395,004 | `PerseusDL/canonical-greekLit`, `canonical-latinLit` (TEI, CC BY-SA 4.0) |
| Oracc / SAAo English | 598,774 | SAAo HTML text pages (CC BY-SA 3.0; JSON exports are CC0 and have no English) |
| Greek witnesses | 499,209 | `First1KGreek`, Perseus `perseus-grc` (per text) |
| PHerc. 1667 | 6,916 | arXiv 2606.29085v2 transcription + translation |
| **Total** | **3,499,903** | 34,343 sections |

The pack content hash is `f3681cc1…` (full sha256 in the manifest).

### 4.2 Construction pipeline

`scripts/build_corpus.py`: fetch → extract → normalize → dedupe → tag → pack →
manifest.

- TEI parsing with entity repair, apparatus/notes stripped, gaps rendered as
  `[...]`.
- CTS URN labels reduced to citation tails; oversized sections split at ~4K
  tokens.
- Neutral document IDs never contain entity names.
- Repeated labels are disambiguated (`choral.1#2`) so `[DOC:SECTION]` is unique.
- Documents are interleaved by a stable hash, avoiding lexicographic bias (which
  had made the Perseus English slice entirely Latin-authored).
- Packs are nested prefixes, enabling the scaling ladder and prefix-cache reuse.
- Counterfactual clone: 25 entities renamed consistently, case-preserving,
  single-pass, collision-checked against the corpus, within 0.12% of base tokens.

### 4.2.1 The Oracc slice

Oracc's official JSON exports contain no English translations. The solution was
to scrape 5,006 SAAo HTML text pages, extracting the `<p class="tr">` blocks:
4,990 texts with translations. Loci are normalized to be space-free.

### 4.2.2 The Vesuvius slice

The PHerc. 1667 diplomatic transcription, translation and philological notes
were extracted from the arXiv source bundle of 2606.29085. Version 2 (November
2026, the papyrologically revised text) is used. PHerc. Paris 4 Grand Prize
excerpts were later added to the workbench topic only, keeping the benchmark
pack frozen.

### 4.3 Topic slices

`data/topics/herculaneum.jsonl` is a ~1.5M-token curated slice (weighted
Herculaneum/Stoic keyword profile over whole documents) that always includes the
Vesuvius edition, plus the Paris 4 excerpts. It powers the live workbench
query bar.

### 4.4 Licensing

Code is MIT. Datasets keep their own licenses: Perseus CC BY-SA 4.0, Oracc JSON
CC0, SAAo translations CC BY-SA 3.0, First1KGreek per text, PHerc. 1667 under
arXiv's non-exclusive license (not redistributable without care), Paris 4
excerpts CC BY-NC 4.0. See `DATA_LICENSES.md`.

---

## 5. SubQ API findings

Pinned from the official documentation and live probes:

- **Savant 1.4** (`subq-savant-1.4`): 4M-token window, Chat Completions and
  Responses, always reasons, temperature fixed at 1. `reasoning_effort` is
  `low|high|max`; `none` is rejected. `max_tokens` includes reasoning and should
  be omitted or >16K.
- **Snap 1.3** (`subq-snap-1.3`): 384K context, Decisions API
  (`POST /v1/systemone`), question types `noul`, `choice`, `score`.
- **`prompt_cache_key`** (or `x-session-id`) improves prefix-cache hits; the
  benchmark now sends one per (pack, arm).
- **`seed`** gives best-effort determinism; used per benchmark cell.
- **`metadata`** echoes run/query tags back.
- **Rate limits:** Savant 250 req/min, 5M input tokens/min, 10 concurrent
  requests, 5M concurrent input. Separate pool from Snap. 429s carry no
  `Retry-After`.
- **Pricing:** Savant $0.10/1M input, $0.01 cached, $0.50 output; Snap
  $0.04/1M input, output free. The promotional window makes Savant free until
  December 13, 2026.
- **Streaming:** a stream that fails after the first chunk closes without an
  error event; `data: [DONE]` is the only completion signal.
- **Snap quirk (measured):** `/systemone` accepts but ignores `input`; context
  must go in `state`.

Measured caching: an identical 3.5M request cached 3,122,688 tokens and fell
from 2,156s to 123.6s. At small sizes caching is intermittent, so it is treated
as best-effort everywhere.

---

## 6. The Lost Library Lab

Four controls separate in-context reading from memorization:

1. **Zero-context ablation**: same prompt, empty archive.
2. **Counterfactual entity swap**: every figure, city and treatise renamed.
3. **RAG baseline**: BM25, dense (`bge-small-en-v1.5`), or hybrid RRF over the
   same pack under a 100K-token budget.
4. **Scaling ladder**: identical queries at 100K/500K/1.5M/3.5M with evidence
   present at every rung (dilution resistance).

Metrics: citation precision/recall against gold tags, fact recall against
checkable gold facts (primary for long reconstructions), token F1, cached
tokens, latency. Every query is validated so its gold citations exist in the
target pack and its gold facts occur in the cited passages.

Additional experiment: **LOC-R** (leave-one-column-out), both free-form and
candidate attribution, to test whether a missing PHerc. 1667 column can be
recovered from its neighbours.

---

## 7. Results

### 7.1 Main matrix (r4, 9 queries, n=5 = 45 samples per arm)

| Arm | Citation recall | Fact recall | Mean latency |
|---|---:|---:|---:|
| base (3.5M) | 0.891 | 0.883 | 73.7s |
| counterfactual (3.5M) | 0.863 | 0.850 | 74.6s |
| RAG BM25 (100K) | 0.567 | 0.581 | 13.0s |
| zero-context | 0.000 | 0.177 | 2.9s |

Interpretation: the counterfactual arm holds after renaming every entity, so
the answers are read from context; zero-context has no grounded citations; and
native long context substantially outperforms retrieval.

### 7.2 Scaling ladder (r4, base, n=6 per rung)

| Pack | Citation recall | Fact recall |
|---|---:|---:|
| 100K | 0.900 | 0.958 |
| 500K | 0.933 | 0.979 |
| 1.5M | 0.967 | 0.958 |
| 3.5M | 0.900 | 0.958 |

Flat across 35× dilution.

### 7.3 3.8M calibration

A `3800k` rung was added without changing the 3.5M packs. One run recorded
**3,356,198 actual prompt tokens** (the proxy overestimates by ~11%), 1,511s
cold, citation recall 1.00, fact recall 0.80. Measured on the r3 revision.

### 7.4 Retriever ablation (r3, n=1 per query, 7 queries)

| Retriever | Citation recall | Fact recall |
|---|---:|---:|
| BM25 | 0.540 | 0.632 |
| Dense (`bge-small`) | 0.548 | 0.721 |
| Hybrid RRF | 0.690 | 0.700 |

Dense and hybrid strengthen the RAG baseline; native context still leads.

### 7.5 LOC-R (negative control)

- Free-form reconstruction: true-context, mismatched-context and zero-context
  arms were indistinguishable on specific facts; only generic terms matched.
  Citation recall was 1.00 with true neighbours and 0.00 without them, so the
  model reads the neighbourhood but does not predict the missing column.
- Candidate attribution: it rejected statements that exist elsewhere in the
  archive (10/10 with context), but accuracy on the missing column's real
  claims was identical with and without the neighbours (0.667).

Conclusion: the system reconstructs from surviving text; it does not divine
lost text. This bounds the project's claims.

---

## 8. Citation gate and hypothesis ledger

The gate resolves each Savant `[DOC:SECTION]` against the pack, then asks Snap
a `noul` question ("does the passage support the claim?") and a `score`
question over unsupported/partial/supported. Badges: green if support ≥ 0.8 and
normalized score ≥ 0.75; amber if support ≥ 0.5; red otherwise or if the
citation does not resolve. The aggregate is green only if all citations are
strong, amber if at most a quarter are weak, red otherwise.

Flagships on r4:

| Investigation | Gate | Resolved | Min support |
|---|---|---|---:|
| PHerc. 1667: phronesis and human nature | green | 13/13 | 0.88 |
| Eclipse in Adar: substitute-king ritual | green | 8/8 | 0.99 |
| PHerc. 1667: goods, evils, happiness | green | 1/1 | 1.00 |
| Eclipse records: Greek vs Assyrian | red | 20/23 | 0.85 |

The ledger (`/hypotheses`) has **9 entries: 3 supported, 2 contested, 4
unresolved**. Curated and attribution-generated hypotheses are gated the same
way as flagship answers. The red entries are kept, not hidden.

---

## 9. Discovery tools

- `find_parallels.py`: parallel-passage search over the archive (BM25 or dense,
  English-only option, multilingual E5 option).
- `build_author_index.py`: 3,770 documents mapped to author/work from TEI
  headers (3,317 named).
- `attribute_author.py`: ranks candidate authors from parallel evidence.
- `attribute_to_hypothesis.py`: turns a ranking into a gated ledger entry.

Findings: a Plato passage correctly ranks Plato first; PHerc. 1667 col.16 ranks
Plato first with `bge-small` English, but Josephus/Epictetus with multilingual E5
and Lucian/Plutarch with multilingual E5 on the English translation alone. A
Josephus Greek passage ranks Josephus first under the multilingual model, so the
instability comes from the fragmentary target, not a broken model. Attribution
is therefore treated as hypothesis generation, not evidence.

---

## 10. Web application

Next.js 16.5.1, React 19, Tailwind 4, TypeScript. Routes: `/` (overview and
corpus stats), `/lab` (benchmark dashboard grouped by experiment revision),
`/workbench` (flagships, expandable citation passages, live query), `/hypotheses`
(evidence ledger), `/api/query` (SSE streaming), `/api/gate` (Snap audit).

All SubQ routes are Node runtime with Fluid Compute; never Edge. Live queries
are rate-limited per instance. The browser sends only a query string; archive
packs stay server-side. On the Hobby plan functions are capped at 300s, which
covers 1.0–1.5M live slices.

---

## 11. Engineering and reproducibility

- 31 Python tests: 15 corpus, 10 benchmark, 6 gate.
- `Makefile` encodes the pipeline order (packs → topics → LOC-R → validation →
  runs → report → web staging).
- Query validation checks citations against every pack and facts against the
  cited passages.
- Results are resumable JSONL keyed by (query, arm, pack, effort, sample).
- Superseded result revisions are archived rather than deleted.

---

## 12. Contest status

Requirements (Contextmaxxing, Dec 15, 11:59 p.m. PT):

| Requirement | Status |
|---|---|
| Built with Savant for core long-context work | done |
| Public repository with README explaining Savant use | README written; **push pending** |
| X post with repo link, demo, `@subquadratic`, `#BuiltWithSavant #contest` | **pending (needs account)** |
| Entry form | **pending (needs account)** |
| Eligibility (18+, not Quebec/Italy/Brazil/sanctioned region) | **to confirm** |

The project fits **Best Document Intelligence** and the Grand Prize categories.

---

## 13. Limitations

- Nine queries; one pack size for the four-arm matrix; n=5. An early signal.
- Token counts use a public-tokenizer proxy with headroom, not SubQ's tokenizer.
- The citation gate is a heuristic: Snap can be confidently wrong.
- Attribution from embedding parallels is unstable for fragmentary targets.
- LOC-R is negative; no lost-column recovery was demonstrated.
- The deployed app is protected by Vercel Authentication until changed.

---

## 14. Next steps

1. Provide git identity and push the staged repo to a public GitHub repository.
2. Post on X with screenshots/demo and submit the entry form.
3. Decide on public access for the deployed app.
4. Record the demo (`DEMO.md`).
5. Optional: independent annotation pass; larger query set; multilingual
   embedding improvements; more curated hypotheses.
