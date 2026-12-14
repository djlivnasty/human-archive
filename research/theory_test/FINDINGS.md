# Theory test: is the DE-03 miss a context limit or a search failure?

**Date:** December 13, 2026 · **Corpus:** r4 3.5M pack.

## Theory

> The compound question "What evidence connects PHerc. 1667 to Chrysippus?"
> failed at 3.5M not because the context is too large, but because the model
> did not search within it. Decomposing into targeted sub-queries recovers the
> evidence.

## Baseline (already recorded)

`DE-03` at 3.5M native: citation recall 0.00, fact recall 0.00. The model
answered "the archive contains no evidence at all that connects PHerc. 1667
with Chrysippus", citing neither `VC-PHERC1667:col.22` nor
`PER-TLG0004-001-ENG2:7.7.197/202`, although all three are present.

## Test

Two decomposed sub-questions, same pack, same system prompt, cached prefix:

- `T-01` "Which named philosopher appears in the final preserved column of
  PHerc. 1667, and quote the passage?"
- `T-02` "In Diogenes Laertius' life of Chrysippus, which works are addressed
  to Aristocreon?"

## Result

| Query | Citation recall | Fact recall | Citations returned |
|---|---:|---:|---|
| T-01 | 1.00 | 1.00 | `VC-PHERC1667:col.22` (exact gold) |
| T-02 | 1.00 | 1.00 | `7.7.197`, `7.7.202` (both gold) + `7.7.196`, `7.7.185` (relevant extras) |

T-01 did not name Aristocreon in the question: the model had to locate the
final column itself. It did.

## Conclusion

**Supported.** On the same archive, the same model recovered exactly the
evidence it missed when the question was compound. The failure was search and
decomposition, not context capacity.

Caveats: sub-questions are narrower than the original, and this is one sample.
The actionable fix is a decomposition stage (multi-step querying), which is the
"agentic retrieval" arm we have not built.

## Side finding worth keeping

T-02 asserted that Aristocreon was "the nephew of the philosopher". The word
"nephew" appears nowhere in the archive (checked in Diogenes 7.7.185, .196,
.197, .202). That is pretraining knowledge presented as archive content. The
citation gate checks cited claims; it does not catch uncited ones. Claim-level
verification (the FActScore-style audit) is what would.
