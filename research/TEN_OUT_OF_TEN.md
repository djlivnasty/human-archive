# How to make The Human Archive a 10/10

**Date:** December 12, 2026 · **Branch:** `research/discovery-phase`
**Basis:** the r4 results, the discovery-phase negatives, and a literature pass
over long-context evaluation, attribution metrics, retrieval-vs-context
evidence, ancient-language ML and digital-classics usability.

---

## 1. Honest scorecard (current → what 10/10 requires)

| Dimension | Now | 10/10 means |
|---|---:|---|
| Scientific rigor | 6 | pre-registered questions, independent annotation, human baseline, held-out confirmation |
| Evaluation design | 6 | FActScore-style precision, ALCE-style per-statement citation metrics, abstention, contradiction detection |
| Product usefulness | 4 | one workflow a papyrologist/classicist/editor actually adopts |
| Citation integrity | 7 | every model tag validated, per-sentence claims, unresolved tags visible |
| Reproducibility | 8 | one command per artifact, frozen revisions, archived results |
| Documentation | 8 | report + inventory + limitations in the repo |
| UI/UX | 6 | task-first, streaming, mobile-clean, accessible |
| Submission readiness | 3 | public repo, X post, form, demo video |
| Discovery potential | 3 | a defensible finding (obscure is fine) with literature control |
| Commercial clarity | 3 | one sellable investigation with licensed assets |

A 10/10 here does **not** mean "the AI discovered a lost play". It means: a
rigorous, useful, honest research instrument that produces one defensible
finding and one compelling public investigation, properly submitted.

---

## 2. What the research says

### Evaluation must go beyond needle tests
- **RULER** (Hsieh et al., 2024): models saturate vanilla needle-in-a-haystack
  but collapse with multiple needles, distractors, multi-hop and aggregation.
- **HELMET** (Yen et al., 2024, ICLR 2025): seven application-centric
  categories - RAG, citation generation, passage re-ranking, long-document QA,
  summarization, many-shot ICL, synthetic recall. NIAH scores do not predict
  real long-context performance. Model-based scoring beats n-gram overlap for
  QA and summarization.
- **LongBench v2** (2024): 503 multiple-choice questions, 8K-2M words, human
  experts 53.7% under a 15-minute limit, best model 50.1%, o1-preview 57.7%.
  Lessons: realistic tasks, reliable formats, and a human baseline.
- **Chroma "context rot"** (2025): performance degrades as input grows even on
  simple tasks, and distractors hurt more at longer lengths. This is exactly
  the DE-03 regression we observed.

### Attribution needs per-statement accounting
- **ALCE** (Gao et al., 2023) defines citation recall (are statements
  supported by their cited passages?) and citation precision (is each cited
  passage necessary?). NLI-based entailment is the standard check. Strong 2023
  models lacked full citation support about half the time.
- **FActScore** (Min et al., 2023) decomposes long-form output into atomic
  facts and reports the fraction supported by a knowledge source. It is a
  precision metric; it does not reward coverage, so the authors recommend
  reporting response rate and facts per response alongside.

Our harness reports fact *recall* against gold facts but no fact precision.
The 3.04M doxography run and the DE answers show the consequence: native
context emits many more citations, and the gate finds a third of them weakly
supported. Precision is the missing half.

### Retrieval vs long context: no silver bullet
- **LaRA** (ICML 2025): long context wins at 32K on average; RAG wins at 128K
  for open-source models. Long context wins clearly on **comparison** tasks
  (+14-15 points); RAG wins on **hallucination detection** (+10-22 points).
- **Self-Route** (Li et al., 2024): ask RAG first, escalate to long context
  only when RAG declines; matched long-context accuracy within 2.2 points using
  38.4% of tokens.
- RAG is 8-82x cheaper for typical workloads.

So the architecture should **route by task type**, not pick a side: whole-archive
reading for comparison and synthesis, retrieval for lookup and verification,
escalation when retrieval abstains. Our DE pilot (native 0.54 vs hybrid 0.33
citation recall) is consistent with the comparison-task finding.

### Ancient-language ML is a real field with strong baselines
- **Pythia** (2019): 30.1% character error rate vs 57.3% for human epigraphists.
- **Ithaca** (DeepMind, Nature 2022): 62% restoration accuracy, 71% location,
  dating within ~30 years; historians plus Ithaca reached 18.3% CER versus
  25% human alone.
- **Apollo Restore** (2026): 24B fill-in-the-middle model; top-1 0.63 on
  documentary papyri and 0.43 on literary papyri, top-20 0.86/0.74.
- The **Sommerschield et al. survey** (Computational Linguistics 2023) maps the
  field: restoration, attribution, dating, decipherment.

Our LOC-R negative result is consistent with top-1 restoration being unsolved;
the competitive form is candidate ranking, not free generation.

### Digital humanities tools die from poor usability
User studies of papyrologists (Digital Classicist seminar, 2017) found low
adoption of digital resources and few usability studies by developers. Scholars
need integrated workspaces and interoperable formats, not another dashboard.
A research tool that does not fit Papyri.info/TEI workflows will not be used.

