# The Human Archive

**Read a whole ancient library at once, cite every claim, and keep the failures
where everyone can see them.**

A 3.5M-token archive of Greek, Latin, Assyrian and Herculaneum texts is held in
one SubQ Savant request for keyword-free inference. Every answer is tagged
`[DOC_ID:SECTION]`, and a second model audits each citation.

What makes it more than a demo:

- **It isn't memorization.** After every historical figure, city and treatise is
  renamed, fact recall holds (0.863/0.850 vs 0.891/0.883); with no archive it
  collapses (0.000/0.177).
- **It beats retrieval where it matters.** On distributed-evidence questions,
  native context averages 0.564 citation recall vs 0.400 for hybrid retrieval.
  On narrow lookup, retrieval wins, and we say so.
- **It audits itself.** One flagship is shown red because three of its 23
  citations do not exist. The hypothesis ledger keeps the rejected claims.
- **35x dilution, no collapse.** Citation recall stays 0.90-0.97 from 100K to
  3.5M on the scaling ladder.

Try it: <https://turbo-plateau-0yfetol-liv-929e.vercel.app?_vercel_share=YMFnwcbAFTyO6TCyDLIpJ1FRvwCtIilZ>

- `/lab` - the four-control benchmark
- `/workbench` - audited investigations and live queries
- `/hypotheses` - the evidence ledger
- `/discoveries` - 12 leads, each labelled by literature status
- `/coverage` - exactly what the archive contains
- `/city` - The City That Forgot Plato

Full write-up: [`SUBMISSION.md`](SUBMISSION.md) ·
[`PROJECT_REPORT.md`](PROJECT_REPORT.md) · Entry notes: [`ENTRY.md`](ENTRY.md).

## The City That Forgot Plato

`/city` is a playable archive case built for the Contextmaxxing Competition:
two whole-archive Savant runs reconstruct what the city can honestly say about
Plato before and after his books are erased, and every claim opens its exact
source passage. Pipeline and results: [`research/plato/city/README.md`](research/plato/city/README.md).

## Layout

```
data/
  raw/          source downloads (gitignored)
  interim/      normalized per-source JSONL (gitignored)
  packs/        nested 100K / 500K / 1.5M / 3.5M packs (gitignored, regenerable)
  manifests/    token counts, sha256, source mix, licenses (tracked)
scripts/
  subq_client.py    pinned models, parameter guards, token-budget queue
  smoke_test.py     Savant 1.4 chat + Snap 1.3 systemone reachability
  build_corpus.py   fetch -> extract -> tag -> pack -> manifest
  fetch_oracc.py    scrape English translations from SAAo HTML pages
  extract_vesuvius.py  PHerc. 1667 transcription from the arXiv source
  make_counterfactual.py  deterministic entity-swapped clone
  test_build_corpus.py    unit tests for packing and swapping
  run_benchmarks.py      four-arm benchmark runner (resumable)
  report_benchmarks.py   Markdown report from result JSONL
  citation_gate.py       Snap 1.3 audit of Savant citations
  find_parallels.py      parallel-passage search (bm25/dense, multilingual)
  build_author_index.py  doc_id -> author/work from TEI headers
  attribute_author.py    rank candidate authors from parallel evidence
  add_hypothesis.py      gate curated hypotheses into the ledger
  attribute_to_hypothesis.py  feed an attribution ranking into the ledger
  build_ledger.py        merge flagships + curated into web/data/hypotheses.json
  build_catalog.py       catalogue the full 158M-token Greek/Latin corpus
  build_shelf.py         select whole works into a 4M-window "shelf"
  route.py               retrieval-first, escalate-to-native routing
  citation_quality.py    ALCE-style citation quality + atomic fact precision
  export_dossier.py      Markdown dossier for one hypothesis
  build_discoveries.py   leads from whole-shelf collation
benchmarks/
  queries/      indirect-tradition questions with gold citations
  results/      per-arm runs (zero-context, base, counterfactual, RAG, ladder)
web/            Next.js + Tailwind UI (Node runtime only, never Edge)
```

## Quickstart

```bash
cp .env.example .env          # add SUBQ_API_KEY
python -m pip install -r requirements.txt
python scripts/smoke_test.py
```

## SubQ rules (enforced in `scripts/subq_client.py`)

- Chat Completions (`POST /v1/chat/completions`) only, never the Responses API.
- Pinned model IDs: `subq-savant-1.4`, `subq-snap-1.3`.
- `temperature` is never sent (only `1` is accepted).
- `reasoning_effort` is `low` | `high` | `max`; `none` is rejected locally.
- `max_tokens` is omitted or `>= 16000`; `max_completion_tokens` is never sent.
- No request mixes tool calling with structured JSON output.
- Streams must end with `data: [DONE]` or the client raises.
- Concurrent input tokens are capped (default 5M); 429/5xx retry with
  full-jitter exponential backoff.

### Snap `/systemone` (pinned against the live API)

- `input` is accepted but **ignored** by Snap 1.3; put context in `state`
  (a JSON object that is serialized into the prompt).
- `questions` is an object of typed decisions:
  `{"label": {"type": "noul", "instructions": ...}}` or
  `{"label": {"type": "score", "instructions": ..., "criteria": [level, ...]}}`
  (at least 2 criteria levels).
- Answers come back under `answers`: `noul` is a probability in [0, 1],
  `score` is the expected level plus `probabilities` and `confidence`.
- Calibrated on the eclipse corpus: a clearly supported claim gets
  `noul=0.012`, a clearly unsupported one `noul=0.976`.

## Corpus

| Slice | Target | Source | License |
|---|---|---|---|
| English Perseus | ~2.4M | `PerseusDL/canonical-greekLit`, `canonical-latinLit` (TEI) | CC BY-SA 4.0 |
| Neo-Assyrian English | ~0.6M | `arvicco/nabu` aligned translations, Oracc HTML | per project |
| Greek witnesses | ~0.5M | `First1KGreek`, Perseus `perseus-grc` | per text |
| Vesuvius | ~15K | `PHerc. 1667`, `PHerc. Paris. 4` transcriptions | VC terms |

Packs are nested: the 100K pack is an exact prefix of the 500K pack, and so on.
That makes context length the only variable in the scaling ladder and reuses
provider prefix caches.

### Fetching

```bash
python scripts/build_corpus.py fetch
```

That clones the public git sources. Oracc HTML and Vesuvius Challenge
transcriptions are downloaded manually into `data/raw/oracc/` and
`data/raw/vesuvius/` (see `data/raw/README.md`).

### Building

```bash
python scripts/build_corpus.py pack
python scripts/build_corpus.py counterfactual
python scripts/build_corpus.py verify
```

Every section renders as `[DOC_ID:SECTION] text`. Document IDs are neutral
(`PER-TLG0012-001-ENG`, `SAA-04-012`) and never contain entity names, so the
counterfactual arm cannot leak its answer through a citation tag.

## Benchmarks

Queries live in `benchmarks/queries/seed.jsonl`; results are resumable JSONL,
one record per (query, arm, pack).

```bash
# cost estimate only
python scripts/run_benchmarks.py --pack 3500k --arms zero,base,cf,rag --dry-run

# scaling ladder, base arm
python scripts/run_benchmarks.py --ladder --arms base --out benchmarks/results/ladder.jsonl
```

Arms: `zero` (no archive), `base` (full pack), `cf` (counterfactual clone),
`rag` (retrieved passages under `--rag-tokens`; `--retriever bm25|dense|hybrid`,
dense uses `bge-small-en-v1.5` with cached embeddings).
