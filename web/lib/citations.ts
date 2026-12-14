const CITATION = /\[([A-Za-z0-9][A-Za-z0-9_.-]*):([^\]\s]+)\]/g;

export function extractCitations(text: string): string[] {
  const found: string[] = [];
  for (const match of text.matchAll(CITATION)) {
    found.push(`${match[1]}:${match[2]}`);
  }
  return [...new Set(found)];
}
