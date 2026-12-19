import { NextResponse } from "next/server";
import { loadCatalog, loadPack, renderArchive } from "@/lib/archive";
import { chat, resolveApiKey } from "@/lib/subq";

export const runtime = "nodejs";
export const maxDuration = 300; // Hobby plan cap; 800 needs Pro
export const dynamic = "force-dynamic";

const SYSTEM = `You are the city archivist of an imagined Athens. Plato's books have vanished in this fiction, but the <archive> is real: a corpus of Mediterranean and Near Eastern antiquity in English translation, every section tagged [DOC_ID:SECTION].

Answer only from the <archive>. Cite every factual claim with the exact tag of the passage you used, in the form [DOC_ID:SECTION]. If the archive does not support an answer, say "not in this archive" instead of guessing. Never invent a passage, citation or quotation. If a passage is about Pythagoras rather than Plato, say so.`;

function parseObject(text: string): Record<string, unknown> | null {
  const cleaned = text.replace(/^```(?:json)?\s*/i, "").replace(/\s*```$/, "");
  try {
    const value = JSON.parse(cleaned);
    return value && typeof value === "object" ? (value as Record<string, unknown>) : null;
  } catch {
    const start = cleaned.indexOf("{");
    const end = cleaned.lastIndexOf("}");
    if (start >= 0 && end > start) {
      try {
        return JSON.parse(cleaned.slice(start, end + 1)) as Record<string, unknown>;
      } catch {
        return null;
      }
    }
    return null;
  }
}

export async function POST(request: Request) {
  const apiKey = resolveApiKey(request);
  if (!apiKey) {
    return NextResponse.json(
      { error: "Add your own SubQ API key to ask the city archivist." },
      { status: 401 },
    );
  }
  let body: { question?: unknown };
  try {
    body = (await request.json()) as { question?: unknown };
  } catch {
    return NextResponse.json({ error: "invalid JSON" }, { status: 400 });
  }
  const question = typeof body.question === "string" ? body.question.trim() : "";
  if (!question || question.length > 500) {
    return NextResponse.json(
      { error: "ask a question of 1-500 characters" },
      { status: 400 },
    );
  }

  const pack = loadPack("3500k");
  const surviving = pack.filter((section) => !section.doc_id.includes("TLG0059"));
  const passages = new Map(
    surviving.map((section) => [`${section.doc_id}:${section.section}`, section]),
  );
  const archive = renderArchive(surviving);
  const catalog = loadCatalog();

  const messages = [
    { role: "system" as const, content: `${SYSTEM}\n\n<archive>\n${archive}\n</archive>` },
    {
      role: "user" as const,
      content: `A visitor asks the surviving city: ${question}\n\nReturn JSON only: {"answer":"...","citations":["DOC_ID:SECTION"],"can_answer":true}\nCopy every citation tag character for character from the archive. Never abbreviate a document id: PER-TLG0004-001-ENG2 is not PER-TLG0004-ENG2.`,
    },
  ];

  try {
    const response = await chat(
      messages,
      {
        reasoningEffort: "low",
        maxTokens: 16_000,
        promptCacheKey: "city:surviving-live",
        metadata: { case: "city-that-forgot-plato", run: "live-followup" },
      },
      apiKey,
    );
    const text = response.choices?.[0]?.message?.content ?? "";
    const parsed = parseObject(text) ?? {};
    const rawCitations = Array.isArray(parsed.citations) ? parsed.citations : [];
    const citations: Array<{
      citation: string;
      text: string;
      author: string;
      work: string;
    }> = [];
    const rejected: string[] = [];
    for (const value of rawCitations) {
      const citation = typeof value === "string" ? value.trim() : "";
      const section = passages.get(citation);
      if (!section) {
        if (citation) rejected.push(citation);
        continue;
      }
      const docId = section.doc_id;
      const meta = catalog[docId] ?? { author: "", title: "" };
      citations.push({
        citation,
        text: section.text,
        author: meta.author,
        work: meta.title,
      });
    }
    return NextResponse.json({
      recorded: false,
      label: "Live Savant call",
      answer: typeof parsed.answer === "string" ? parsed.answer : text.slice(0, 4000),
      can_answer: parsed.can_answer ?? null,
      citations,
      rejected_citations: rejected,
      usage: response.usage ?? null,
      model: response.model ?? "subq-savant-1.4",
    });
  } catch (error) {
    const message = error instanceof Error ? error.message : String(error);
    return NextResponse.json({ error: message.slice(0, 600) }, { status: 502 });
  }
}
