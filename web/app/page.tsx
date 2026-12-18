import Link from "next/link";
import { loadManifest } from "@/lib/archive";

export const dynamic = "force-dynamic";

const MODULES = [
  {
    href: "/city",
    kicker: "Case file",
    title: "The City That Forgot Plato",
    body: "A playable archive case: erase Plato's books and watch two whole-archive Savant runs decide what the plaque can still honestly say.",
  },
  {
    href: "/lab",
    kicker: "Module 1",
    title: "The Lost Library Lab",
    body: "An empirical benchmark for 4M-token document intelligence: zero-context ablation, counterfactual entity swap, RAG baseline, and a 100K→3.5M scaling ladder.",
  },
  {
    href: "/workbench",
    kicker: "Module 2",
    title: "Herculaneum & Archive Workbench",
    body: "Pre-cached flagship investigations, a live query bar over topic slices, and a dual-model citation gate that scores every hypothesis.",
  },
];

const SOURCE_LABELS: Record<string, string> = {
  perseus_eng: "Perseus English",
  oracc_eng: "Oracc / SAAo",
  greek_wit: "Greek witnesses",
  vesuvius: "PHerc. 1667",
};

export default function Home() {
  const manifest = loadManifest("3500k");
  const sources = Object.entries(manifest.source_tokens).sort(
    (a, b) => b[1] - a[1],
  );

  return (
    <div className="space-y-14">
      <section className="max-w-3xl space-y-5">
        <p className="text-xs uppercase tracking-[0.3em] text-emerald-400">
          SubQ · macro-scale AI archaeology
        </p>
        <h1 className="text-4xl font-semibold tracking-tight md:text-5xl">
          Reading the library that did not survive.
        </h1>
        <p className="text-lg leading-relaxed text-zinc-400">
          The Human Archive holds a deterministically tagged corpus of
          Mediterranean and Near Eastern antiquity in attention at once. It is
          built for indirect tradition: reconstructing lost arguments,
          testing hypotheses on fragmentary scrolls, and correlating records
          across civilizations.
        </p>
      </section>

      <section className="grid gap-5 md:grid-cols-2">
        {MODULES.map((module) => (
          <Link
            key={module.href}
            href={module.href}
            className="group rounded-2xl border border-zinc-800 bg-zinc-900/40 p-6 transition hover:border-emerald-500/50 hover:bg-zinc-900"
          >
            <p className="text-xs uppercase tracking-widest text-zinc-500">
              {module.kicker}
            </p>
            <h2 className="mt-2 text-xl font-semibold group-hover:text-emerald-300">
              {module.title}
            </h2>
            <p className="mt-3 text-sm leading-relaxed text-zinc-400">
              {module.body}
            </p>
          </Link>
        ))}
      </section>

      <section className="rounded-2xl border border-zinc-800 bg-zinc-900/30 p-6">
        <div className="flex flex-wrap items-baseline justify-between gap-3">
          <h2 className="text-lg font-semibold">The 3.5M-token archive</h2>
          <p className="text-sm text-zinc-500">
            {manifest.tokens_proxy.toLocaleString()} proxy tokens ·{" "}
            {manifest.sections.toLocaleString()} tagged sections · sha{" "}
            {manifest.sha256.slice(0, 8)}
          </p>
        </div>
        <dl className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {sources.map(([name, tokens]) => (
            <div
              key={name}
              className="rounded-xl border border-zinc-800 bg-zinc-950/60 p-4"
            >
              <dt className="text-xs uppercase tracking-wider text-zinc-500">
                {SOURCE_LABELS[name] ?? name}
              </dt>
              <dd className="mt-1 text-2xl font-semibold tabular-nums">
                {(tokens / 1000).toFixed(0)}K
              </dd>
            </div>
          ))}
        </dl>
        <p className="mt-6 text-xs leading-relaxed text-zinc-500">
          Every section is tagged <code>[DOC_ID:SECTION]</code>. Packs are
          nested: the 100K pack is an exact prefix of the 500K pack, and so on
          through 3.5M.
        </p>
      </section>

      <section className="text-xs leading-relaxed text-zinc-500">
        <h2 className="text-sm font-semibold text-zinc-300">Sources &amp; licenses</h2>
        <p className="mt-2">
          Perseus Digital Library (CC BY-SA 4.0) · State Archives of Assyria
          Online, Oracc (CC BY-SA 3.0) · First1KGreek (per text) · PHerc. 1667
          transcription from arXiv 2606.29085v2 · PHerc. Paris 4 excerpts from
          the Vesuvius Challenge Grand Prize materials (CC BY-NC 4.0). Full
          attribution in <code>DATA_LICENSES.md</code>.
        </p>
      </section>
    </div>
  );
}
