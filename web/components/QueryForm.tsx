"use client";

import { useEffect, useState, type FormEvent } from "react";
import { Badge } from "@/components/Badge";

type GateResult = {
  citation: string;
  badge: string;
  support?: number;
  resolved: boolean;
  passage_preview?: string;
};

type DoneEvent = {
  answer?: string;
  citations?: string[];
  latency_s?: number;
};

export function QueryForm({ packs }: { packs: string[] }) {
  const [query, setQuery] = useState("");
  const [apiKey, setApiKey] = useState("");
  const [pack, setPack] = useState(packs[0] ?? "100k");
  const [effort, setEffort] = useState("low");
  const [loading, setLoading] = useState(false);
  const [stage, setStage] = useState("");
  const [answer, setAnswer] = useState<string | null>(null);
  const [citations, setCitations] = useState<string[]>([]);
  const [gate, setGate] = useState<GateResult[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [latency, setLatency] = useState<number | null>(null);
  const [elapsed, setElapsed] = useState(0);

  const examples = [
    "What does PHerc. 1667 say about practical wisdom and the completion of human nature?",
    "Compare the Assyrian substitute-king ritual with the Greek scapegoat expulsion.",
    "How did Greek authors explain lunar eclipses, and how did Assyrian scholars respond?",
  ];

  useEffect(() => {
    if (!loading) return;
    const started = Date.now();
    setElapsed(0);
    const timer = setInterval(
      () => setElapsed(Math.round((Date.now() - started) / 1000)),
      1000,
    );
    return () => clearInterval(timer);
  }, [loading]);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!query.trim() || loading) return;
    setLoading(true);
    setError(null);
    setAnswer(null);
    setCitations([]);
    setGate(null);
    setLatency(null);
    setStage("Opening the archive slice…");
    try {
      const response = await fetch("/api/query", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          ...(apiKey.trim() ? { "x-subq-api-key": apiKey.trim() } : {}),
        },
        body: JSON.stringify({ query, pack, effort }),
      });
      if (!response.ok) {
        const data = await response.json().catch(() => ({}));
        throw new Error(data.error ?? `query failed (${response.status})`);
      }
      if (!response.body) throw new Error("the server returned no stream");

      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";
      let accumulated = "";
      let doneEvent: DoneEvent | null = null;

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        const parts = buffer.split("\n\n");
        buffer = parts.pop() ?? "";
        for (const part of parts) {
          const line = part.split("\n").find((item) => item.startsWith("data:"));
          if (!line) continue;
          const event = JSON.parse(line.slice(5).trim());
          if (event.type === "status") {
            setStage(
              `Reading ${Number(event.sections ?? 0).toLocaleString()} sections…`,
            );
          } else if (event.type === "delta") {
            accumulated += event.text;
            setAnswer(accumulated);
            setStage("Writing…");
          } else if (event.type === "done") {
            doneEvent = event;
          } else if (event.type === "error") {
            throw new Error(event.error);
          }
        }
      }
      if (!doneEvent) throw new Error("stream ended without a done event");

      setAnswer(doneEvent.answer ?? accumulated);
      setCitations(doneEvent.citations ?? []);
      setLatency(doneEvent.latency_s ?? null);

      if ((doneEvent.citations ?? []).length > 0) {
        setStage("Auditing citations with Snap 1.3…");
        const gateResponse = await fetch("/api/gate", {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            ...(apiKey.trim() ? { "x-subq-api-key": apiKey.trim() } : {}),
          },
          body: JSON.stringify({
            claim: doneEvent.answer ?? accumulated,
            citations: doneEvent.citations,
            pack,
          }),
        });
        const gateData = await gateResponse.json();
        if (gateResponse.ok) setGate(gateData.results ?? []);
        else setError(gateData.error ?? "citation audit failed");
      }
      setStage("");
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
      setStage("");
    } finally {
      setLoading(false);
    }
  }

  return (
    <form onSubmit={submit} className="mt-6 space-y-4">
      <textarea
        value={query}
        onChange={(event) => setQuery(event.target.value)}
        rows={3}
        placeholder="Ask the archive, e.g. how does PHerc. 1667 connect phronesis with the completion of human nature?"
        className="w-full resize-y rounded-xl border border-zinc-800 bg-zinc-950/70 px-4 py-3 text-sm text-zinc-200 outline-none placeholder:text-zinc-600 focus:border-emerald-500/60"
      />
      <div className="flex flex-wrap gap-2">
        {examples.map((example) => (
          <button
            key={example}
            type="button"
            onClick={() => setQuery(example)}
            className="rounded-full border border-zinc-800 px-3 py-1 text-left text-xs text-zinc-400 transition hover:border-emerald-500/50 hover:text-zinc-200"
          >
            {example.length > 64 ? `${example.slice(0, 64)}…` : example}
          </button>
        ))}
      </div>
      <input
        type="password"
        value={apiKey}
        onChange={(event) => setApiKey(event.target.value)}
        placeholder="Your SubQ API key - required for live queries, sent per request and never stored"
        autoComplete="off"
        className="w-full rounded-xl border border-zinc-800 bg-zinc-950/70 px-4 py-2.5 text-sm text-zinc-200 outline-none placeholder:text-zinc-600 focus:border-emerald-500/60"
      />
      <div className="flex flex-wrap items-center gap-3 text-sm">
        <label className="flex items-center gap-2 text-zinc-400">
          Slice
          <select
            value={pack}
            onChange={(event) => setPack(event.target.value)}
            className="rounded-lg border border-zinc-800 bg-zinc-950 px-3 py-1.5 text-zinc-200"
          >
            {packs.map((name) => (
              <option key={name} value={name}>
                {name}
              </option>
            ))}
          </select>
        </label>
        <label className="flex items-center gap-2 text-zinc-400">
          Effort
          <select
            value={effort}
            onChange={(event) => setEffort(event.target.value)}
            className="rounded-lg border border-zinc-800 bg-zinc-950 px-3 py-1.5 text-zinc-200"
          >
            <option value="low">low</option>
            <option value="high">high</option>
          </select>
        </label>
        <button
          type="submit"
          disabled={loading || !query.trim()}
          className="ml-auto rounded-lg bg-emerald-500 px-4 py-2 font-medium text-emerald-950 transition enabled:hover:bg-emerald-400 disabled:cursor-not-allowed disabled:opacity-40"
        >
          {loading ? "Running…" : "Query the archive"}
        </button>
      </div>

      {stage && (
        <p className="flex items-center gap-2 text-sm text-emerald-300/80">
          <span className="inline-block h-2 w-2 animate-pulse rounded-full bg-emerald-400" />
          {stage}
          {loading && (
            <span className="tabular-nums text-zinc-500">{elapsed}s</span>
          )}
        </p>
      )}
      {error && <p className="text-sm text-rose-300">{error}</p>}

      {answer !== null && (
        <div className="space-y-4 rounded-xl border border-zinc-800 bg-zinc-950/60 p-5">
          <div className="flex flex-wrap items-center gap-3 text-xs text-zinc-500">
            <span>{pack} slice</span>
            <span>{citations.length} citations</span>
            {latency != null && <span>{latency.toFixed(1)}s</span>}
            {loading && answer && <span className="text-emerald-400">streaming…</span>}
          </div>
          <p className="whitespace-pre-wrap text-sm leading-relaxed text-zinc-300">
            {answer}
          </p>
          {gate && (
            <div className="grid gap-2 sm:grid-cols-2">
              {gate.map((result) => (
                <details
                  key={result.citation}
                  className="rounded-lg border border-zinc-800 bg-zinc-900/40 text-xs"
                >
                  <summary className="flex cursor-pointer items-center justify-between gap-3 px-3 py-2">
                    <span className="truncate font-mono text-zinc-400">
                      {result.citation}
                    </span>
                    <Badge level={result.badge}>
                      {result.resolved
                        ? `${((result.support ?? 0) * 100).toFixed(0)}%`
                        : "unresolved"}
                    </Badge>
                  </summary>
                  <p className="border-t border-zinc-800 px-3 py-2 leading-relaxed text-zinc-500">
                    {result.passage_preview ?? "passage not available"}
                  </p>
                </details>
              ))}
            </div>
          )}
        </div>
      )}
    </form>
  );
}
