# Investigation A findings

## Setup

- Branch: `research/discovery-phase`, isolated from the app and frozen packs.
- Contest verified against subq.ai/contextmax: deadline Dec 15, 2026, 11:59 p.m. PT.
- API budget: no paid budget approved. Only free-tier Snap calls were used;
  embeddings run locally.

## Method 1: blind cross-author sweep

`cross_author_sweep.py` samples seed documents deterministically across all
four sources, retrieves with multilingual E5 (cached), drops same-document and
same-author neighbours, and ranks pairs by cosine plus IDF-weighted shared
terms and longest shared word run.

Outcome: 327 cross-author pairs from 15 seeds. The top of the ranking is
dominated by Oracc letter formulae (the same scribal greeting repeated), and the
remaining pairs are generic topical overlaps. No candidate yet has the
specificity an independent scholar could verify. Similarity is not contact.

## Method 2: targeted cross-civilization hypothesis

Candidate: **Assyrian substitute-king ritual vs Greek scapegoat expulsion.**

Evidence located in the archive:

- `ORA-SAA-10-P334434:tr.5` - the substitute king sat on the throne in Nineveh
  during the eclipse and later entered Akkad safely.
- `ORA-SAA-10-P334409:tr.e..1` - "He should go to his fate on the 22nd of
  Tishri."
- `ORA-SAA-08-P237852:tr.r.5` - after an eclipse, the king writes and someone
  cuts dikes at night "as substitute for the king."
- `PER-TLG0540-006-ENG2:53` - the orator tells Athens that in punishing
  Andocides "you are cleansing the city ... dispatching a foul scapegoat."

Gate result for the comparative claim:

```
aggregate: red  min 0.35  mean 0.56  resolved 4/4
  amber ORA-SAA-10-P334434:tr.5     support=0.588
  red   ORA-SAA-10-P334409:tr.e..1  support=0.376
  red   ORA-SAA-08-P237852:tr.r.5   support=0.351
  amber PER-TLG0540-006-ENG2:53     support=0.931
```

Reading: the Greek passage explicitly names the scapegoat mechanism and is
strongly supported; the Assyrian dossier documents the substitute king on the
throne during an eclipse and his departure. The structural comparison is an
interpretation, and the gate correctly declines to certify it because no single
passage supports the whole comparative claim.

Status: **candidate, not a discovery.** To make it publishable, the factual
sub-claims should be gated separately, and more Greek scapegoat evidence
(pharmakos, katharma) should be assembled before the comparative inference is
stated.

## Open items

- Investigations B-E were not received (the instructions cut off at
  "susceptibility"). Resend them to continue.
