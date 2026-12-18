# THE CITY THAT FORGOT PLATO

A playable archive case for SubQ's Contextmaxxing Competition, built inside The
Human Archive.

> Plato's books have vanished. His enemies, students and biographers are still
> talking. How much of him can you recover?

You are an archivist in an imagined Athens. The city wants a plaque about
Plato, and the only honest question is: **what did Plato teach that he never
wrote down?** You visit the Academy, the Marketplace and the Archive, open the
exact passages, carve what survives into the plaque, and then erase Plato's
books and watch a second whole-archive Savant run reconstruct the plaque from
what is left.

Everything historical in the experience is drawn from the repository's real
corpus. The disappearance of Plato's books is the fiction; the passages are not.

## Quick start

The experience lives at `/city` in the existing Next.js app:

```bash
cd web
npm run dev
# open http://localhost:3000/city
```

Regenerate the recorded case and the comparison (needs `SUBQ_API_KEY` in the
repo-root `.env`):

```bash
make city
python research/plato/city/verify_case.py
```

`make city` runs the two whole-archive reconstructions, the audit, the
long-context vs retrieval comparison, and exports `web/data/city/case.json`.

## Corpus scope

The case runs on `data/packs/pack-3500k.jsonl`, the repository's flagship
archive: **34,343 sections, 3,499,903 proxy tokens** by the repository's
estimate. The estimate is not a tokenizer count; the API-reported counts are in
the recorded run files.

Works attributed to Plato in this archive are:

| Document | Work | Sections |
|---|---|---:|
| PER-TLG0059-023-ENG2 | Gorgias | 81 |
| PER-TLG0059-025-ENG2 | Hippias Major | 24 |
| PER-TLG0059-029-ENG2 | Cleitophon | 5 |
| PER-TLG0059-035-ENG2 | Epinomis | 20 |

**Exclusion rule for the surviving collection:** exclude every section whose
`doc_id` contains `TLG0059` (the TLG canon number for Plato), including works
whose authenticity is disputed (Cleitophon, Epinomis). Nothing else is removed.
That takes the archive to **34,213 sections, 3,418,720 proxy tokens**
(81,183 estimated tokens removed). The exact API prompt counts are recorded in
`data/before.json` and `data/after.json`.

The archive is a 3.5M-token sample of Mediterranean and Near Eastern antiquity
in English translation. It is not the complete Platonic corpus and not the
complete ancient testimony about Plato. Gaps are described as "not in this
archive", never as "did not exist".

## How Savant is used

Model: `subq-savant-1.4`, pinned. Chat Completions only; no `temperature`; the
rules live in `scripts/subq_client.py`. The API key is read server-side from the
repo-root `.env` (gitignored). It is never sent to the browser, and the exported
case data contains no credentials.

1. **Before the erasure** - one request with the full 3.5M archive in context
   and the question above. Savant returns structured findings: claim, status
   (`direct_text`, `later_testimony`, `inference`, `disputed`, `unresolved`,
   `unsupported`), evidence passage IDs, the person each passage actually
   discusses, conflicting testimony, and what remains unresolved.
2. **After the erasure** - the same question and schema, one request, with the
   TLG0059 works removed. The output is compared slot by slot with the first
   run.
3. **The audit** - a separate Savant request over the surviving archive asks for
   mistaken identities, multiple writers repeating one account, overlooked
   counterevidence, and conclusions that outrun their citations.
4. **The comparison** - the same model and four hand-verified questions under
   two conditions: the whole surviving archive, and BM25 passages from it under
   a 10K-token budget per question.
5. **The live field** - after the erasure the player can send a fresh question to
   Savant with the surviving archive in context. This is a real call, not
   playback; the recorded runs are labelled as recorded. The route reads the
   local 3.5M pack and keeps the key on the server.

Every model-returned passage ID is checked against the stored corpus before it
is displayed, and every quote must be a verbatim substring of the stored source
(`pipeline.py`). Invalid evidence is dropped and recorded, never rendered.
`verify_case.py` re-checks the exported case, including that no credential
appears in it.

## The misattribution reveal

A tempting lead says the first principle is the One and the indefinite Dyad. It
cites `PER-TLG0004-001-ENG2:8.1.25`. Opening the passage shows a monad/dyad
doctrine that never names Plato; the surrounding book is Diogenes Laertius's
life of **Pythagoras** (`8.1.1` opens it), not the life of Plato (book 3). The
clue is removed from the evidence board on screen.

The caveat shown to the player: this finding applies to this passage. It does
not settle the broader historical debate about Plato's unwritten teachings,
which rests on Aristotle and first-generation Academy testimony that is not in
this archive.

## The comparison

Questions and hand-verified reference evidence: `questions.jsonl`. Settings and
raw results: `data/comparison.json`; the table is regenerated into
`data/comparison.md`.

## Recorded runs

One request per run over the whole eligible archive. "Proxy" is the
repository's section-level estimate; "prompt" is what the API actually
reported.

