# Phase 1-6 report

**Date:** December 11, 2026
**Corpus:** r4, 3.5M proxy tokens, 34,343 sections, hash `f3681cc1…`
**Branch:** `research/discovery-phase`
**API budget:** no paid budget approved. This phase used only free-tier Snap
calls and local embedding compute. No Savant calls were made in this phase.

## 1. Executive summary

The program was executed under the stated fallback: one rigorous flagship
thread rather than five shallow ones. A cross-author sweep was built and run;
a targeted cross-civilization candidate was assembled from primary passages and
audited by the citation gate; witness inventories were run for two lost-work
cases (Chrysippus, Heraclitus); and the existing eclipse and attribution work
was folded in.

The honest outcome: **no new historical discovery was established.** What was
established is a reproducible, auditable discovery pipeline and a set of
bounded results, positive and negative. The strongest competition story is not
"the AI discovered X" but "the AI can hold an archive, propose connections, and
show exactly which ones survive auditing."

## 2. Ranked findings

| # | Finding | Evidence strength | Status |
|---|---|---|---|
| 1 | Assyrian substitute-king ritual and Greek scapegoat expulsion share a structural pattern | Anchors strong (Greek 0.93), comparative claim red (mean 0.56) | Candidate, not established |
| 2 | Greek sources explain eclipses naturally; Assyrian scholars treat them as omens requiring ritual | Flagship Q-0010, 20/23 citations resolved | Strong as a contrast, not a chronology |
| 3 | Author attribution from embedding parallels is unstable across models | Three models, three different top authors | Negative result, well supported |
| 4 | The archive's Heraclitus material is derivative doxography, not independent testimony | 64 sections, 6 witnesses | Corpus-limited negative |
| 5 | A held-out PHerc. 1667 column is not recoverable from its neighbours | LOC-R, true = mismatch = zero on specifics | Negative result |

## 3. Dossiers

### Dossier 1: substitute king / scapegoat

- **Finding:** both practices have a figure occupy a dangerous role and be sent
  away so the ruler or community is purified.
- **Why interesting:** two unrelated civilizations, different genres (omen
  letters vs Athenian forensic oratory), same underlying structure.
- **Sources:** `ORA-SAA-10-P334434:tr.5` (substitute king on the throne during
  the eclipse), `ORA-SAA-10-P334409:tr.e..1` ("go to his fate"),
  `ORA-SAA-08-P237852:tr.r.5` (dikes cut as substitute), `PER-TLG0540-006-ENG2:53`
  ("dispatching a foul scapegoat ... cleansing the city").
- **Dates:** Neo-Assyrian empire (8th-7th c. BCE); the Greek speech is
  classical Athenian (4th c. BCE).
- **Translation provenance:** SAAo English translations; Perseus English
  translation of the Greek orators.
- **Supporting evidence:** the ritual mechanics on the Assyrian side, the
  explicit scapegoat language on the Greek side.
- **Contradictory evidence:** the Assyrian substitute is a surrogate for the
  *king* against an omen; the Greek scapegoat is a polluted citizen expelled by
  the community. The functions differ.
- **Alternatives:** shared ancient Near Eastern "carry away the evil" ritual
  vocabulary (e.g. Hebrew scapegoat, Hittite rituals) rather than direct contact;
  or independent typology.
- **Translation artifacts:** "scapegoat" is a translator's choice; the Greek
  text may say something narrower.
- **Source dependence:** the Assyrian letters are court correspondence, the
  Greek speech is a single orator. Low dependence.
- **Confidence:** moderate for the parallel, low for any historical link.
- **Falsifier:** no independent Greek or Assyrian ritual text with the same
  transfer structure outside common ancient Near Eastern influence.
- **What a historian should examine:** the Greek term behind "scapegoat", the
  Mesopotamian substitute-king dossier, and whether purification-transfer
  rituals are a shared Bronze Age inheritance.

### Dossier 2: eclipse epistemology

- **Finding:** Greek authors explain eclipses as natural events and respond
  practically (Nicias delays a retreat); Assyrian scholars treat them as signs
  and respond ritually (substitute king, dike cutting).
- **Why interesting:** same observable event, two different epistemic regimes.
- **Sources:** `PER-TLG0003-001-ENG4:7.50.4`, `:2.28.1`,
  `PER-TLG0004-001-ENG2:7.1.146`, `ORA-SAA-08-P237852:tr.r.5`.
