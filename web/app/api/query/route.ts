import { NextResponse } from "next/server";
import { loadSlice, renderArchive } from "@/lib/archive";
import { extractCitations } from "@/lib/citations";
import { buildMessages } from "@/lib/prompt";
import { clientKey, limitFromEnv, rateLimit } from "@/lib/rateLimit";
import { resolveApiKey, streamChat } from "@/lib/subq";

export const runtime = "nodejs"; // never Edge: 25s TTFT limit breaks at 4M tokens
// Hobby plan caps functions at 300s; raise to 800 on Pro for 3.5M live queries.
export const maxDuration = 300;

const EFFORTS = new Set(["low", "high", "max"]);

export async function POST(request: Request) {
  const apiKey = resolveApiKey(request);
  if (!apiKey) {
    return NextResponse.json(
      { error: "Add your own SubQ API key to run live queries." },
      { status: 401 },
    );
  }
  const limit = rateLimit(
    `query:${clientKey(request)}`,
    limitFromEnv("SUBQ_QUERY_LIMIT", 6),
    10 * 60_000,
  );
  if (!limit.ok) {
    return NextResponse.json(
      { error: "rate limit exceeded" },
      { status: 429, headers: { "Retry-After": String(limit.retryAfter) } },
    );
  }

  let body: { query?: unknown; pack?: unknown; effort?: unknown };
  try {
    body = await request.json();
  } catch {
    return NextResponse.json({ error: "invalid JSON body" }, { status: 400 });
  }
  const query = typeof body.query === "string" ? body.query.trim() : "";
  const pack = typeof body.pack === "string" ? body.pack : "1500k";
  const effort = typeof body.effort === "string" ? body.effort : "low";
  if (!query) {
    return NextResponse.json({ error: "query is required" }, { status: 400 });
  }
  if (query.length > 4000) {
    return NextResponse.json({ error: "query is too long" }, { status: 400 });
  }
  if (!EFFORTS.has(effort)) {
    return NextResponse.json({ error: `invalid effort: ${effort}` }, { status: 400 });
  }

  const encoder = new TextEncoder();
  const stream = new ReadableStream<Uint8Array>({
    async start(controller) {
      const send = (event: unknown) =>
        controller.enqueue(encoder.encode(`data: ${JSON.stringify(event)}\n\n`));
      try {
        const sections = loadSlice(pack);
        const started = Date.now();
        send({ type: "status", stage: "reading archive", pack, sections: sections.length });
        let answer = "";
        for await (const delta of streamChat(
          buildMessages(renderArchive(sections), query),
          { reasoningEffort: effort, maxTokens: 16_000, promptCacheKey: `slice:${pack}` },
          apiKey,
        )) {
          answer += delta;
          send({ type: "delta", text: delta });
        }
        send({
          type: "done",
          answer,
          citations: extractCitations(answer),
          pack,
          sections: sections.length,
          latency_s: (Date.now() - started) / 1000,
        });
      } catch (error) {
        send({
          type: "error",
          error: error instanceof Error ? error.message : String(error),
        });
      } finally {
        controller.close();
      }
    },
  });

  return new Response(stream, {
    headers: {
      "Content-Type": "text/event-stream; charset=utf-8",
      "Cache-Control": "no-cache, no-transform",
      Connection: "keep-alive",
    },
  });
}
