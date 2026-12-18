# Citation normalization (post hoc)

The frozen prompt does not force a source prefix. A predicted tag is repaired only when
exactly one real archive tag matches it; otherwise it is left alone and counted as unresolved.
Answer text and gold citations are unchanged.

Files: `results-n3.jsonl`, `results-hybrid-n3.jsonl`, `results-extension.jsonl`, `results-extension-hybrid.jsonl`

## Aggregate by arm

| Arm | n | Raw recall | Normalized recall | Raw F1 | Normalized F1 | Repaired | Unresolved |
|---|---:|---:|---:|---:|---:|---:|---:|
| base | 18 | 0.581 | 0.637 | 0.355 | 0.383 | 6 | 5 |
| cf | 18 | 0.511 | 0.511 | 0.258 | 0.258 | 0 | 13 |
| rag/hybrid | 18 | 0.472 | 0.472 | 0.248 | 0.248 | 0 | 0 |

## Per question (raw → normalized citation recall)

| File | Question | Arm | n | Raw | Normalized | Repaired tags |
|---|---|---|---:|---:|---:|---|
| results-extension-hybrid.jsonl | DE-06 | rag/hybrid | 1 | 1.00 | 1.00 | — |
| results-extension-hybrid.jsonl | DE-07 | rag/hybrid | 1 | 0.50 | 0.50 | — |
| results-extension-hybrid.jsonl | DE-08 | rag/hybrid | 1 | 1.00 | 1.00 | — |
| results-extension.jsonl | DE-06 | base | 1 | 1.00 | 1.00 | — |
| results-extension.jsonl | DE-06 | cf | 1 | 0.00 | 0.00 | — |
| results-extension.jsonl | DE-07 | base | 1 | 0.00 | 1.00 | `TLG0004-001-ENG2:8.2.68` → `PER-TLG0004-001-ENG2:8.2.68`, `TLG0004-001-ENG2:8.2.69` → `PER-TLG0004-001-ENG2:8.2.69`, `TLG0004-001-ENG2:8.2.71` → `PER-TLG0004-001-ENG2:8.2.71`, `TLG0004-001-ENG2:8.2.73` → `PER-TLG0004-001-ENG2:8.2.73`, `TLG0004-001-ENG2:8.2.74` → `PER-TLG0004-001-ENG2:8.2.74`, `TLG0004-001-ENG2:8.2.75` → `PER-TLG0004-001-ENG2:8.2.75` |
| results-extension.jsonl | DE-07 | cf | 1 | 1.00 | 1.00 | — |
| results-extension.jsonl | DE-08 | base | 1 | 1.00 | 1.00 | — |
| results-extension.jsonl | DE-08 | cf | 1 | 1.00 | 1.00 | — |
| results-hybrid-n3.jsonl | DE-01 | rag/hybrid | 3 | 0.33 | 0.33 | — |
| results-hybrid-n3.jsonl | DE-02 | rag/hybrid | 3 | 0.67 | 0.67 | — |
| results-hybrid-n3.jsonl | DE-03 | rag/hybrid | 3 | 1.00 | 1.00 | — |
| results-hybrid-n3.jsonl | DE-04 | rag/hybrid | 3 | 0.00 | 0.00 | — |
| results-hybrid-n3.jsonl | DE-05 | rag/hybrid | 3 | 0.00 | 0.00 | — |
| results-n3.jsonl | DE-01 | base | 3 | 1.00 | 1.00 | — |
| results-n3.jsonl | DE-01 | cf | 3 | 0.67 | 0.67 | — |
| results-n3.jsonl | DE-02 | base | 3 | 1.00 | 1.00 | — |
| results-n3.jsonl | DE-02 | cf | 3 | 0.67 | 0.67 | — |
| results-n3.jsonl | DE-03 | base | 3 | 0.33 | 0.33 | — |
| results-n3.jsonl | DE-03 | cf | 3 | 0.33 | 0.33 | — |
| results-n3.jsonl | DE-04 | base | 3 | 0.20 | 0.20 | — |
| results-n3.jsonl | DE-04 | cf | 3 | 0.20 | 0.20 | — |
| results-n3.jsonl | DE-05 | base | 3 | 0.50 | 0.50 | — |
| results-n3.jsonl | DE-05 | cf | 3 | 0.50 | 0.50 | — |
