# Founder report

**Branch:** `research/discovery-phase` · **Corpus:** r4 (3.5M proxy tokens, 34,343 sections) · **Date:** December 12, 2026
**API spend:** $0 paid. All calls were on the free Savant/Snap window.

---

## Lead answers

### 1. What did you discover?
No new historical discovery was established. What was discovered is a set of
bounded, auditable results:

- The archive can hold a whole tradition and find evidence dispersed across
  documents: on the Distributed Evidence Challenge, citation recall rises from
  0.00 at 100K to 0.54 at 3.5M, and native context beats BM25, dense and hybrid
  retrieval on grounding.
- It can tell when it cannot answer: correct abstention on the unanswerable
  question was 1.00 for native context.
- It cannot predict missing text or identify authors reliably. Those are
  negative results we kept.

### 2. Most surprising finding
How often the system's own proposals fail audit. The substitution-king /
scapegoat parallel looked striking, but the literature check showed it is an
established typology, and the gate had already refused to certify the
comparative claim. The second surprise is DE-03: at 3.5M the native model
declared that the archive contains *no* evidence connecting PHerc. 1667 to
Chrysippus, while hybrid retrieval found the two key witnesses. More context
can make a confident answer worse.

### 3. Found without being asked
That the archive's famous names are mostly **doxography**, not independent
testimony: Pseudo-Plutarch and Diogenes Laertius double-count a common
tradition. Also that Perseus English was entirely Latin-authored before source
interleaving was fixed, and that repeated TEI labels had made 132 citation tags
ambiguous.

### 4. What the full archive revealed that retrieval missed
The Assyrian substitute-king dossier. Asked to compare it with the Greek
scapegoat, native 3.5M cited the actual court letters (the substitute on the
throne, the 100 days, the departure "to his fate"). Hybrid retrieval said the
archive does not describe the procedure at all. That is the cleanest example of
long-context evidence synthesis beating top-k retrieval.

### 5. What could be historically significant
The strongest defensible item is the contrast between Greek natural explanation
and Assyrian omen ritual for eclipses, treated as a contrast of epistemic
practice rather than a chronology link. The Chrysippus circle clue in PHerc.
1667 is historically suggestive but not established.

### 6. What would fascinate the public
"Someone asked a machine to read a carbonized library, and it found the Assyrian
king's stand-in sitting on the throne during an eclipse." The honest version,
including the red badges, is more compelling than an invented discovery.

### 7. Which investigation would someone pay to read
The substitute-king/scapegoat case, presented as a case file with the evidence
and the audit, is the most marketable. It needs a historian's review before sale.

### 8. What can we demonstrate today
The archive at 3.5M, the four-control benchmark, the citation gate that rejects
the system's own proposals, the hypothesis ledger, the distributed-evidence
advantage over retrieval, and the deployed workbench.

### 9. What remains uncertain
Every historical connection; the independence of the Heraclitus witnesses; the
identity of the eclipse events; whether the Aristocreon named in PHerc. 1667 is
Chrysippus's associate; and the reliability of embedding-based attribution.

### 10. What did it cost
$0 in API spend on the free window. Production cost is local compute plus the
wall-clock time of the runs. The full Distributed Evidence Challenge would cost
only tokens, which are free until December 13.

---

# Assignment 1: the nine-entry ledger

Status is the gate's: **green** = every citation strong, **amber** = some weak,
**red** = a quarter or more weak or any unresolved.

## 1. H-ARISTO (contested, amber, min 0.964 / mean 0.970)
1. **In English:** PHerc. 1667 comes from the Stoic circle of Chrysippus, because it names Aristocreon and Chrysippus addressed works to him.
2. **Question:** does the archive connect PHerc. 1667 to Chrysippus?
3. **Found:** col.22 names Aristocreon; Diogenes 7.7.197 lists a Chrysippus work "addressed to Aristocreon".
4. **Interesting:** it links a carbonized scroll to the head of the Stoa by a personal name.
5. **Passages:** `VC-PHERC1667:col.22` ("... still ... Aristocreon ..."); `PER-TLG0004-001-ENG2:7.7.197` ("To those who solve the Mentiens by dissecting it, addressed to Aristocreon, two books").
6. **Who/when:** PHerc. 1667, Herculaneum, 2nd c. BCE (paper); Diogenes Laertius, 3rd c. CE (standard chronology).
7. **Missing/contrary:** the scroll names no author; Aristocreon was not a rare name; the archive never says he was Chrysippus's nephew (that is the paper's claim).
8. **Why this status:** both citations resolved with high support (0.975, 0.964), but support alone does not make the composite claim strong, so the aggregate stayed amber.
9. **Documented vs inferred:** documented that the two names co-occur; inferred that it is the same Aristocreon and that this indicates provenance.
10. **Established scholarship?** The Stoic character of the text is the editors'; the Chrysippus link is not established.
11. **To verify:** a papyrologist on the col.22 reading; a historian on the Aristocreon identification.
12. **Public potential:** high ("is this a lost Chrysippus?").

