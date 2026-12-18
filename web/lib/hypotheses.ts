import fs from "node:fs";
import path from "node:path";

export type LedgerCitation = {
  citation: string;
  resolved: boolean;
  badge: string;
  support?: number | null;
  passage?: string | null;
};

export type LedgerHypothesis = {
  id: string;
  title: string;
  claim: string;
  query: string;
  status: string;
  badge: string;
  confidence: { min: number; mean: number };
  citations: LedgerCitation[];
  unresolved: string[];
  provenance: string;
};

export type Ledger = {
  counts: Record<string, number>;
  hypotheses: LedgerHypothesis[];
};

function dataFile(...parts: string[]): string | null {
  const candidates = [
    path.join(process.cwd(), "data", ...parts),
    path.join(process.cwd(), "..", "data", ...parts),
  ];
  for (const candidate of candidates) {
    if (fs.existsSync(/* turbopackIgnore: true */ candidate)) return candidate;
  }
  return null;
}

export function loadHypotheses(): Ledger | null {
  const file = dataFile("hypotheses.json");
  if (!file) return null;
  return JSON.parse(
    fs.readFileSync(/* turbopackIgnore: true */ file, "utf8"),
  ) as Ledger;
}

export function loadChronology(): Record<
  string,
  { author: string; work: string; date: string; authenticity: string }
> {
  const file = dataFile("manifests", "chronology.json");
  if (!file) return {};
  return JSON.parse(fs.readFileSync(/* turbopackIgnore: true */ file, "utf8"));
}