| Run | Sections | Proxy tokens (est.) | API prompt tokens | Elapsed | Output |
|---|---:|---:|---:|---:|---|
| Before the erasure | 34,343 | 3,499,903 | 3,092,187 | 306.2 s | 8 findings |
| After the erasure | 34,213 | 3,418,720 | 3,015,145 | 519.5 s | 8 findings |
| Audit of the surviving plaque | 34,213 | 3,418,720 | 3,016,719 | 213.3 s | 8 reviews |

All 35 model-returned evidence items in the two reconstructions passed the
passage-id and verbatim-quote validation (0 rejected); the audit had 0 rejected
as well.

What the erasure did to the plaque, computed from the two runs:

- **6 claims survived:** will, academy, disciples, birth, goal, one_dyad.
- **1 now rests on later testimony:** the soul. Before: direct evidence, citing
  Gorgias 524. After: later testimony, citing Diogenes 3.1.67 (and 8.1.28,
  which the audit flags as Pythagorean). The Gorgias passage was removed by the
  erasure, and the surviving run fell back on Diogenes' summary.
- **1 changed:** the unwritten question. Before: unsupported (cited 3.1.57).
  After: unresolved (cited 3.1.63, 3.1.37, 3.1.86). All three passages survive,
  so this is a different reading, not a demonstrated effect of the erasure.
- **0 became disputed and 0 lost their support outright.**

The two runs are independent samples, and the UI says so in every change
drawer: a changed status is not by itself proof that the erasure caused it.

The audit returned **4 sound entries, 3 duplicated evidence lists** (disciples,
birth, goal) and **1 misattribution** (8.1.28 from the life of Pythagoras cited
for Plato's soul). Its corrections are saved in `data/review.json` and shown in
the experience.

## The comparison

Same model (`subq-savant-1.4`), same four questions, same JSON output format,
effort low.

- **Long:** one request with the whole surviving archive (34,213 sections;
  3,418,720 proxy estimate; 3,015,012 API prompt tokens; 46.9 s).
- **Short:** BM25 from the repository's own retriever, 10,000 tokens per
  question, 222 unique passages, 35,994 proxy estimate (34,510 API prompt
  tokens; 8.3 s).

| Question | Type | Long recall | Short recall | Long unsupported | Short unsupported |
|---|---|---:|---:|---:|---:|
| Q1 | attribution | 1.00 | 1.00 | 0 | 0 |
| Q2 | multi-document | 0.33 | 0.33 | 1 | 3 |
| Q3 | unresolved | n/a | n/a | 0 | 0 |
| Q4 | verifiable | 0.67 | 0.67 | 0 | 0 |

- **Mean reference recall: 0.667 long vs 0.667 short - a tie.**
- Unsupported citations: **1 long vs 3 short**. Invalid citations: 1 long vs 0
  short. Q1 attribution and the Q3 refusal were correct in both.

The comparison does **not** show a long-context advantage in verified-evidence
coverage on these questions. It shows the long-context answers were more
conservative about citing passages outside the verified set, while retrieval was
already good enough to retrieve the key passage for Q1 and part of the evidence
for Q2 and Q4. The concrete difference the demo uses: retrieval's answers added
three unsupported citations; the long-context answers added one, plus one
malformed ID.

A first comparison run is kept in `comparison-v1.json`: the long-context
condition abbreviated document IDs (`PER-TLG0004-ENG2` instead of
`PER-TLG0004-001-ENG2`), giving 7 invalid citations and 0 reference recall. The
citation instruction was tightened to require exact tags, and both conditions
were rerun unchanged otherwise. The rerun above is the one the demo uses.

### The same comparison at high effort

A second run of the same two conditions with reasoning effort `high` (both
arms) is kept in `comparison-high.json`, alongside the low-effort run rather
than replacing it:

| Condition | Mean reference recall | Unsupported citations | Invalid citations |
|---|---:|---:|---:|
| Long context, high effort | **0.778** | **0** | 0 |
| BM25 retrieval, high effort | 0.667 | 2 | 0 |

The difference is Q2: long context recovered 2 of 3 verified references
(0.667) against retrieval's 1 of 3 (0.333), with no unsupported citations.
At low effort the two conditions tied. Both are real runs; the honest summary
is that the long-context advantage appears at higher effort and on the
multi-document question, not uniformly.

## Files

```
research/plato/city/
  pipeline.py          corpus views, exclusion rule, Savant call, validation
  run_case.py          before / after / audit runs
  run_comparison.py    long-context vs BM25 comparison
  export_web.py        recorded case -> web/data/city/case.json
  verify_case.py       citation, quote and credential checks
  questions.jsonl      comparison questions + hand-verified reference ids
  data/                recorded runs, raw answers, usage, comparison results
web/app/city/          the playable page
web/app/api/city/ask/  the live follow-up route (server-side key)
web/components/CityExperience.*  the experience
```

## Limits

- English translations only; translation artifacts cannot be controlled.
- Diogenes Laertius is 3rd-century CE and compiles earlier sources.
- Pseudo-Plutarch is doxography, not testimony.
- Dates come from the repository's chronology metadata, not from the texts.
- The archive cannot establish the content of Plato's oral teaching. The
  plaque says so.