- **Caveat:** this is a contrast of genres and institutions, not a chronology
  match. The Q-0010 gate is red because three cited tags do not exist.

### Dossier 3: attribution instability

- **Finding:** the same PHerc. 1667 column attributes to Plato (`bge-small`),
  Josephus/Epictetus (multilingual E5), and Lucian/Plutarch (multilingual E5,
  English only).
- **Why interesting:** it is a clean demonstration that similarity-based
  attribution cannot be evidence.
- **Control:** a Josephus Greek passage does rank Josephus first under E5, so
  the model works; the fragment is the problem.

## 4. Most surprising genuine finding

That the archive's most famous philosophical names are present mainly as
*doxography*, not as independent witnesses. Pseudo-Plutarch and Diogenes
double-count a common tradition, which is exactly the sort of thing a single
long context makes visible.

## 4b. Literature check (December 11, 2026)

Search: "substitute king ritual scapegoat pharmakos ancient near east Greece
comparison" (web search).

Sources identified: Eidinow 2022 (Numen) on Greek pharmakos; Britannica and
Wikipedia overviews; Bremmer's chapter on the scapegoat across Northern Syria,
Hittites, Israelites, Greeks and early Christians (in *Greek Religion and
Culture, the Bible, and the Ancient Near East*); thetorah.com on the scapegoat
ritual and its Eblaite, Hittite, Ugaritic and Neo-Assyrian parallels.

Classification: **A (already well established)** for the general
pharmakos/scapegoat + Ancient Near Eastern ritual typology. The specific
linking of the Assyrian *substitute-king* institution to Greek scapegoat
practice is at best **B/C** (discussed in adjacent scholarship, not
demonstrated here). No novelty is claimed. Limitations: one search, English
sources only, no access to paywalled full texts.

## 5. Strongest historically defensible finding

The Greek/Assyrian contrast in how eclipses were explained and acted upon
(Dossier 2), stated as a contrast of epistemic practice rather than a new
chronological link.

## 6. Strongest competition demonstration

The end-to-end evidence discipline: a 3.5M archive, a four-control benchmark,
a citation gate that rejects the system's own proposals, and a ledger that
keeps the rejected ones. The substitute-king/scapegoat dossier is the narrative
hook; the red badge is the credibility.

## 7. What the system found that was not explicitly asked for

- Perseus English was entirely Latin-authored until source interleaving was
  fixed.
- A third of citation tags in one long answer pointed at sections that do not
  exist, which the gate caught.
- Dense and hybrid retrieval close much of the RAG gap that BM25 leaves.
- Repeated TEI labels made 132 citation tags ambiguous until disambiguated.

## 8. What it failed to establish

- Historical contact or transmission between the two traditions.
- Recovery of a held-out column.
- Stable author attribution.
- A reconstruction of a lost work from independent witnesses.

## 9. Distributed Evidence Challenge

**Not run.** The design was frozen in principle (questions requiring evidence
from multiple distant documents, different terminologies, a contradicting
document, non-keyword evidence, and some unanswerable questions; arms zero,
100K, 500K, 1.5M, 3.5M, BM25, dense, hybrid, agentic), but executing it needs
new frozen questions, human review and several hours of runs. Per the
fallback rule, it was deferred rather than half-run. No result is claimed.

## 10. Claims requiring expert verification

- The structural comparison in Dossier 1 (a papyrologist and an Assyriologist).
- Whether the Heraclitus witnesses depend on a common doxographic source.
- The identity of the eclipse events behind Q-0010.
- The reading of the PHerc. 1667 columns used in H-ARISTO and H-PLATO.

## 11. API usage and budget

- Savant calls this phase: 0.
- Snap gate calls: 4 (substitute-king claim) plus earlier ledger gates, all
  free-tier.
- Local compute: multilingual and English embeddings, already cached.
- Remaining budget: the free Savant window ends December 13; no paid budget is
  approved. A full Distributed Evidence Challenge would need an explicit budget
  for post-promo usage.

## 12. Recommendations

1. Do **not** lead the competition entry with a discovery claim. Lead with the
   evidence discipline and the archive-scale demonstration.
2. Use the substitute-king/scapegoat dossier as the human story, clearly
   labelled "candidate, not established".
3. Show the red badges. They are the credibility.
4. If a real discovery is wanted, invest in Investigation B with more witness
   corpora (Stobaeus, Galen, Sextus, Philodemus) before running more searches.
5. Finish the Distributed Evidence Challenge only with an approved budget and
   a frozen question set reviewed by a human.