### SubQ specifics to exploit
- `prompt_cache_key` (or `x-session-id`) for prefix-cache hits - we now send it.
- `seed` for best-effort determinism - we now send it.
- `n` up to 8 choices per request.
- Snap `choice` and `score` types; `criteria.true/false` for noul calibration.
- 5M concurrent input tokens; Savant rate limits are a separate pool.
- `max_tokens` includes reasoning: a 16K cap produced a 16K-reasoning, empty
  answer once. Use 64K for research runs.

---

## 3. The ten changes that matter most

1. **Add atomic-fact precision (FActScore-style).** Decompose each answer into
   atomic claims (Savant), verify each against its cited passages (Snap), and
   report supported / unsupported / unverifiable. This gives the real
   unsupported-claim rate and closes the "fact precision" gap.
   *Effort: 1-2 days. Impact: high.*

2. **Add per-statement citation metrics (ALCE-style).** For each sentence,
   check that at least one cited passage entails it (recall) and that every
   cited passage is load-bearing (precision). We already gate per citation;
   this changes the unit from citation to statement.
   *Effort: 1 day. Impact: high.*

3. **Route by task type.** Whole-archive reading for comparison/synthesis;
   hybrid retrieval for lookup and verification; escalate to long context when
   retrieval abstains (Self-Route). Measure tokens per successful task.
   *Effort: 2-3 days. Impact: high (cost and quality).*

4. **Freeze a held-out, human-reviewed question set.** 25-50 questions,
   multiple-choice where possible (LongBench v2 lesson), free-form with rubrics
   otherwise. Have a classicist review them. Report a human baseline.
   *Effort: 3-5 days plus your reviewer. Impact: highest for credibility.*

5. **Report precision and abstention everywhere.** Citation precision, atomic
   fact precision, unsupported rate, fabricated-tag rate, correct abstention.
   Never report recall alone.
   *Effort: folds into 1-2. Impact: high.*

6. **Integrate one real workflow.** Export a dossier as TEI/EpiDoc-adjacent
   JSON and Markdown with stable citations, so a scholar can paste it into an
   article. Or build a Papyri.info-friendly citation resolver. This is what
   makes it useful rather than impressive.
   *Effort: 3-4 days. Impact: high.*

7. **Curate the product surface.** Remove the unstable author ranker and the
   LOC-R view from the demo; keep them in the Lab as negatives. Feature three
   green flagships and one clearly labelled red gate example.
   *Effort: 1 day. Impact: medium.*

8. **Make the demo one story.** "A disputed fragment goes in; an audited
   dossier comes out." Show the native-vs-retrieval split on the same question,
   with the counterexample (DE-03) included honestly.
   *Effort: 2 days. Impact: high for judging.*

9. **Fix the corpus metadata gaps.** Dates and authenticity are absent from the
   corpus; add a hand-curated table for the works used in demos. Resolve the
   44.6M unattributed tokens where possible. Use shelves for "all of Plato".
   *Effort: 2-3 days. Impact: medium.*

10. **Finish the submission.** Public repo with README, X post with a demo,
    entry form. This is currently the largest gap between "good project" and
    "winning entry".
    *Effort: 1 day. Impact: decisive.*

---

## 4. What to remove

- The author-attribution ranker from the public UI (unstable across models).
- LOC-R from the showcase (keep as a Lab negative).
- The red eclipse flagship from the top of the workbench, or retitle it
  "When the gate says no".
- Ledger clutter: show the six most legible hypotheses.
- The 3800k rung from the UI (keep in the appendix).
- Any language implying discovery. The rigorous framing is stronger.

---

## 5. The evaluation protocol to adopt

For every research question:

1. Native whole-archive answer (Savant, 64K max tokens).
2. Hybrid retrieval answer (BM25 + dense + RRF, 100K budget).
3. Reconcile: list evidence found by only one method.
4. Gate every citation (Snap).
5. Atomic-fact check every claim (Snap).
6. Report: answer, citations, supported/unsupported facts, unresolved tags,
   abstention, tokens, latency.
7. Independent critic: try to refute the leading interpretation.
8. Keep failures in the ledger.

Metrics: citation recall/precision, atomic fact precision, fact recall,
unsupported-claim rate, fabricated-citation rate, abstention accuracy,
cross-document synthesis score, tokens and cost per successful investigation.

---

## 6. Two-week plan

| Days | Work |
|---|---|
| 1-2 | Atomic-fact precision + per-statement citation metrics |
| 3-4 | Routing policy and Self-Route escalation; measure tokens |
| 5-7 | Held-out question set (with human review) and human baseline |
| 8-9 | Workflow integration and dossier export |
| 10 | Product surface cleanup and demo story |
| 11-12 | Flagship investigation refinement and public package |
| 13 | Repo, X post, form, demo recording |
| 14 | Buffer |

---

## 7. The 10/10 checklist

- [ ] Every answer reports precision, not only recall.
- [ ] Every claim is atomic and checked.
- [ ] Every citation resolves or is visibly rejected.
- [ ] Retrieval and long context are compared on the same frozen questions.
- [ ] A human baseline exists.
- [ ] A held-out set confirms the headline.
- [ ] One working workflow exists for a real scholar.
- [ ] One defensible finding is documented with literature control.
- [ ] The demo is one story, not a dashboard tour.
- [ ] The submission is complete: repo, post, form, video.

Of these, the last is the only one that is zero-risk to finish today, and the
first three are the highest scientific return.
