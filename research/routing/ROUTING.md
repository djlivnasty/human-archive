# Routing analysis: whole archive vs hybrid retrieval

Recorded Distributed Evidence runs only; no new API calls. Citation tags are
normalized before scoring. Native = Savant over the 3.5M pack; hybrid =
hybrid retrieval at a 100K-token budget.

## Per question

| Question | Category | n (native/hybrid) | Native recall | Hybrid recall | Δ | Native tokens | Hybrid tokens | Hybrid declined |
|---|---|---|---:|---:|---:|---:|---:|---:|
| DE-01 | cross_civilization | 3/3 | 1.00 | 0.33 | +0.67 | 3.09M | 95K | 0.33 |
| DE-02 | cross_civilization | 3/3 | 0.89 | 0.67 | +0.22 | 3.09M | 93K | 0.00 |
| DE-03 | authorship_parallel | 3/3 | 0.33 | 1.00 | -0.67 | 3.09M | 94K | 0.00 |
| DE-04 | authorship_parallel | 3/3 | 0.27 | 0.00 | +0.27 | 3.09M | 94K | 0.33 |
| DE-05 | unanswerable | 3/3 | 0.33 | 0.00 | +0.33 | 3.09M | 94K | 1.00 |
| DE-06 | cross_civilization | 1/1 | 1.00 | 1.00 | +0.00 | 3.09M | 95K | 1.00 |
| DE-07 | cross_civilization | 1/1 | 1.00 | 0.50 | +0.50 | 3.09M | 94K | 0.00 |
| DE-08 | cross_civilization | 1/1 | 1.00 | 1.00 | +0.00 | 3.09M | 95K | 0.00 |

Paired mean Δ citation recall (native − hybrid): **+0.165**, 95% bootstrap CI [-0.118, +0.400] over 8 questions.
The interval includes zero; with this many questions the arm-level direction is
suggestive, not established.

## Candidate routing policies

| Policy | Mean recall | Mean fact recall | Mean prompt tokens | Mean latency (s) | Share native |
|---|---:|---:|---:|---:|---:|
| always native | 0.728 | 0.849 | 3.09M | 78.1 | 1.00 |
| always hybrid | 0.562 | 0.738 | 0.09M | 7.5 | 0.00 |
| category: cross-civilization -> native | 0.736 | 0.837 | 1.97M | 59.7 | 0.62 |
| escalate when hybrid declines | 0.604 | 0.738 | 0.84M | 36.3 | 0.25 |
| escalate when hybrid cites < 3 passages | 0.637 | 0.798 | 1.22M | 23.4 | 0.38 |
| oracle (upper bound) | 0.811 | 0.897 | 2.72M | 72.7 | 0.88 |

## Reading

- Always-native costs roughly 33× the prompt tokens of hybrid retrieval for a
  paired recall gain whose confidence interval crosses zero.
- The oracle gap is the ceiling for any router. A router can only capture it if
  it has a signal available before the native call; the recorded signals here are
  category, decline, and citation count.
- Category is the only signal that separates the arms in this sample, and it is
  confounded with question difficulty. It is a hypothesis for the next run, not
  a result.
- The honest product claim is cost-aware routing: retrieval by default, native
  when a cheap check says the answer is dispersed. The current data motivates
  that claim; it does not validate a particular threshold.
