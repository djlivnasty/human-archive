import type { Message } from "@/lib/prompt";

export const SAVANT_MODEL = "subq-savant-1.4";
export const SNAP_MODEL = "subq-snap-1.3";

const BASE_URL = (process.env.SUBQ_BASE_URL ?? "https://api.subq.ai/v1").replace(/\/$/, "");
const EFFORTS = new Set(["low", "high", "max"]);
const RETRY_STATUS = new Set([408, 409, 425, 429, 500, 502, 503, 504]);
const MIN_MAX_TOKENS = 16_000;

export class SubqError extends Error {
  constructor(
    public status: number,
    public body: unknown,
  ) {
    super(`SubQ request failed (HTTP ${status}): ${JSON.stringify(body)}`);
  }
}

/** Visitor keys always win; the deployment key only if explicitly enabled. */
export function resolveApiKey(request: Request): string {
  const visitor = (request.headers.get("x-subq-api-key") ?? "").trim();
  if (visitor) return visitor;
  if (process.env.ALLOW_PUBLIC_API === "1") {
    return (process.env.SUBQ_API_KEY ?? "").trim();
  }
  return "";
}

async function post(
  path: string,
  payload: unknown,
  apiKey: string,
): Promise<Record<string, unknown>> {
  const key = apiKey.trim();
  if (!key) throw new SubqError(401, "an API key is required for live calls");

  for (let attempt = 0; attempt <= 4; attempt += 1) {
    const response = await fetch(`${BASE_URL}${path}`, {
      method: "POST",
      headers: {
        Authorization: `Bearer ${key}`,
        "Content-Type": "application/json",
      },
      body: JSON.stringify(payload),
    });
    if (response.ok) return (await response.json()) as Record<string, unknown>;
    const detail = await response.json().catch(async () => await response.text());
    if (RETRY_STATUS.has(response.status) && attempt < 4) {
      const delay = Math.random() * Math.min(60_000, 2 ** attempt * 1000);
      await new Promise((resolve) => setTimeout(resolve, delay));
      continue;
    }
    throw new SubqError(response.status, detail);
  }
  throw new SubqError(0, "retries exhausted");
}

export type ChatOptions = {
  reasoningEffort?: string;
  maxTokens?: number;
  promptCacheKey?: string;
  seed?: number;
  metadata?: Record<string, string>;
};

export async function chat(
  messages: Message[],
  options: ChatOptions = {},
  apiKey: string,
): Promise<Record<string, any>> {
  const payload = chatPayload(messages, options);
  return post("/chat/completions", payload, apiKey);
}

function chatPayload(messages: Message[], options: ChatOptions): Record<string, unknown> {
  const effort = options.reasoningEffort ?? "low";
  if (!EFFORTS.has(effort)) {
    throw new Error(`reasoning_effort must be low, high or max (never none): ${effort}`);
  }
  const maxTokens = options.maxTokens ?? MIN_MAX_TOKENS;
  if (maxTokens < MIN_MAX_TOKENS) {
    throw new Error(`max_tokens must be >= ${MIN_MAX_TOKENS}`);
  }
  return {
    model: SAVANT_MODEL,
    messages,
    reasoning_effort: effort,
    max_tokens: maxTokens,
    // temperature is never sent: only 1 is accepted
    ...(options.promptCacheKey ? { prompt_cache_key: options.promptCacheKey } : {}),
    ...(options.seed != null ? { seed: options.seed } : {}),
    ...(options.metadata ? { metadata: options.metadata } : {}),
  };
}

/** Stream content deltas. Raises if the stream closes without data: [DONE]. */
export async function* streamChat(
  messages: Message[],
  options: ChatOptions = {},
  apiKey: string,
): AsyncGenerator<string> {
  const key = apiKey.trim();
  if (!key) throw new SubqError(401, "an API key is required for live calls");
  const payload = { ...chatPayload(messages, options), stream: true };
  const response = await fetch(`${BASE_URL}/chat/completions`, {
    method: "POST",
    headers: { Authorization: `Bearer ${key}`, "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!response.ok || !response.body) {
    const detail = await response.json().catch(async () => await response.text());
    throw new SubqError(response.status, detail);
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  let sawDone = false;
  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const lines = buffer.split("\n");
    buffer = lines.pop() ?? "";
    for (const raw of lines) {
      const line = raw.trim();
      if (!line.startsWith("data:")) continue;
      const data = line.slice(5).trim();
      if (data === "[DONE]") {
        sawDone = true;
        continue;
      }
      const chunk = JSON.parse(data);
      const delta = chunk.choices?.[0]?.delta?.content;
      if (delta) yield delta;
    }
  }
  if (!sawDone) {
    throw new SubqError(0, "stream closed without data: [DONE]");
  }
}

export type Question =
  | { type: "noul"; instructions: string; criteria?: Record<string, string> }
  | {
      type: "score";
      instructions: string;
      criteria: Array<string | number | Record<string, unknown>>;
    };

export async function systemone(
  state: Record<string, unknown>,
  questions: Record<string, Question>,
  apiKey: string,
): Promise<Record<string, any>> {
  // Snap 1.3 ignores `input`; context must live in `state`.
  return post(
    "/systemone",
    {
      model: SNAP_MODEL,
      input: "",
      state,
      questions,
    },
    apiKey,
  );
}
