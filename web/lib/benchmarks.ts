import fs from "node:fs";
import path from "node:path";

export type BenchRecord = {
  query_id: string;
  arm: string;
  pack: string;
  experiment: string;
  revision: string;
  sample?: number;
  retriever?: string | null;
  citation_precision?: number;
  citation_recall?: number;
  answer_f1?: number;
  fact_recall?: number | null;
  choice_correct?: boolean | null;
  cached_tokens?: number;
  latency_s?: number;
  prompt_tokens?: number;
  error?: string | null;
};

export type Aggregate = {
  experiment: string;
  revision: string;
  arm: string;
  pack: string;
  n: number;
  citationRecall: number;
  factRecall: number | null;
  choiceAccuracy: number | null;
  answerF1: number;
  cachedTokens: number;
  latencyS: number;
};

function resultsDir(): string | null {
  const candidates = [
    path.join(process.cwd(), "data", "results"),
    path.join(process.cwd(), "..", "benchmarks", "results"),
  ];
  for (const candidate of candidates) {
    if (fs.existsSync(/* turbopackIgnore: true */ candidate)) return candidate;
  }
  return null;
}

export function loadResults(): BenchRecord[] {
  const dir = resultsDir();
  if (!dir) return [];
  const records: BenchRecord[] = [];
  for (const file of fs
    .readdirSync(/* turbopackIgnore: true */ dir)
    .filter((name) => name.endsWith(".jsonl"))) {
    const stem = file.replace(/\.jsonl$/, "");
    const revisionMatch = stem.match(/-r(\d+)$/);
    const revision = revisionMatch ? `r${revisionMatch[1]}` : "";
    const experiment = revisionMatch
      ? stem.slice(0, -revisionMatch[0].length)
      : stem;
    const filePath = path.join(/* turbopackIgnore: true */ dir, file);
    const text = fs.readFileSync(/* turbopackIgnore: true */ filePath, "utf8");
    for (const line of text.split("\n")) {
      if (!line.trim()) continue;
      try {
        const record = JSON.parse(line) as BenchRecord;
        if (!record.error) records.push({ ...record, experiment, revision });
      } catch {
        // a run may be mid-write; ignore the partial line
      }
    }
  }
  return records;
}

export function aggregate(records: BenchRecord[]): Aggregate[] {
  const groups = new Map<string, BenchRecord[]>();
  for (const record of records) {
    const key = `${record.experiment}|${record.revision}|${record.arm}|${record.pack}`;
    groups.set(key, [...(groups.get(key) ?? []), record]);
  }
  const mean = (values: number[]) =>
    values.reduce((sum, value) => sum + value, 0) / Math.max(1, values.length);
  return [...groups.entries()]
    .map(([key, rows]) => {
      const [experiment, revision, arm, pack] = key.split("|");
      const facts = rows
        .map((row) => row.fact_recall)
        .filter((value): value is number => value != null);
      const choices = rows
        .map((row) => row.choice_correct)
        .filter((value): value is boolean => value != null);
      return {
        experiment,
        revision,
        arm,
        pack,
        n: rows.length,
        citationRecall: mean(rows.map((row) => row.citation_recall ?? 0)),
        factRecall: facts.length ? mean(facts) : null,
        choiceAccuracy: choices.length ? mean(choices.map(Number)) : null,
        answerF1: mean(rows.map((row) => row.answer_f1 ?? 0)),
        cachedTokens: mean(rows.map((row) => row.cached_tokens ?? 0)),
        latencyS: mean(rows.map((row) => row.latency_s ?? 0)),
      };
    })
    .sort(
      (a, b) =>
        a.experiment.localeCompare(b.experiment) ||
        b.revision.localeCompare(a.revision) ||
        a.arm.localeCompare(b.arm) ||
        a.pack.localeCompare(b.pack),
    );
}
