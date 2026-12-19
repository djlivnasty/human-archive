import { NextResponse } from "next/server";
import { loadPassages } from "@/lib/archive";
import { clientKey, limitFromEnv, rateLimit } from "@/lib/rateLimit";
import { resolveApiKey, systemone, type Question } from "@/lib/subq";

export const runtime = "nodejs";
export const maxDuration = 300;

const QUESTIONS: Record<string, Question> = {
  supported: {
    type: "noul",
    instructions: "Does the cited passage support the claim?",
    criteria: {
      true: "The passage states or directly implies the claim",
      false:
        "The passage is unrelated, contradicts the claim, or only shares topic words",
    },
  },
  confidence: {
    type: "score",
    instructions: "How well does the cited passage support the claim?",
    criteria: ["unsupported", "partially supported", "supported"],
  },
};

type GateResult = {
  citation: string;
  resolved: boolean;
  badge: string;
  support?: number;
  normalized_score?: number;
  snap_confidence?: number;
  passage_preview?: string;
};

function badge(support: number, normalized: number): string {
  if (support >= 0.8 && normalized >= 0.75) return "green";
  if (support >= 0.5) return "amber";
  return "red";
}

function aggregateBadge(results: GateResult[]): string {
  if (!results.length || results.some((result) => !result.resolved)) return "red";
  const strong = results.filter(
    (result) => (result.support ?? 0) >= 0.75 && (result.normalized_score ?? 0) >= 0.6,
  ).length;
  if (strong === results.length) return "green";
  const weak = results.filter((result) => (result.support ?? 0) < 0.5).length;
  if (weak / results.length <= 0.25) return "amber";
  return "red";
}

export async function POST(request: Request) {
  const apiKey = resolveApiKey(request);
  if (!apiKey) {
    return NextResponse.json(
      { error: "Add your own SubQ API key to run the citation audit." },
      { status: 401 },
    );
  }
  const limit = rateLimit(
    `gate:${clientKey(request)}`,
    limitFromEnv("SUBQ_GATE_LIMIT", 30),
    10 * 60_000,
  );
  if (!limit.ok) {
    return NextResponse.json(
      { error: "rate limit exceeded" },
      { status: 429, headers: { "Retry-After": String(limit.retryAfter) } },
    );
  }
  try {
    const body = (await request.json()) as {
      claim?: unknown;
      citations?: unknown;
      pack?: unknown;
    };
    const claim = typeof body.claim === "string" ? body.claim : "";
    const pack = typeof body.pack === "string" ? body.pack : "1500k";
    const citations = Array.isArray(body.citations)
      ? body.citations.filter((item): item is string => typeof item === "string")
      : [];
    if (!claim || citations.length === 0) {
      return NextResponse.json(
        { error: "claim and citations are required" },
        { status: 400 },
      );
    }

    const passages = loadPassages(pack);
    const results: GateResult[] = [];
    for (const citation of [...new Set(citations)].slice(0, 12)) {
      const passage = passages.get(citation);
      if (!passage) {
        results.push({ citation, resolved: false, badge: "red" });
        continue;
      }
      const response = await systemone(
        { claim, citation: `[${citation}] ${passage}` },
        QUESTIONS,
        apiKey,
      );
      const answers = response.answers as Record<string, any>;
      const support = Number(answers.supported.noul);
      const levels = Math.max(
        1,
        Object.keys(answers.confidence.legend ?? {}).length - 1,
      );
      const normalized = Number(answers.confidence.score) / levels;
      results.push({
        citation,
        resolved: true,
        support,
        normalized_score: normalized,
        snap_confidence: answers.confidence.confidence,
        badge: badge(support, normalized),
        passage_preview: passage.slice(0, 300),
      });
    }

    const aggregate = aggregateBadge(results);
    return NextResponse.json({ aggregate, results });
  } catch (error) {
    return NextResponse.json(
      { error: error instanceof Error ? error.message : String(error) },
      { status: 500 },
    );
  }
}
