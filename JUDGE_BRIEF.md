# Judge brief (60 seconds)

## What it is

The Human Archive reads a 3.5M-token archive of ancient texts in one SubQ
Savant request and answers with exact `[DOC_ID:SECTION]` citations, each audited
by SubQ Snap.

## Why it needs the long context

On five distributed-evidence questions, where the answer requires evidence from
distant documents, native 3.5M context averaged **0.564 citation recall**
against **0.400** for hybrid retrieval, with the same questions and corpus. On
one of them, retrieval said the archive did not describe the Assyrian
substitute-king procedure; the full-context pass quoted the court letters.

## Why it isn't just memorization

Every entity in the corpus was renamed in a counterfactual clone. Fact recall
held (0.863/0.850 vs 0.891/0.883 for the original), while zero-context fell to
0.000/0.177.

## Why you should trust the numbers

- The red flagship is red because three cited sections do not exist, and the app
  shows it.
- The held-out-column test failed, and it is reported.
- Hybrid retrieval beats native context on narrow lookup questions, and it is
  reported.
- The n=3 rerun weakened our own claim, and the weaker version is the one in the
  report.

## The product

A deployed workbench (queries stream, citations expand to the exact passage),
a benchmark dashboard, a hypothesis ledger, a coverage dashboard, a discoveries
list with literature labels, and a narrative city experience.

## What is new

Whole-archive evidence synthesis with per-citation model auditing, a
counterfactual contamination control at 3.5M scale, and a ledger that records
rejected hypotheses. The honest framing is part of the design, not a disclaimer.

## Link

<https://turbo-plateau-0yfetol-liv-929e.vercel.app?_vercel_share=YMFnwcbAFTyO6TCyDLIpJ1FRvwCtIilZ>
