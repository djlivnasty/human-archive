import { Badge } from "@/components/Badge";
import { aggregate, loadResults, type Aggregate } from "@/lib/benchmarks";

export const dynamic = "force-dynamic";

const ARM_NOTES: Record<string, string> = {
  zero: "No archive in context. Measures what the weights already know.",
  base: "The full nested pack. The archive is the only extra evidence.",
  cf: "Counterfactual clone: figures, cities and treatises renamed consistently across every document, so memorized answers fail.",
  rag: "Retrieved passages from the same pack under a 100K-token budget. Shows where native long context beats retrieval.",
};

const EXPERIMENTS: Record<string, { title: string; blurb: string }> = {
  "matrix-3500k": {
    title: "Main matrix · 3.5M",
    blurb: "Seven indirect-tradition queries across the four arms, n=3.",
  },
  ladder: {
    title: "Scaling ladder",
    blurb: "The same queries at 100K, 500K, 1.5M and 3.5M, evidence present at every rung.",
  },
  "rag-dense": {
    title: "RAG ablation · dense",
    blurb: "bge-small-en-v1.5 embeddings, n=1 per query.",
  },
  "rag-hybrid": {
    title: "RAG ablation · hybrid",
    blurb: "Reciprocal-rank fusion of BM25 and dense, n=1 per query.",
  },
  locr: {
    title: "LOC-R · free-form reconstruction",
    blurb: "Reconstruct a held-out PHerc. 1667 column; true vs mismatched context.",
  },
  "locr-choice": {
    title: "LOC-R · candidate attribution",
    blurb: "Does a candidate statement belong to the missing column? Chance = 0.5.",
  },
};

const percent = (value: number) => `${(value * 100).toFixed(0)}%`;

function ResultTable({ rows }: { rows: Aggregate[] }) {
  return (
    <div className="overflow-x-auto rounded-2xl border border-zinc-800">
      <table className="w-full min-w-[860px] text-left text-sm">
        <thead className="bg-zinc-900/60 text-xs uppercase tracking-wider text-zinc-500">
          <tr>
            <th className="px-4 py-3 font-medium">Arm</th>
            <th className="px-4 py-3 font-medium">Pack</th>
            <th className="px-4 py-3 text-right font-medium">n</th>
            <th className="px-4 py-3 text-right font-medium">Citation recall</th>
            <th className="px-4 py-3 text-right font-medium">Fact recall</th>
            <th className="px-4 py-3 text-right font-medium">Choice acc</th>
            <th className="px-4 py-3 text-right font-medium">Answer F1</th>
            <th className="px-4 py-3 text-right font-medium">Cached</th>
            <th className="px-4 py-3 text-right font-medium">Latency</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-zinc-800/70">
          {rows.map((row) => (
            <tr key={`${row.arm}-${row.pack}`} className="bg-zinc-950/40">
              <td className="px-4 py-3 font-medium">{row.arm}</td>
              <td className="px-4 py-3 text-zinc-400">{row.pack}</td>
              <td className="px-4 py-3 text-right tabular-nums">{row.n}</td>
              <td className="px-4 py-3 text-right">
                <Badge
                  level={
                    row.citationRecall >= 0.75
                      ? "green"
                      : row.citationRecall >= 0.4
                        ? "amber"
                        : "red"
                  }
                >
                  {percent(row.citationRecall)}
                </Badge>
              </td>
              <td className="px-4 py-3 text-right tabular-nums">
                {row.factRecall == null ? "–" : percent(row.factRecall)}
              </td>
              <td className="px-4 py-3 text-right tabular-nums">
                {row.choiceAccuracy == null ? "–" : percent(row.choiceAccuracy)}
              </td>
              <td className="px-4 py-3 text-right tabular-nums">
                {row.answerF1.toFixed(3)}
              </td>
              <td className="px-4 py-3 text-right tabular-nums text-zinc-400">
                {Math.round(row.cachedTokens).toLocaleString()}
              </td>
              <td className="px-4 py-3 text-right tabular-nums text-zinc-400">
                {row.latencyS.toFixed(1)}s
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export default function LabPage() {
  const rows = aggregate(loadResults());
  const grouped = new Map<string, Aggregate[]>();
  for (const row of rows) {
    const key = `${row.experiment}|${row.revision}`;
    grouped.set(key, [...(grouped.get(key) ?? []), row]);
  }
  const order = Object.keys(EXPERIMENTS);
  const groups = [...grouped.entries()]
    .map(([key, items]) => {
      const [experiment, revision] = key.split("|");
      return { experiment, revision, rows: items };
    })
    .sort((a, b) => {
      const ai = order.indexOf(a.experiment);
      const bi = order.indexOf(b.experiment);
      return (
        (ai === -1 ? 99 : ai) - (bi === -1 ? 99 : bi) ||
        b.revision.localeCompare(a.revision)
      );
    });

  return (
    <div className="space-y-12">
      <header className="max-w-3xl space-y-4">
        <p className="text-xs uppercase tracking-[0.3em] text-emerald-400">
          Module 1
        </p>
        <h1 className="text-3xl font-semibold tracking-tight md:text-4xl">
          The Lost Library Lab
        </h1>
        <p className="leading-relaxed text-zinc-400">
          An empirical benchmark for long-context document intelligence on
          indirect tradition. Four controls separate in-context reading from
          pretraining memorization: zero-context ablation, counterfactual
          entity swap, a RAG baseline, and a 100K→3.5M scaling ladder.
        </p>
      </header>

      {groups.length === 0 ? (
        <p className="rounded-2xl border border-zinc-800 bg-zinc-900/30 p-6 text-sm text-zinc-500">
          No benchmark records yet. Run{" "}
          <code className="text-zinc-300">scripts/run_benchmarks.py</code>.
        </p>
      ) : (
        groups.map((group) => {
          const meta = EXPERIMENTS[group.experiment] ?? {
            title: group.experiment,
            blurb: "",
          };
          return (
            <section
              key={`${group.experiment}-${group.revision}`}
              className="space-y-4"
            >
              <div>
                <h2 className="text-xl font-semibold">
                  {meta.title}
                  {group.revision ? ` · ${group.revision}` : ""}
                </h2>
                {meta.blurb && (
                  <p className="mt-1 text-sm text-zinc-400">{meta.blurb}</p>
                )}
              </div>
              <ResultTable rows={group.rows} />
            </section>
          );
        })
      )}

      <section className="grid gap-4 md:grid-cols-2">
        {Object.entries(ARM_NOTES).map(([arm, note]) => (
          <div
            key={arm}
            className="rounded-xl border border-zinc-800 bg-zinc-900/30 p-4"
          >
            <p className="font-mono text-sm text-emerald-300">{arm}</p>
            <p className="mt-1 text-sm leading-relaxed text-zinc-400">{note}</p>
          </div>
        ))}
      </section>
    </div>
  );
}
