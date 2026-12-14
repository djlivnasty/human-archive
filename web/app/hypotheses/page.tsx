import fs from "node:fs";
import path from "node:path";
import { Badge } from "@/components/Badge";

export const dynamic = "force-dynamic";

type Citation = {
  citation: string;
  resolved: boolean;
  badge: string;
  support?: number | null;
  passage?: string | null;
};

type Hypothesis = {
  id: string;
  title: string;
  claim: string;
  query: string;
  status: string;
  badge: string;
  confidence: { min: number; mean: number };
  citations: Citation[];
  unresolved: string[];
  metrics: Record<string, number | null>;
  provenance: string;
};

type Ledger = {
  note: string;
  counts: Record<string, number>;
  hypotheses: Hypothesis[];
};

const STATUS_BADGE: Record<string, string> = {
  supported: "green",
  contested: "amber",
  unresolved: "red",
};

function loadLedger(): Ledger | null {
  const file = path.join(process.cwd(), "data", "hypotheses.json");
  if (!fs.existsSync(file)) return null;
  const ledger = JSON.parse(fs.readFileSync(file, "utf8")) as Ledger;
  const rank: Record<string, number> = { supported: 0, contested: 1, unresolved: 2 };
  ledger.hypotheses = [...ledger.hypotheses].sort(
    (a, b) => (rank[a.status] ?? 3) - (rank[b.status] ?? 3) || a.id.localeCompare(b.id),
  );
  return ledger;
}

const percent = (value: number) => `${(value * 100).toFixed(0)}%`;

export default function HypothesesPage() {
  const ledger = loadLedger();

  return (
    <div className="space-y-10">
      <header className="max-w-3xl space-y-4">
        <p className="text-xs uppercase tracking-[0.3em] text-emerald-400">
          Evidence
        </p>
        <h1 className="text-3xl font-semibold tracking-tight md:text-4xl">
          The Hypothesis Ledger
        </h1>
        <p className="leading-relaxed text-zinc-400">
          Each row is an interpretation, explicitly labelled as a hypothesis,
          with every citation audited by Snap 1.3. Green means the archive
          supports it, amber means mixed support, red means it could not be
          grounded. Nothing here is presented as recovered text.
        </p>
        {ledger && (
          <div className="flex flex-wrap gap-2 text-xs">
            {Object.entries(ledger.counts).map(([status, count]) => (
              <Badge key={status} level={STATUS_BADGE[status] ?? "red"}>
                {count} {status}
              </Badge>
            ))}
          </div>
        )}
      </header>

      {!ledger ? (
        <p className="rounded-2xl border border-zinc-800 bg-zinc-900/30 p-6 text-sm text-zinc-500">
          No ledger yet. Run{" "}
          <code className="text-zinc-300">scripts/build_ledger.py</code>.
        </p>
      ) : (
        <section className="space-y-8">
          {ledger.hypotheses.map((hypothesis) => (
            <article
              key={hypothesis.id}
              className="rounded-2xl border border-zinc-800 bg-zinc-900/30 p-6"
            >
              <div className="flex flex-wrap items-center justify-between gap-3">
                <h2 className="text-lg font-semibold">{hypothesis.title}</h2>
                <div className="flex items-center gap-2">
                  <Badge level={STATUS_BADGE[hypothesis.status] ?? "red"}>
                    {hypothesis.status}
                  </Badge>
                  <span className="text-xs text-zinc-500">
                    min {percent(hypothesis.confidence.min)} · mean{" "}
                    {percent(hypothesis.confidence.mean)}
                  </span>
                  <a
                    href={`/api/dossier?id=${hypothesis.id}`}
                    className="text-xs text-emerald-300 underline-offset-2 hover:underline"
                  >
                    dossier
                  </a>
                </div>
              </div>

              <p className="mt-3 text-sm text-zinc-400">
                <span className="text-zinc-500">Question:</span>{" "}
                {hypothesis.query}
              </p>
              {hypothesis.claim !== hypothesis.title && (
                <p className="mt-2 text-sm text-zinc-300">
                  <span className="text-zinc-500">Claim:</span>{" "}
                  {hypothesis.claim}
                </p>
              )}

              <div className="mt-5 grid gap-2 sm:grid-cols-2">
                {hypothesis.citations.map((citation) => (
                  <details
                    key={citation.citation}
                    className="rounded-lg border border-zinc-800 bg-zinc-950/50 text-xs"
                  >
                    <summary className="flex cursor-pointer items-center justify-between gap-3 px-3 py-2">
                      <span className="truncate font-mono text-zinc-400">
                        {citation.citation}
                      </span>
                      <Badge level={citation.badge}>
                        {citation.resolved
                          ? percent(citation.support ?? 0)
                          : "unresolved"}
                      </Badge>
                    </summary>
                    <p className="border-t border-zinc-800 px-3 py-2 leading-relaxed text-zinc-500">
                      {citation.passage ?? "passage not available"}
                    </p>
                  </details>
                ))}
              </div>

              {hypothesis.unresolved.length > 0 && (
                <p className="mt-4 text-xs text-rose-300/80">
                  Unresolved citations (not present in the archive):{" "}
                  {hypothesis.unresolved.join(", ")}
                </p>
              )}

              <div className="mt-4 flex flex-wrap gap-x-5 gap-y-1 text-xs text-zinc-500">
                {hypothesis.metrics.citation_recall != null && (
                  <span>
                    citation recall{" "}
                    {percent(Number(hypothesis.metrics.citation_recall))}
                  </span>
                )}
                {hypothesis.metrics.fact_recall != null && (
                  <span>
                    fact recall {percent(Number(hypothesis.metrics.fact_recall))}
                  </span>
                )}
                {hypothesis.metrics.latency_s != null && (
                  <span>{Number(hypothesis.metrics.latency_s).toFixed(0)}s</span>
                )}
                <span>{hypothesis.provenance}</span>
              </div>
            </article>
          ))}
        </section>
      )}
    </div>
  );
}
