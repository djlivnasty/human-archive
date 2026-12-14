# Query set

One JSON object per line. Seed file: `seed.jsonl`.

| Field | Required | Meaning |
|---|---|---|
| `id` | yes | stable query id (`Q-0001`) |
| `category` | no | `lacuna_reconstruction`, `authorship_parallel`, `cross_civilization` |
| `query` | yes | the prompt sent to the model |
| `gold_answer` | yes | reference answer (token F1 / containment) |
| `gold_facts` | no | short checkable phrases; drives `fact_recall`, the primary metric for long reconstructions |
| `gold_citations` | yes | exact `DOC_ID:SECTION` tags the answer must ground itself in |
| `difficulty` | no | `easy`, `medium`, `hard` |
| `notes` | no | why the query is interesting |

## Authoring rules

1. A gold citation must exist in the 3.5M pack exactly as rendered:
   `[DOC_ID:SECTION]`. Check before committing:
   ```bash
   python3 - <<'PY'
   import json
   available = {f"{r['doc_id']}:{r['section']}" for r in map(json.loads, open("data/packs/pack-3500k.jsonl"))}
   for line in open("benchmarks/queries/seed.jsonl"):
       q = json.loads(line)
       print(q["id"], [c for c in q["gold_citations"] if c not in available])
   PY
   ```
2. Prefer questions whose answer needs more than one document or column.
3. Keep `gold_facts` short and content-bearing, not filler words.
4. Never put an entity from `data/counterfactual_entities.json` into a gold
   citation tag; tags are neutral by construction.
5. Re-running a benchmark resumes by `(query, arm, pack, effort, sample)`, so
   editing an existing query's text invalidates its earlier records. Give a
   changed query a new id.
