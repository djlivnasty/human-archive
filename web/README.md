# Web

Next.js 16 + Tailwind 4 front end for The Human Archive.

## Local development

```bash
npm install
npm run dev
```

The web app never uses a server-side SubQ key. Live queries require the
visitor's own key, sent per request as the `x-subq-api-key` header and never
stored. The CLI research scripts read `SUBQ_API_KEY` from the repo-root `.env`.

## Data (server-side only)

- `../data/packs/pack-*.jsonl` for local development
- `../benchmarks/results/*.jsonl`
- `../data/manifests/catalog.json` and `chronology.json`
- `./data/flagship/*.json`
- `./data/hypotheses.json`

The deployed app serves the 100K, 500K and 1.5M packs plus the Herculaneum
topic for live queries. The 3.5M and 3.8M packs stay local for offline runs;
3.5M results shown in the app are precomputed JSON, not a live pack load.

For deployment, copy the packs you need into `web/data/packs/`:

```bash
python scripts/prepare_web_data.py      # 100k, 500k, 1500k
```

The archive loader checks `web/data` first. The corpus is never sent to the
browser and is never uploaded by the client.

## Runtime rules

Every SubQ route declares `runtime = "nodejs"` and uses Fluid Compute
(`maxDuration = 800`). Never Edge: its 25s TTFT limit breaks at 4M tokens.
