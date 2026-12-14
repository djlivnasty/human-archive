import { loadChronology, loadHypotheses } from "@/lib/hypotheses";

export const runtime = "nodejs";

export async function GET(request: Request) {
  const id = new URL(request.url).searchParams.get("id");
  const ledger = loadHypotheses();
  const entry = ledger?.hypotheses.find((item) => item.id === id);
  if (!entry) {
    return new Response("unknown hypothesis", { status: 404 });
  }
  const chronology = loadChronology();

  const lines = [
    `# ${entry.title}`,
    "",
    `**Status:** ${entry.status} (${entry.badge}) · **confidence:** min ${entry.confidence.min.toFixed(2)}, mean ${entry.confidence.mean.toFixed(2)}`,
    "",
    "## Claim",
    "",
    entry.claim,
    "",
    "## Research question",
    "",
    entry.query,
    "",
    "## Evidence",
    "",
    "| Citation | Author / work | Date | Support | Passage |",
    "|---|---|---|---:|---|",
  ];
  for (const citation of entry.citations) {
    const docId = citation.citation.split(":")[0];
    const meta = chronology[docId];
    const passage = (citation.passage ?? "not available")
      .replace(/\|/g, "/")
      .replace(/\n/g, " ")
      .slice(0, 220);
    lines.push(
      `| ${citation.citation} | ${meta?.author ?? "?"} / ${meta?.work ?? "?"} | ${meta?.date ?? "?"} | ${citation.support ?? citation.badge} | ${passage} |`,
    );
  }
  lines.push("", "## Unresolved citations", "");
  lines.push(...(entry.unresolved.length ? entry.unresolved.map((item) => `- ${item}`) : ["- none"]));
  lines.push("", "## What this does not show", "");
  lines.push(
    "- A high support score means the passage supports the claim as phrased; it does not make the claim historically true.",
    "- Unresolved citations are not evidence; they are tags the archive does not contain.",
    "- No independent scholar has reviewed this entry.",
    "",
    "## Provenance",
    "",
    entry.provenance,
    "",
  );

  return new Response(lines.join("\n"), {
    headers: {
      "Content-Type": "text/markdown; charset=utf-8",
      "Content-Disposition": `attachment; filename="${entry.id}.md"`,
    },
  });
}
