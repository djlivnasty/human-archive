import fs from "node:fs";
import path from "node:path";
import { Badge } from "@/components/Badge";
import { QueryForm } from "@/components/QueryForm";

export const dynamic = "force-dynamic";

type GateCitation = {
  citation: string;
  badge: string;
  support?: number;
  normalized_score?: number;
  resolved: boolean;
};

type Flagship = {
  id: string;
  title: string;
  pack: string;
  query: string;
  answer: string;
  citations: string[];
  gate: {
    aggregate_badge: string;
    min_support: number;
    mean_support: number;
    results: GateCitation[];
  };
  metrics: Record<string, number | null>;
  provenance: string;
};

function loadFlagships(): Flagship[] {
  const dir = path.join(process.cwd(), "data", "flagship");
  if (!fs.existsSync(dir)) return [];
  const rank: Record<string, number> = { green: 0, amber: 1, red: 2 };
  return fs
    .readdirSync(dir)
    .filter((name) => name.endsWith(".json") && name !== "passages.json")
    .sort()
    .map((name) => JSON.parse(fs.readFileSync(path.join(dir, name), "utf8")) as Flagship)
    .sort((a, b) => (rank[a.gate.aggregate_badge] ?? 3) - (rank[b.gate.aggregate_badge] ?? 3));
}

function loadPassages(): Record<string, string> {
  const file = path.join(process.cwd(), "data", "flagship", "passages.json");
  if (!fs.existsSync(file)) return {};
  return JSON.parse(fs.readFileSync(file, "utf8")) as Record<string, string>;
}

export default function WorkbenchPage() {
  const flagships = loadFlagships();
  const passages = loadPassages();

  return (
    <div className="space-y-12">
      <header className="max-w-3xl space-y-4">
        <p className="text-xs uppercase tracking-[0.3em] text-emerald-400">
          Module 2
        </p>
        <h1 className="text-3xl font-semibold tracking-tight md:text-4xl">
          Herculaneum &amp; Archive Workbench
        </h1>
        <p className="leading-relaxed text-zinc-400">
          Pre-cached investigations at full archive scale, each hypothesis
          audited citation by citation with Snap 1.3. The live query bar runs
          against server-side topic slices only; the corpus never leaves the
          server.
        </p>
      </header>

      <section className="space-y-8">
        {flagships.length === 0 ? (
          <p className="rounded-2xl border border-zinc-800 bg-zinc-900/30 p-6 text-sm text-zinc-500">
            No flagship investigations yet. Export one to{" "}
            <code className="text-zinc-300">web/data/flagship/</code>.
          </p>
        ) : (
          flagships.map((item) => (
            <article
              key={item.id}
              className="rounded-2xl border border-zinc-800 bg-zinc-900/30 p-6"
            >
              <div className="flex flex-wrap items-center justify-between gap-3">
                <h2 className="text-xl font-semibold">{item.title}</h2>
                <Badge level={item.gate.aggregate_badge}>
                  {item.gate.aggregate_badge} · min support{" "}
                  {(item.gate.min_support * 100).toFixed(0)}%
                </Badge>
              </div>
              <p className="mt-3 text-sm text-zinc-400">
                <span className="text-zinc-500">Query:</span> {item.query}
              </p>
              {item.gate.aggregate_badge !== "green" && (
                <p className="mt-2 text-xs text-amber-300/80">
                  Failure case, shown on purpose: the gate could not ground every
                  citation, so the answer is not presented as reliable.
                </p>
              )}
              <div className="mt-5 whitespace-pre-wrap text-sm leading-relaxed text-zinc-300">
                {item.answer}
              </div>
              <div className="mt-6 grid gap-2 sm:grid-cols-2">
                {item.gate.results.map((result) => (
                  <details
                    key={result.citation}
                    className="rounded-lg border border-zinc-800 bg-zinc-950/50 text-xs"
                  >
                    <summary className="flex cursor-pointer items-center justify-between gap-3 px-3 py-2">
                      <span className="truncate font-mono text-zinc-400">
                        {result.citation}
                      </span>
                      <Badge level={result.badge}>
                        {result.resolved
                          ? `${((result.support ?? 0) * 100).toFixed(0)}%`
                          : "unresolved"}
                      </Badge>
                    </summary>
                    <p className="border-t border-zinc-800 px-3 py-2 leading-relaxed text-zinc-500">
                      {passages[result.citation] ?? "passage not available"}
                    </p>
                  </details>
                ))}
              </div>
              <div className="mt-4 flex flex-wrap gap-x-5 gap-y-1 text-xs text-zinc-500">
                {item.metrics.citation_recall != null && (
                  <span>
                    citation recall{" "}
                    {(Number(item.metrics.citation_recall) * 100).toFixed(0)}%
                  </span>
                )}
                {item.metrics.fact_recall != null && (
                  <span>
                    fact recall {(Number(item.metrics.fact_recall) * 100).toFixed(0)}%
                  </span>
                )}
                {item.metrics.latency_s != null && (
                  <span>{Number(item.metrics.latency_s).toFixed(0)}s</span>
                )}
                {item.metrics.prompt_tokens != null && (
                  <span>
                    {Number(item.metrics.prompt_tokens).toLocaleString()} prompt
                    tokens
                  </span>
                )}
                {item.metrics.cached_tokens != null && (
                  <span>
                    {Number(item.metrics.cached_tokens).toLocaleString()} cached
                  </span>
                )}
              </div>
              <p className="mt-4 text-xs text-zinc-500">{item.provenance}</p>
            </article>
          ))
        )}
      </section>

      <section className="rounded-2xl border border-zinc-800 bg-zinc-900/30 p-6">
        <h2 className="text-xl font-semibold">Live query</h2>
        {process.env.ALLOW_PUBLIC_API === "1" ? (
          <>
            <p className="mt-2 text-sm text-zinc-400">
              Runs against a server-side topic slice. Long-context answers can
              take a few minutes; the request is not streamed in V1.
            </p>
            <QueryForm packs={["herculaneum", "100k", "500k", "1500k"]} />
          </>
        ) : (
          <p className="mt-2 text-sm text-zinc-400">
            Live model calls are disabled in this public demo to protect API
            credits. The precomputed investigations above are fully available.
          </p>
        )}
      </section>
    </div>
  );
}
