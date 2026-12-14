import { loadCatalog } from "@/lib/archive";

export const dynamic = "force-dynamic";

const LANGUAGE_NAMES: Record<string, string> = {
  grc: "Ancient Greek",
  el: "Greek (tagged el)",
  eng: "English",
  lat: "Latin",
  la: "Latin (tagged la)",
  deu: "German",
  fre: "French",
  ita: "Italian",
  ara: "Arabic",
  cop: "Coptic",
  "?": "Unclassified",
};

const KNOWN_GAPS = [
  "The 3.5M benchmark pack holds only four Platonic works (Gorgias, Hippias Major, Cleitophon, Epinomis); no Greek Plato.",
  "No Aristotle in the benchmark pack; no Seventh Letter; no Plato Letters.",
  "Herculaneum is limited to PHerc. 1667 and the Paris 4 excerpts.",
  "Dates and authenticity are not in the corpus; they come from the hand-curated chronology file.",
];

const human = (value: number) =>
  value >= 1_000_000
    ? `${(value / 1_000_000).toFixed(1)}M`
    : value >= 1_000
      ? `${(value / 1_000).toFixed(0)}K`
      : String(value);

export default function CoveragePage() {
  const catalog = loadCatalog();
  const entries = Object.values(catalog);
  const totalTokens = entries.reduce((sum, entry) => sum + entry.approx_tokens, 0);

  const byLanguage = new Map<string, { docs: number; tokens: number }>();
  const byAuthor = new Map<string, { docs: number; tokens: number }>();
  const editions = new Map<string, number>();
  for (const entry of entries) {
    const language = entry.language || "?";
    const lang = byLanguage.get(language) ?? { docs: 0, tokens: 0 };
    byLanguage.set(language, {
      docs: lang.docs + 1,
      tokens: lang.tokens + entry.approx_tokens,
    });
    const author = entry.author || "(unattributed)";
    const row = byAuthor.get(author) ?? { docs: 0, tokens: 0 };
    byAuthor.set(author, { docs: row.docs + 1, tokens: row.tokens + entry.approx_tokens });
    if (entry.author) {
      const key = `${entry.author}|${entry.title}`;
      editions.set(key, (editions.get(key) ?? 0) + 1);
    }
  }
  const languages = [...byLanguage.entries()].sort((a, b) => b[1].tokens - a[1].tokens);
  const authors = [...byAuthor.entries()].sort((a, b) => b[1].tokens - a[1].tokens);
  const duplicateEditions = [...editions.entries()].filter(([, count]) => count > 1);

  return (
    <div className="space-y-10">
      <header className="max-w-3xl space-y-4">
        <p className="text-xs uppercase tracking-[0.3em] text-emerald-400">
          Archive
        </p>
        <h1 className="text-3xl font-semibold tracking-tight md:text-4xl">
          Coverage Dashboard
        </h1>
        <p className="leading-relaxed text-zinc-400">
          What this archive actually contains, so a missing source is never
          mistaken for a missing fact. {entries.length.toLocaleString()}{" "}
          documents, ~{human(totalTokens)} tokens on disk.
        </p>
        <p className="rounded-xl border border-amber-500/30 bg-amber-500/5 px-4 py-3 text-sm text-amber-200/90">
          Absence from this archive is not absence from history. &quot;No
          evidence in this archive&quot; and &quot;no historical evidence
          exists&quot; are different claims.
        </p>
      </header>

      <section className="space-y-4">
        <h2 className="text-xl font-semibold">Languages</h2>
        <div className="overflow-x-auto rounded-2xl border border-zinc-800">
          <table className="w-full min-w-[480px] text-left text-sm">
            <thead className="bg-zinc-900/60 text-xs uppercase tracking-wider text-zinc-500">
              <tr>
                <th className="px-4 py-3 font-medium">Language</th>
                <th className="px-4 py-3 text-right font-medium">Documents</th>
                <th className="px-4 py-3 text-right font-medium">Approx. tokens</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-zinc-800/70">
              {languages.map(([language, row]) => (
                <tr key={language} className="bg-zinc-950/40">
                  <td className="px-4 py-3">{LANGUAGE_NAMES[language] ?? language}</td>
                  <td className="px-4 py-3 text-right tabular-nums">{row.docs}</td>
                  <td className="px-4 py-3 text-right tabular-nums">{human(row.tokens)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className="space-y-4">
        <h2 className="text-xl font-semibold">Largest authors</h2>
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {authors.slice(0, 12).map(([author, row]) => (
            <div key={author} className="rounded-xl border border-zinc-800 bg-zinc-900/30 p-4">
              <p className="truncate text-sm font-medium">{author}</p>
              <p className="mt-1 text-xs text-zinc-500">
                {row.docs} documents · ~{human(row.tokens)} tokens
              </p>
            </div>
          ))}
        </div>
      </section>

      <section className="grid gap-6 md:grid-cols-2">
        <div className="rounded-2xl border border-zinc-800 bg-zinc-900/30 p-6">
          <h2 className="text-lg font-semibold">Known gaps</h2>
          <ul className="mt-3 space-y-2 text-sm text-zinc-400">
            {KNOWN_GAPS.map((gap) => (
              <li key={gap}>· {gap}</li>
            ))}
          </ul>
        </div>
        <div className="rounded-2xl border border-zinc-800 bg-zinc-900/30 p-6">
          <h2 className="text-lg font-semibold">Duplicate editions</h2>
          <p className="mt-2 text-sm text-zinc-400">
            {duplicateEditions.length} author/work pairs have more than one
            edition on disk (e.g. Greek original plus translation). The packer
            deduplicates identical text.
          </p>
          <ul className="mt-3 space-y-1 text-xs text-zinc-500">
            {duplicateEditions.slice(0, 8).map(([key, count]) => (
              <li key={key}>
                {key.replace("|", " · ")} ×{count}
              </li>
            ))}
          </ul>
        </div>
      </section>

      <section className="rounded-2xl border border-zinc-800 bg-zinc-900/30 p-6 text-sm text-zinc-400">
        <h2 className="text-lg font-semibold text-zinc-200">What runs where</h2>
        <p className="mt-2">
          The deployed app serves the 100K, 500K and 1.5M packs plus the
          Herculaneum topic for live queries. The 3.5M and 3.8M packs stay
          local for offline runs; the 3.5M results shown here are precomputed
          JSON, not a live pack load.
        </p>
      </section>
    </div>
  );
}
