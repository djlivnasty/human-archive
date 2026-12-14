import fs from "node:fs";
import path from "node:path";
import { Badge } from "@/components/Badge";

export const dynamic = "force-dynamic";

type Side = { citation: string; attribution: string; passage: string };
type Lead = {
  id: string;
  title: string;
  doctrine: string;
  status: string;
  note: string;
  falsifier: string;
  sides: Side[];
};

const STATUS_BADGE: Record<string, string> = {
  "established in modern scholarship": "green",
  "obscure but documented": "amber",
  "not yet checked against the literature": "red",
};

function loadLeads(): { note: string; leads: Lead[] } | null {
  const file = path.join(process.cwd(), "data", "discoveries.json");
  if (!fs.existsSync(file)) return null;
  return JSON.parse(fs.readFileSync(file, "utf8"));
}

export default function DiscoveriesPage() {
  const data = loadLeads();
  const counts = new Map<string, number>();
  for (const lead of data?.leads ?? []) {
    counts.set(lead.status, (counts.get(lead.status) ?? 0) + 1);
  }

  return (
    <div className="space-y-10">
      <header className="max-w-3xl space-y-4">
        <p className="text-xs uppercase tracking-[0.3em] text-emerald-400">
          Discoveries
        </p>
        <h1 className="text-3xl font-semibold tracking-tight md:text-4xl">
          Leads from the archive
        </h1>
        <p className="leading-relaxed text-zinc-400">
          Source conflicts found by reading whole shelves at once. Each is a
          lead, not a discovery: the evidence is shown, the literature status is
          labelled, and nothing is called new until independent scholarship says
          so.
        </p>
        {data && (
          <div className="flex flex-wrap gap-2 text-xs">
            {[...counts.entries()].map(([status, count]) => (
              <Badge key={status} level={STATUS_BADGE[status] ?? "red"}>
                {count} {status}
              </Badge>
            ))}
          </div>
        )}
      </header>

      {!data ? (
        <p className="rounded-2xl border border-zinc-800 bg-zinc-900/30 p-6 text-sm text-zinc-500">
          No leads yet. Run{" "}
          <code className="text-zinc-300">scripts/build_discoveries.py</code>.
        </p>
      ) : (
        <section className="space-y-6">
          {data.leads.map((lead) => (
            <article
              key={lead.id}
              className="rounded-2xl border border-zinc-800 bg-zinc-900/30 p-6"
            >
              <div className="flex flex-wrap items-start justify-between gap-3">
                <h2 className="text-lg font-semibold">{lead.title}</h2>
                <Badge level={STATUS_BADGE[lead.status] ?? "red"}>
                  {lead.status}
                </Badge>
              </div>
              <p className="mt-2 text-sm text-zinc-400">{lead.doctrine}</p>

              <div className="mt-4 space-y-2">
                {lead.sides.map((side) => (
                  <details
                    key={side.citation}
                    className="rounded-lg border border-zinc-800 bg-zinc-950/50 text-xs"
                  >
                    <summary className="flex cursor-pointer flex-wrap items-center justify-between gap-2 px-3 py-2">
                      <span className="font-mono text-zinc-400">{side.citation}</span>
                      <span className="text-emerald-300/80">{side.attribution}</span>
                    </summary>
                    <p className="border-t border-zinc-800 px-3 py-2 leading-relaxed text-zinc-500">
                      {side.passage}
                    </p>
                  </details>
                ))}
              </div>

              <dl className="mt-4 space-y-2 text-xs text-zinc-500">
                <div>
                  <dt className="inline text-zinc-400">Literature: </dt>
                  <dd className="inline">{lead.note}</dd>
                </div>
                <div>
                  <dt className="inline text-zinc-400">What would settle it: </dt>
                  <dd className="inline">{lead.falsifier}</dd>
                </div>
              </dl>
            </article>
          ))}
        </section>
      )}

      <p className="text-xs leading-relaxed text-zinc-500">
        Method: the whole doxography shelf (Diogenes Laertius, Pseudo-Plutarch,
        Plutarch; ~3M tokens) was read in one request to locate conflicts, then
        every citation was checked against the archive and, where possible,
        against modern scholarship. Conflicts that turned out to be already
        established are kept and labelled rather than removed.
      </p>
    </div>
  );
}
