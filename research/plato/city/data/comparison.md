# Long context vs retrieval

- model: `subq-savant-1.4`, effort `low`, 4 questions
- long condition: 34,213 sections, 3,418,720 proxy tokens (estimate)
- short condition: BM25, 10,000 tokens per question, 222 unique passages, 35,994 proxy tokens (estimate)
- Higher reference recall is better; lower unsupported citations is better.

| Question | Type | Long recall | Short recall | Long unsupported | Short unsupported |
|---|---|---:|---:|---:|---:|
| Q1 | attribution | 1.00 | 1.00 | 0 | 0 |
| Q2 | multi_document | 0.33 | 0.33 | 1 | 3 |
| Q3 | unresolved | n/a | n/a | 0 | 0 |
| Q4 | verifiable | 0.67 | 0.67 | 0 | 0 |

## Aggregate

- long: {"questions_answered": 4, "mean_reference_recall": 0.667, "total_unsupported_citations": 1, "total_invalid_citations": 1, "correct_attribution_Q1": true, "correct_refusal_Q3": true}
- short: {"questions_answered": 4, "mean_reference_recall": 0.667, "total_unsupported_citations": 3, "total_invalid_citations": 0, "correct_attribution_Q1": true, "correct_refusal_Q3": true}

## Retrieval coverage

- Q1: retrieved 57 passages; reference retrieved ['PER-TLG0004-001-ENG2:8.1.25']; missed []
- Q2: retrieved 55 passages; reference retrieved ['PER-TLG0094-003-ENG2:4.7']; missed ['PER-TLG0004-001-ENG2:3.1.67', 'PER-TLG0004-001-ENG2:3.1.78']
- Q3: retrieved 68 passages; reference retrieved []; missed []
- Q4: retrieved 61 passages; reference retrieved ['PER-TLG0004-001-ENG2:3.1.41', 'PER-TLG0004-001-ENG2:4.1.1']; missed ['PER-TLG0004-001-ENG2:3.1.43']