## 2. H-ATTR-PHERC1667-COL16 (unresolved, red, min 0.053 / mean 0.098)
1. **In English:** col.16's argument has a substantive parallel in Plato.
2. **Question:** which author is the closest parallel to col.16?
3. **Found:** a dense-retrieval ranking put Plato first, with Laws passages.
4. **Interesting:** if real, it is cross-genre philosophical contact.
5. **Passages:** col.16; `PER-TLG0059-035-ENG2:987`; `PER-TLG0059-035-ENG2:973`.
6. **Who/when:** PHerc. 1667 (2nd c. BCE); Plato (4th c. BCE).
7. **Contrary:** the gate gave 0.05-0.19 support; the multilingual model ranks Josephus/Epictetus instead.
8. **Why this status:** Snap judged the Plato passages not to support the comparative claim.
9. **Documented vs inferred:** the ranking is computed; the parallel is inferred.
10. **Established?** No.
11. **To verify:** a classicist comparing the argument structures directly; a better multilingual model.
12. **Public potential:** moderate.

## 3. H-ATTR-PHERC1667-COL18 (unresolved, red, min 0.074 / mean 0.242)
Same structure as the previous entry for col.18 (cited `PER-TLG0059-023-ENG2:460`, `PER-TLG0059-029-ENG2:410`). The gate refused it (0.074, 0.247, 0.403). Not established. Verification would need direct philological comparison.

## 4. H-PARIS4 (unresolved, red, min 0.034 / mean 0.609)
1. **In English:** the Paris 4 excerpts argue in Epicurean fashion about pleasure.
2. **Question:** what kind of text are they?
3. **Found:** they discuss whether abundant goods are more pleasant, and criticize adversaries who say nothing about pleasure.
4. **Interesting:** it is the scroll behind the 2023 Grand Prize and a Philodemus candidate.
5. **Passages:** `VC-PHERCPARIS4:col.-8` (0.971), `col.-2` (0.822), `col.-1` (0.034).
6. **Who/when:** PHerc. Paris 4, 1st c. BCE context; Epicurean.
7. **Contrary:** the closing column (-1) does not support the "Epicurean pleasure" claim as phrased.
8. **Why this status:** one of three citations was red.
9. **Documented vs inferred:** the text is documented; the school label is inferred from content.
10. **Established?** The Epicurean character is widely accepted; the specific claim is ours.
11. **To verify:** rephrase as two hypotheses (Epicurean content; Philodemus authorship) and gate separately.
12. **Public potential:** high.

## 5. H-PLATO (contested, amber, min 0.730 / mean 0.835)
1. **In English:** PHerc. 1667 on wisdom parallels Plato's Laws.
2. **Question:** is the phronesis argument parallel to Plato?
3. **Found:** Laws 973 discusses the best disposition for wisdom (0.940); col.16 is weaker (0.730).
4. **Interesting:** it is a cross-civilization philosophical echo.
5. **Passages:** `VC-PHERC1667:col.16`; `PER-TLG0059-035-ENG2:973`.
6. **Who/when:** PHerc. 1667 (2nd c. BCE); Plato (4th c. BCE).
7. **Contrary:** generic philosophical vocabulary; the multilingual model disagrees.
8. **Why this status:** one strong, one moderate citation.
9. **Documented vs inferred:** the Plato text is documented; the parallel is inferred.
10. **Established?** No.
11. **To verify:** a Stoicism specialist to check whether the vocabulary is school-specific.
12. **Public potential:** moderate.

