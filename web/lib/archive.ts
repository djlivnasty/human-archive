import fs from "node:fs";
import path from "node:path";

export type Section = {
  doc_id: string;
  section: string;
  text: string;
  source: string;
  license: string;
  tokens: number;
};

export const PACKS = ["100k", "500k", "1500k", "3500k"] as const;
export type PackName = (typeof PACKS)[number];

const packCache = new Map<string, Section[]>();

function tryResolveFile(
  kind: "packs" | "manifests" | "topics",
  name: string,
): string | null {
  const candidates = [
    path.join(process.cwd(), "data", kind, name),
    path.join(process.cwd(), "..", "data", kind, name),
  ];
  for (const candidate of candidates) {
    // Included explicitly via outputFileTracingIncludes at deploy time.
    if (fs.existsSync(/* turbopackIgnore: true */ candidate)) return candidate;
  }
  return null;
}

function resolveFile(kind: "packs" | "manifests" | "topics", name: string): string {
  const file = tryResolveFile(kind, name);
  if (!file) throw new Error(`archive ${kind}/${name} not found`);
  return file;
}

function readJsonl(file: string): Section[] {
  return fs
    .readFileSync(/* turbopackIgnore: true */ file, "utf8")
    .split("\n")
    .filter(Boolean)
    .map((line) => JSON.parse(line) as Section);
}

export function loadPack(pack: string): Section[] {
  if (!PACKS.includes(pack as PackName)) {
    throw new Error(`unknown pack: ${pack}`);
  }
  const cached = packCache.get(pack);
  if (cached) return cached;
  const sections = readJsonl(resolveFile("packs", `pack-${pack}.jsonl`));
  packCache.set(pack, sections);
  return sections;
}

const sliceCache = new Map<string, Section[]>();

/** A named topic slice if one exists, otherwise a benchmark pack. */
export function loadSlice(name: string): Section[] {
  const cached = sliceCache.get(name);
  if (cached) return cached;
  const topic = tryResolveFile("topics", `${name}.jsonl`);
  if (topic) {
    const sections = readJsonl(topic);
    sliceCache.set(name, sections);
    return sections;
  }
  return loadPack(name);
}

export function renderArchive(sections: Section[]): string {
  return sections
    .map((section) => `[${section.doc_id}:${section.section}] ${section.text}`)
    .join("\n");
}

export function loadPassages(pack: string): Map<string, string> {
  const passages = new Map<string, string>();
  for (const section of loadSlice(pack)) {
    passages.set(`${section.doc_id}:${section.section}`, section.text);
  }
  return passages;
}

export type CatalogEntry = {
  author: string;
  title: string;
  language: string;
  sections: number;
  chars: number;
  approx_tokens: number;
};

export function loadCatalog(): Record<string, CatalogEntry> {
  const file = tryResolveFile("manifests", "catalog.json");
  if (!file) return {};
  return JSON.parse(
    fs.readFileSync(/* turbopackIgnore: true */ file, "utf8"),
  ) as Record<string, CatalogEntry>;
}

export function loadChronology(): Record<
  string,
  { author: string; work: string; date: string; authenticity: string }
> {
  const file = tryResolveFile("manifests", "chronology.json");
  if (!file) return {};
  return JSON.parse(fs.readFileSync(/* turbopackIgnore: true */ file, "utf8"));
}

export function loadManifest(pack: string): {
  tokens_proxy: number;
  sections: number;
  sources: Record<string, number>;
  source_tokens: Record<string, number>;
  licenses: string[];
  sha256: string;
} {
  const file = resolveFile("manifests", `pack-${pack}.json`);
  return JSON.parse(fs.readFileSync(/* turbopackIgnore: true */ file, "utf8"));
}