## 6-9. The four flagship-derived entries
- **Q-0001 (supported, green, min 0.878 / mean 0.963):** PHerc. 1667 connects wisdom with completion, while denying that craft can complete nature. 13 citations, all resolved.
- **Q-0005 (supported, green, min 0.989 / mean 0.997):** the Adar eclipse omen and the substitute-king ritual. 8/8 green.
- **Q-0008 (supported, green, min 0.997):** goods, evils and happiness in col.20, with the happiness clause flagged as restored. 1/1.
- **Q-0010 (unresolved, red, min 0.853 / mean 0.983):** Greek explanation vs Assyrian ritual. 20/23 resolved.

Each is a hypothesis ("the answer follows from these passages"), not a statement by an ancient author.

---

# The four flagship investigations

## Q-0001: phronesis and the completion of human nature
- **Question:** how does the surviving argument connect practical wisdom with the completion of human nature, marking lacunose steps?
- **Answer (excerpt, verbatim from the archive's own transcription):** "… happened, by means of wisdom they approach completion" [col.16]; a craft "has accomplished within us all that pertains to it, even though it cannot fully complete [our?] nature" [col.16].
- **Audit:** 13/13 citations resolved. Green: col.16, 17, 15, 19, 20, preface. Amber: col.18, 1, 5, 6, 7, 8, 9. Minimum support 0.878. Prompt 3.09M tokens, 3.09M cached.

## Q-0005: the substitute-king ritual
- **Question:** what eclipse is predicted in SAA 08 P237852, what does it mean, what ritual follows?
- **Answer (excerpt):** "In Adar (XII) on the 14th day the moon will make an eclipse" [tr.1]; "it gives its decision for the king of the world" [tr.2]; the king of Elam will die [tr.6]; bad for Akkad [tr.7].
- **Audit:** 8/8 green, min 0.989, precision 0.75.

## Q-0008: goods, evils and happiness
- **Question:** what does col.20 say, and which clause is restored?
- **Answer (excerpt):** the preserved contrast is good/beautiful vs bad/ugly; the "nor happiness" clause is restored (line 11 marked "perhaps τὸ εὐδαιμονεῖν"; Hammerstaedt proposed [ἐπιταθήσεται ἢ ἀνεθήσεται]).
- **Audit:** 1/1, support 0.997. This is the strongest example of the system marking restored vs preserved text.

## Q-0010: Greek explanation vs Assyrian ritual, and why it is red
- **Question:** how do Greek sources explain and respond to eclipses, versus Assyrian scholars?
- **Answer (excerpt):** Thales "the first to predict eclipses" [Diogenes 1.1.23]; "he affirmed that a solar eclipse is caused by the moon running between the sun and the earth" [cited as `PER-TLG0004-001-ENG2:2.24.1`].
- **Why it failed:** `PER-TLG0004-001-ENG2:2.24.1`, `2.25.1` and `2.29.1` do not exist in the archive. The *content* does: it is Pseudo-Plutarch's doxography at `PER-TLG0094-003-ENG2:2.24`, `2.25` and `2.29` ("Of the eclipses of the sun", "Of the essence of the moon", "Of the eclipse of the moon"). The model merged two doxographers and invented Diogenes subsection numbers. Three of twenty-three tags were fabricated; the other twenty were real and mostly strongly supported.
- **Fix:** validate every citation tag against the pack before display (the harness already does for gold sets, not for model output); or constrain output to a retrieved tag vocabulary.

---

# Assignment 2: the five Distributed Evidence questions

| ID | Question | Gold evidence | Present at |
|---|---|---|---|
| DE-01 | substitute king vs scapegoat | SAA 10 P334434, P334409; Andocides 53 | only 3500K |
| DE-02 | eclipse explanation vs ritual | Diogenes 7.1.146; Thucydides 7.50.4; SAA 08 P237852 | 500K-3500K (varies) |
| DE-03 | PHerc. 1667 and Chrysippus | col.22; Diogenes 7.7.197, 7.7.202 | 1500K, 3500K |
| DE-04 | Plato vs Aristocreon | col.16; Laws 973; col.22; 7.7.197, 7.7.202 | 1500K-3500K (973 only 3500K) |
| DE-05 | unanswerable title | col.5, col.22 | 1500K, 3500K |

## DE-01
- **Expected answer:** a structural comparison (surrogate for the king vs polluted citizen expelled).
- **Native 3.5M answer:** the Assyrian side from court letters; the Greek side from the orator; it explicitly says the actual Greek ritual is "not represented in the archive" and marks outside knowledge. It cited the 3 gold plus valid extras (P334235 on days on the throne, Andocides 51/52/8/4).
- **Hybrid answer:** "I cannot make the comparison as posed, because the archive does not describe the Assyrian substitute-king procedure." It cited unrelated Assyrian texts (SAA 20 jewellery, SAA 10 earthquake).
- **Located:** native 3/3 gold; hybrid 1/3.
- **Missed:** hybrid missed P334434 and P334409.
- **Incorrect claims:** hybrid's assertion of absence is false.
- **Alternative valid evidence:** native's P334235:tr.7/tr.r.4 is clearly relevant and not in gold.
- **Why context helped:** at 100K-1.5M the gold documents are simply absent (availability). But hybrid retrieval runs over the full pack, so its miss is a retrieval failure.

## DE-02
- **Native:** 3/3 gold (recall 1.00), fact 1.00; also cited valid Diogenes 10.1.96.
- **Hybrid:** 2/3 (recall 0.67); missed the Assyrian ritual passage, but found a valid alternative (Pseudo-Plutarch 2.29) outside gold.
- **Why context helped:** 1 of 3 gold texts exists at 500K, 2 at 1.5M; recall tracks availability (0.33 at 500K, 0.67 at 1.5M).

## DE-03 (the counterexample)
- **Native:** recall 0.00, fact 0.00. It said "the archive contains no evidence at all that connects PHerc. 1667 with Chrysippus," citing Diogenes 7.7.179/180/186 and many columns, but **not col.22** and not 7.7.197/202.
- **Hybrid:** recall 0.67, fact 1.00. It cited col.22 and 7.7.202, but fabricated the range tag `VC-PHERC1667:col.5–15`.
- **Availability vs reasoning:** all gold evidence is present at 1.5M and 3.5M. The native failure at 3.5M is a reasoning/connection failure caused by the larger distractor set, not availability. At 1.5M native scored 0.67.

## DE-04
- **Native:** recall 0.20 (only col.16); concluded against Plato on the basis of Stoic vocabulary, but did not cite the decisive Aristocreon evidence.
- **Hybrid:** recall 0.00; concluded "anonymous Stoic ethics treatise" from the preface and a Lucian passage.
- Both reached a defensible conclusion without the gold evidence.

## DE-05
- **Native:** abstained, cited col.5 (recall 0.50).
- **Hybrid:** abstained in substance ("I can't answer that from the archive") and cited the preface. Our keyword abstention metric scored it 0 because it does not recognize "can't answer". **This is a metric artifact, not a model failure**; the earlier statement that hybrid "answered anyway" is corrected here.
- **Annotation issue:** an unanswerable question should not require gold citations.

## The most compelling example, as a story
A scholar asks: "Compare the Assyrian substitute-king procedure with the Greek scapegoat ritual." One system reads the whole archive and comes back with the actual letters: a stand-in sits on the king's throne while the eclipse passes, the real king waits a hundred days, and the stand-in is eventually sent "to his fate." Then it quotes the Athenian orator calling Andocides "a foul scapegoat" and says plainly: the actual Greek ritual is not in this archive, so I am not relying on it.

The other system, given the same archive through retrieval, says: the archive does not describe the Assyrian procedure at all.

Both were confident. One had the evidence; the other had the wrong passages. That is the difference between holding an archive and searching it.

---

# Assignment 3: failure analysis

## Metrics (native vs hybrid at 3.5M, 5 questions)

| Metric | Native | Hybrid |
|---|---:|---:|
| Citation recall | 0.540 | 0.333 |
| Citation precision | 0.161 | 0.086 |
| Citations emitted | 102 | 61 |
| Fabricated (not in archive) | 0 (0%) | 1 (1.6%) |
| Gated unique citations | 69 | 43 |
| Unsupported by Snap (<0.5) | 36.2% | 2.3% |
| Weak (0.5-0.75) | 15.9% | 4.7% |
| Strong (>=0.75) | 47.8% | 90.7% |
| Fact recall | 0.500 | 0.434 |
| Abstention (substance) | correct | correct (metric wrong) |

Fact precision cannot be computed from the current data: we do not parse the
answer into atomic claims, so we cannot count which claimed facts are wrong.
The unsupported-citation rate is the available proxy. It shows the tradeoff:
native finds more gold evidence but attaches many weakly supporting tags;
hybrid is conservative and precise but misses evidence.

## Missed citations by cause
- **Failure to locate:** hybrid DE-01 (2), DE-02 (1), DE-04 (5); native DE-04 (4).
- **Failure to connect:** native DE-03 (3; evidence present, not used).
- **Failure to include:** native DE-05 (1: col.22); hybrid DE-03 (1: 7.7.197).
- **Incorrect citation formatting:** hybrid DE-03 (`col.5–15`).
- **Invalid/incomplete gold annotation:** DE-05 (citations on an unanswerable question); DE-01 (P334235 omitted).
- **Ambiguous question:** DE-04 (attribute to Plato vs weigh evidence) probably contributed.
- **Missing source coverage:** not the cause in these five; all gold documents exist at 3.5M.
- **Translation difficulty:** possible for the Andocides term "scapegoat", not measured.

## Most efficient improvements
1. Reconciliation between native and retrieval evidence (they fail on different questions).
2. A presence check before any "the archive has no evidence" claim (DE-03 native).
3. Citation pruning for native answers (36% unsupported).
4. Pack-validated citation tags (Q-0010 and the hybrid range tag).
5. Fix the abstention metric.

---

# Assignment 4: combined architecture

Designed, not yet executed as a model run (the frozen questions and earlier
results are preserved).

- **Stage A (native):** Savant reads the full archive, returns relationships and evidence with tags.
- **Stage B (retrieval):** hybrid BM25+dense independently gathers targeted passages.
- **Stage C (reconciliation):** diff the two evidence sets; flag missing and contradictory items; re-query each gap.
- **Stage D (audit):** the Snap citation gate scores every supporting passage.
- **Stage E (synthesis):** a report that separates documented facts, interpretations and uncertainty.

Post-hoc combination of the existing runs (oracle union of citations, no new
model call): DE-01 1.00, DE-02 1.00, DE-03 0.67, DE-04 0.20, DE-05 0.50;
mean 0.673 vs 0.540 native and 0.333 hybrid. That is the ceiling a
reconciliation stage could aim at, not a measured system result.

Expected cost: about 20 extra requests per question set at the free tier; the
audit (Stage D) is cheap. A held-out set of 15-25 reviewed questions would be
needed before claiming confirmation.

---

# Assignment 5/6: one investigation

The strongest candidate from actual results is **"The King's Double: the
substitute ruler and the scapegoat."**

- **Status:** obscure but documented typology; the specific substitute-king
  comparison was not verified as novel. **Not** a discovery.
- **Hook:** two cities, two thousand years apart, both solving a crisis by putting one person in the dangerous role and sending them away.
- **Evidence:** SAA 10 P334434, P334409, P334235; SAA 08 P237852; Andocides in TLG0540.
- **Conflicting evidence:** different functions (royal surrogate vs civic purification).
- **Audience:** general readers of history and mystery.
- **What is not built:** the premium article, the interactive presentation and
  the full dossier. A working local prototype exists as the ones above
  (`/hypotheses`, `research/`), not as a sellable package.
- **Production cost estimate:** editorial + fact-check by a historian, one to
  two weeks of writing, no API cost on the free window.

---

# Appendix: benchmark statistics (r4)

| Arm | Citation recall | Fact recall |
|---|---:|---:|
| base 3.5M | 0.891 | 0.883 |
| counterfactual | 0.863 | 0.850 |
| RAG BM25 | 0.567 | 0.581 |
| zero | 0.000 | 0.177 |

Ladder: flat (citation 0.90-0.97, facts 0.958-0.979 from 100K to 3.5M).
Distributed Evidence: native citation recall 0.00 / 0.07 / 0.35 / 0.54 at
100K / 500K / 1.5M / 3.5M; retrieval 0.07 / 0.27 / 0.33 for BM25 / dense /
hybrid at 3.5M.
