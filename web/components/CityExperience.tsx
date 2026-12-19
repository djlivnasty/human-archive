"use client";

import { useEffect, useMemo, useState } from "react";
import styles from "./CityExperience.module.css";

type Evidence = {
  passage_id: string;
  person_discussed: string;
  quote: string;
};

type Finding = {
  id: string;
  slot: string;
  claim: string;
  status: string;
  evidence: Evidence[];
  conflicting_testimony: string | null;
  what_remains_unresolved: string | null;
  explanation: string;
};

type Central = { status: string; answer: string; why: string };

type Passage = {
  citation: string;
  doc_id: string;
  section: string;
  text: string;
  survives_erasure: boolean;
  author: string;
  work: string;
  date: string;
  authenticity: string;
  language: string;
};

type Change = {
  slot: string;
  title: string;
  outcome: string;
  before: Finding | null;
  after: Finding | null;
  before_removed?: string[];
  after_added?: string[];
  evidence_shift?: "same" | "replaced" | "lost" | "gained" | "narrowed";
};

type Review = {
  slot: string;
  verdict: string;
  problem: string | null;
  evidence: Evidence[];
  correction: string | null;
};

type ScoreRow = {
  question_id: string;
  type: string;
  answer: string;
  citations: string[];
  valid_citations: string[];
  invalid_citations: string[];
  reference_ids: string[];
  reference_hits: string[];
  reference_recall: number | null;
  unsupported_citations: string[];
  can_answer: boolean | null;
  correct_attribution?: boolean;
  correct_refusal?: boolean;
};

type ComparisonQuestion = {
  id: string;
  type: string;
  question: string;
  note: string | null;
  reference_ids: string[];
  long: ScoreRow;
  short: ScoreRow;
  recall_difference: number | null;
  retrieval: {
    selected: string[];
    reference_retrieved: string[];
    reference_missed: string[];
    tokens: number;
  } | null;
};

type CaseData = {
  meta: {
    title: string;
    subtitle: string;
    built: string;
    model: string;
    recorded: boolean;
    label: string;
    corpus: {
      before: {
        sections: number;
        tokens_proxy_estimate: number;
        prompt_tokens: number | null;
        elapsed_seconds: number | null;
      };
      after: {
        sections: number;
        tokens_proxy_estimate: number;
        prompt_tokens: number | null;
        elapsed_seconds: number | null;
        excluded_sections: number;
        excluded_tokens_proxy_estimate: number;
        exclusion_rule: string;
      };
    };
    usage_note: string;
  };
  passages: Record<string, Passage>;
  excluded_works: Array<{ doc_id: string; title: string; sections: number; tokens: number }>;
  before: { findings: Finding[]; central_question: Central | null; elapsed_seconds: number | null; prompt_tokens: number | null };
  after: { findings: Finding[]; central_question: Central | null; elapsed_seconds: number | null; prompt_tokens: number | null };
  changes: Change[];
  summary: Record<string, number>;
  places: Array<{ id: string; name: string; epigraph: string; slots: string[] }>;
  lead: {
    title: string;
    citation: string;
    context_citation: string;
    claim: string;
    reveal: string;
    caveat: string;
  };
  review: {
    reviews: Review[];
    overall: string | null;
    elapsed_seconds: number | null;
    usage: { prompt_tokens?: number } | null;
  } | null;
  comparison: {
    settings: Record<string, string | number>;
    questions: ComparisonQuestion[];
    long_aggregate: Record<string, number | boolean | null>;
    short_aggregate: Record<string, number | boolean | null>;
    highlight_question: string | null;
    observed_difference: string;
  } | null;
  comparison_high: {
    effort: string;
    long_aggregate: Record<string, number | boolean | null>;
    short_aggregate: Record<string, number | boolean | null>;
    observed_difference: string;
  } | null;
};

type LiveCitation = { citation: string; text: string; author: string; work: string };

type LiveReply = {
  answer: string;
  citations: LiveCitation[];
  rejected_citations: string[];
  usage: { prompt_tokens?: number; completion_tokens?: number } | null;
  model: string;
  can_answer: boolean | null;
};

type DrawerState =
  | { kind: "finding"; finding: Finding; title: string; phase: "before" | "after" }
  | { kind: "change"; change: Change }
  | { kind: "lead" }
  | { kind: "review"; review: Review }
  | { kind: "live"; citation: LiveCitation; answer: string };

const STATUS_LABEL: Record<string, string> = {
  direct_text: "Direct textual evidence",
  later_testimony: "Later testimony",
  inference: "Inference",
  disputed: "Disputed testimony",
  unresolved: "Unresolved",
  unsupported: "Unsupported",
};

const STATUS_CLASS: Record<string, string> = {
  direct_text: "stDirect",
  later_testimony: "stLater",
  inference: "stInference",
  disputed: "stDisputed",
  unresolved: "stUnresolved",
  unsupported: "stUnsupported",
};

const OUTCOME_LABEL: Record<string, string> = {
  survived: "Survived the erasure",
  later_testimony: "Now later testimony",
  disputed: "Became disputed",
  lost: "Lost its support",
  changed: "Rewritten",
  new: "New after the erasure",
  unresolved: "Still unresolved",
};

const OUTCOME_CLASS: Record<string, string> = {
  survived: "outSurvived",
  later_testimony: "outLater",
  disputed: "outDisputed",
  lost: "outLost",
  changed: "outChanged",
  new: "outNew",
  unresolved: "outUnresolved",
};

const EVIDENCE_LEGEND: Array<[string, string]> = [
  ["direct_text", "The passage states it."],
  ["later_testimony", "A later author attributes or summarizes it."],
  ["inference", "Reasoned from passages, not stated."],
  ["disputed", "The sources conflict."],
  ["unresolved", "The archive cannot decide."],
  ["unsupported", "Nothing in the archive supports it."],
];

// From research/distributed_evidence/RESULTS.md: the repository's own frozen
// five-question benchmark, n=3 per arm. Not part of tonight's four-question run.
const DISTRIBUTED_EVIDENCE = {
  source: "research/distributed_evidence/RESULTS.md",
  native: "0.564",
  hybrid: "0.400",
  nativeNormalized: "0.637",
  hybridNormalized: "0.472",
  ladder: "0.00 → 0.07 → 0.35 → 0.54",
};

function statusBadge(status: string) {
  return (
    <span className={`${styles.badge} ${styles[STATUS_CLASS[status] ?? "stUnresolved"]}`}>
      {STATUS_LABEL[status] ?? status}
    </span>
  );
}

function outcomeBadge(outcome: string) {
  return (
    <span className={`${styles.badge} ${styles[OUTCOME_CLASS[outcome] ?? "outChanged"]}`}>
      {OUTCOME_LABEL[outcome] ?? outcome}
    </span>
  );
}

function shortNumber(value: number | null | undefined) {
  if (value == null) return "n/a";
  if (value >= 1_000_000) return `${(value / 1_000_000).toFixed(2)}M`;
  if (value >= 1_000) return `${(value / 1_000).toFixed(0)}K`;
  return String(value);
}

function recall(value: unknown) {
  return typeof value === "number" ? value.toFixed(2) : "n/a";
}

function AthensScene({
  active,
  visited,
  onSelect,
}: {
  active: string;
  visited: Record<string, boolean>;
  onSelect: (id: string) => void;
}) {
  return (
    <svg
      className={styles.athens}
      viewBox="0 0 760 300"
      role="img"
      aria-label="An engraved Athens: the Academy on the hill, the marketplace, and the archive"
    >
      <defs>
        <linearGradient id="sky" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="#0d0c0a" />
          <stop offset="70%" stopColor="#191510" />
          <stop offset="100%" stopColor="#221a11" />
        </linearGradient>
        <radialGradient id="candle" cx="50%" cy="50%" r="50%">
          <stop offset="0%" stopColor="#e8b45a" stopOpacity="0.32" />
          <stop offset="100%" stopColor="#e8b45a" stopOpacity="0" />
        </radialGradient>
        <pattern id="hatch" width="7" height="7" patternUnits="userSpaceOnUse">
          <path d="M0 7 L7 0" stroke="#6d5636" strokeWidth="0.5" opacity="0.5" />
        </pattern>
      </defs>
      <rect width="760" height="300" fill="url(#sky)" />
      <circle cx="640" cy="54" r="14" fill="none" stroke="#b08d57" strokeWidth="1" opacity="0.7" />
      <circle cx="640" cy="54" r="18" fill="none" stroke="#b08d57" strokeWidth="0.4" opacity="0.4" />
      <circle cx="600" cy="38" r="1" fill="#d9c7a3" opacity="0.6" />
      <circle cx="690" cy="88" r="1" fill="#d9c7a3" opacity="0.5" />
      <circle cx="120" cy="46" r="1" fill="#d9c7a3" opacity="0.5" />
      <path d="M0 236 C120 210 210 224 320 216 C440 208 560 226 760 208 L760 300 L0 300 Z" fill="#12100c" />
      <path d="M0 236 C120 210 210 224 320 216 C440 208 560 226 760 208" fill="none" stroke="#4a3a24" strokeWidth="1" />

      {/* Academy */}
      <g
        className={`${styles.placeSpot} ${active === "academy" ? styles.spotActive : ""}`}
        onClick={() => onSelect("academy")}
        role="button"
        tabIndex={0}
        onKeyDown={(event) => event.key === "Enter" && onSelect("academy")}
      >
        <ellipse cx="132" cy="206" rx="92" ry="46" fill="url(#candle)" opacity={active === "academy" ? 0.9 : 0.35} />
        <path d="M42 226 C58 196 104 188 140 198 C174 188 208 202 220 226 Z" fill="#17130d" stroke="#6d5636" strokeWidth="1" />
        <rect x="98" y="176" width="66" height="34" fill="#0e0c09" stroke="#8a6a43" strokeWidth="1" />
        <path d="M94 176 L131 160 L168 176 Z" fill="#0e0c09" stroke="#8a6a43" strokeWidth="1" />
        <path d="M104 210 L104 180 M116 210 L116 180 M128 210 L128 180 M140 210 L140 180 M152 210 L152 180" stroke="#8a6a43" strokeWidth="1.2" />
        <path d="M88 210 L174 210" stroke="#8a6a43" strokeWidth="1.4" />
        <path d="M196 226 C192 208 198 192 208 184 C216 198 216 214 212 226 Z" fill="#12100c" stroke="#6d5636" strokeWidth="1" />
        <path d="M54 226 C50 214 52 206 58 200 C64 208 66 218 62 226 Z" fill="#12100c" stroke="#6d5636" strokeWidth="1" />
        <text x="88" y="248" className={styles.spotLabel}>THE ACADEMY</text>
        {visited.academy && <circle cx="212" cy="166" r="3" fill="#c9a45e" />}
      </g>

      {/* Marketplace */}
      <g
        className={`${styles.placeSpot} ${active === "marketplace" ? styles.spotActive : ""}`}
        onClick={() => onSelect("marketplace")}
        role="button"
        tabIndex={0}
        onKeyDown={(event) => event.key === "Enter" && onSelect("marketplace")}
      >
        <ellipse cx="380" cy="216" rx="112" ry="50" fill="url(#candle)" opacity={active === "marketplace" ? 0.9 : 0.35} />
        <path d="M300 228 L300 196 L330 182 L360 196 L360 228" fill="#15110c" stroke="#6d5636" strokeWidth="1" />
        <path d="M304 196 L330 184 L356 196" fill="none" stroke="#8a6a43" strokeWidth="1" />
        <path d="M304 200 L304 226 M316 194 L316 226 M328 190 L328 226 M340 194 L340 226 M352 200 L352 226" stroke="#6d5636" strokeWidth="0.9" />
        <path d="M366 228 L366 204 L392 192 L418 204 L418 228" fill="#15110c" stroke="#6d5636" strokeWidth="1" />
        <path d="M370 204 L392 194 L414 204" fill="none" stroke="#8a6a43" strokeWidth="1" />
        <path d="M370 208 L370 226 M382 202 L382 226 M394 198 L394 226 M406 202 L406 226" stroke="#6d5636" strokeWidth="0.9" />
        <path d="M424 228 L424 210 L444 200 L464 210 L464 228" fill="#15110c" stroke="#6d5636" strokeWidth="1" />
        <path d="M428 210 L444 202 L460 210" fill="none" stroke="#8a6a43" strokeWidth="1" />
        <ellipse cx="334" cy="230" rx="7" ry="5" fill="none" stroke="#8a6a43" strokeWidth="1" />
        <ellipse cx="350" cy="232" rx="6" ry="4" fill="none" stroke="#8a6a43" strokeWidth="1" />
        <ellipse cx="400" cy="231" rx="7" ry="5" fill="none" stroke="#8a6a43" strokeWidth="1" />
        <path d="M312 238 C318 232 326 232 332 238 M386 240 C392 234 400 234 406 240" stroke="#6d5636" strokeWidth="1" />
        <text x="330" y="256" className={styles.spotLabel}>THE MARKETPLACE</text>
        {visited.marketplace && <circle cx="468" cy="194" r="3" fill="#c9a45e" />}
      </g>

      {/* Archive */}
      <g
        className={`${styles.placeSpot} ${active === "archive" ? styles.spotActive : ""}`}
        onClick={() => onSelect("archive")}
        role="button"
        tabIndex={0}
        onKeyDown={(event) => event.key === "Enter" && onSelect("archive")}
      >
        <ellipse cx="616" cy="210" rx="104" ry="48" fill="url(#candle)" opacity={active === "archive" ? 0.9 : 0.35} />
        <rect x="548" y="176" width="136" height="54" fill="#0e0c09" stroke="#8a6a43" strokeWidth="1" />
        <path d="M542 176 L616 154 L690 176 Z" fill="#0e0c09" stroke="#8a6a43" strokeWidth="1" />
        <path d="M556 230 L556 180 M572 230 L572 180 M588 230 L588 180 M604 230 L604 180 M620 230 L620 180 M636 230 L636 180 M652 230 L652 180 M668 230 L668 180" stroke="#6d5636" strokeWidth="0.8" />
        <rect x="558" y="190" width="22" height="12" fill="none" stroke="#8a6a43" strokeWidth="0.8" />
        <rect x="586" y="190" width="22" height="12" fill="none" stroke="#8a6a43" strokeWidth="0.8" />
        <rect x="614" y="190" width="22" height="12" fill="none" stroke="#8a6a43" strokeWidth="0.8" />
        <rect x="642" y="190" width="22" height="12" fill="none" stroke="#8a6a43" strokeWidth="0.8" />
        <path d="M558 206 L580 206 M586 206 L608 206 M614 206 L636 206 M642 206 L664 206" stroke="#6d5636" strokeWidth="0.6" />
        <text x="562" y="248" className={styles.spotLabel}>THE ARCHIVE</text>
        {visited.archive && <circle cx="694" cy="166" r="3" fill="#c9a45e" />}
      </g>

      <rect y="252" width="760" height="48" fill="url(#hatch)" opacity="0.5" />
      <path d="M0 252 L760 252" stroke="#4a3a24" strokeWidth="0.8" />
    </svg>
  );
}

function PassageBlock({
  citation,
  passage,
  quote,
  person,
}: {
  citation: string;
  passage: Passage | undefined;
  quote?: string;
  person?: string;
}) {
  if (!passage) {
    return (
      <div className={styles.passageBlock}>
        <div className={styles.citationLine}>[{citation}]</div>
        <p className={styles.muted}>This passage is not in the recorded case data.</p>
      </div>
    );
  }
  return (
    <div className={styles.passageBlock}>
      <div className={styles.passageHead}>
        <span className={styles.citationLine}>[{citation}]</span>
        <span className={styles.sourceLine}>
          {passage.author}
          {passage.work ? ` · ${passage.work}` : ""}
        </span>
        {passage.date && <span className={styles.dateLine}>{passage.date}</span>}
      </div>
      <blockquote className={styles.passageText}>{passage.text}</blockquote>
      {quote && (
        <div className={styles.quoteLine}>
          <span>Cited line</span> “{quote}”
        </div>
      )}
      {person && (
        <div className={styles.personLine}>
          The passage discusses <b>{person}</b>.
        </div>
      )}
      {!passage.survives_erasure && (
        <div className={styles.removedLine}>
          This work was removed by the erasure of Plato&apos;s books.
        </div>
      )}
      {passage.authenticity && (
        <div className={styles.authLine}>Authenticity: {passage.authenticity}</div>
      )}
    </div>
  );
}

export function CityExperience({ data }: { data: CaseData }) {
  const [activePlace, setActivePlace] = useState("academy");
  const [visited, setVisited] = useState<Record<string, boolean>>({ academy: true });
  const [carved, setCarved] = useState<string[]>([]);
  const [drawer, setDrawer] = useState<DrawerState | null>(null);
  const [leadRemoved, setLeadRemoved] = useState(false);
  const [leadRemoving, setLeadRemoving] = useState(false);
  const [erasing, setErasing] = useState(false);
  const [erased, setErased] = useState(false);
  const [sealed, setSealed] = useState(false);
  const [briefOpen, setBriefOpen] = useState(true);
  const [tourStep, setTourStep] = useState<number | null>(null);
  const [liveQuestion, setLiveQuestion] = useState("");
  const [liveLoading, setLiveLoading] = useState(false);
  const [liveReply, setLiveReply] = useState<LiveReply | null>(null);
  const [liveError, setLiveError] = useState<string | null>(null);
  const [cityApiKey, setCityApiKey] = useState("");

  const beforeBySlot = useMemo(() => {
    const map: Record<string, Finding> = {};
    for (const finding of data.before.findings) if (!map[finding.slot]) map[finding.slot] = finding;
    return map;
  }, [data.before.findings]);

  const activePlaceData = data.places.find((place) => place.id === activePlace) ?? data.places[0];
  const placeFindings = activePlaceData.slots
    .map((slot) => beforeBySlot[slot])
    .filter((finding): finding is Finding => Boolean(finding));

  const carvedFindings = carved
    .map((slot) => beforeBySlot[slot])
    .filter((finding): finding is Finding => Boolean(finding));

  const allVisited = data.places.every((place) => visited[place.id]);
  const summaryEntries = Object.entries(data.summary);
  const unsupportedGap = data.comparison
    ? data.comparison.questions
        .map((question) => ({
          question,
          gap:
            question.short.unsupported_citations.length -
            question.long.unsupported_citations.length,
        }))
        .sort((a, b) => b.gap - a.gap)[0]
    : null;

  const plaqueVerdict = [
    data.summary.survived ? `${data.summary.survived} survived` : null,
    data.summary.later_testimony
      ? `${data.summary.later_testimony} now ${
          data.summary.later_testimony === 1 ? "rests" : "rest"
        } on later testimony`
      : null,
    data.summary.disputed ? `${data.summary.disputed} became disputed` : null,
    data.summary.lost ? `${data.summary.lost} lost support` : null,
    data.summary.changed ? `${data.summary.changed} rewritten` : null,
  ]
    .filter(Boolean)
    .join(" · ");

  const auditBySlot = useMemo(() => {
    const map: Record<string, Review> = {};
    for (const review of data.review?.reviews ?? []) {
      if (review.verdict !== "sound") map[review.slot] = review;
    }
    return map;
  }, [data.review]);

  const briefSteps = [
    { label: "Visit the Academy, the Marketplace and the Archive", done: allVisited },
    { label: "Carve at least three findings into the plaque", done: carved.length >= 3 },
    { label: "Erase Plato's books and read the second run", done: erased },
  ];

  function visit(id: string) {
    setActivePlace(id);
    setVisited((current) => ({ ...current, [id]: true }));
  }

  function toggleCarve(slot: string) {
    setCarved((current) =>
      current.includes(slot) ? current.filter((item) => item !== slot) : [...current, slot],
    );
  }

  function openFinding(finding: Finding, phase: "before" | "after", title: string) {
    setDrawer({ kind: "finding", finding, title, phase });
  }

  function openLead() {
    setDrawer({ kind: "lead" });
  }

  function removeLead() {
    setLeadRemoving(true);
    window.setTimeout(() => {
      setLeadRemoved(true);
      setLeadRemoving(false);
      setDrawer(null);
    }, 950);
  }

  function erase() {
    if (!allVisited || erasing || erased) return;
    setErasing(true);
    setDrawer(null);
    window.setTimeout(() => {
      setErased(true);
      setErasing(false);
    }, 1900);
  }

  function reset() {
    setActivePlace("academy");
    setVisited({ academy: true });
    setCarved([]);
    setDrawer(null);
    setLeadRemoved(false);
    setLeadRemoving(false);
    setErasing(false);
    setErased(false);
    setSealed(false);
    setLiveQuestion("");
    setLiveReply(null);
    setLiveError(null);
    setBriefOpen(true);
  }

  function openAudit(slot: string) {
    const review = auditBySlot[slot];
    if (review) setDrawer({ kind: "review", review });
  }

  const soulChange =
    data.changes.find((change) => change.slot === "soul") ?? data.changes[0];

  const tourSteps = [
    {
      delay: 1400,
      caption:
        "Athens, after the books. The Academy, the Marketplace and the Archive still hold what was said about Plato.",
      action: () => {},
    },
    {
      delay: 3200,
      caption: "The Archive has a tempting lead: the One and the Dyad.",
      action: () => visit("archive"),
    },
    {
      delay: 3200,
      caption: "Open it. Read the actual passage before you trust the label.",
      action: () => setDrawer({ kind: "lead" }),
    },
    {
      delay: 5200,
      caption:
        "This is book 8 of Diogenes: the life of Pythagoras. The clue was never Plato's.",
      action: () => removeLead(),
    },
    {
      delay: 4600,
      caption: "The Academy can still speak: his will, his school, his circle.",
      action: () => {
        visit("academy");
        setCarved((current) => [...new Set([...current, "will"])]);
      },
    },
    {
      delay: 3800,
      caption: "The Marketplace adds the later testimony about the man.",
      action: () => {
        visit("marketplace");
        setCarved((current) => [...new Set([...current, "soul"])]);
      },
    },
    {
      delay: 3800,
      caption: "Now erase the four works attributed to Plato.",
      action: () => erase(),
    },
    {
      delay: 5000,
      caption:
        "A second whole-archive run rebuilds the plaque: six lines survived, one now rests on later testimony, one was rewritten.",
      action: () => {},
    },
    {
      delay: 5200,
      caption:
        "Every change opens both versions. The audit even flags a Pythagorean citation inside Plato's line.",
      action: () => soulChange && setDrawer({ kind: "change", change: soulChange }),
    },
    {
      delay: 6200,
      caption:
        "The long-context evidence is below: the full archive vs BM25, plus the repo's distributed-evidence benchmark.",
      action: () => {
        setDrawer(null);
        document.getElementById("comparison")?.scrollIntoView({ behavior: "smooth" });
      },
    },
  ];

  useEffect(() => {
    if (tourStep === null) return;
    if (tourStep >= tourSteps.length) {
      setTourStep(null);
      return;
    }
    const step = tourSteps[tourStep];
    const timer = window.setTimeout(() => {
      step.action();
      setTourStep((current) => (current === null ? null : current + 1));
    }, step.delay);
    return () => window.clearTimeout(timer);
    // tourSteps is rebuilt each render; the tour is driven by its index only.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [tourStep]);

  function startTour() {
    reset();
    setBriefOpen(false);
    setTourStep(0);
  }

  async function askLive(event: React.FormEvent) {
    event.preventDefault();
    const question = liveQuestion.trim();
    if (!question || liveLoading) return;
    setLiveLoading(true);
    setLiveError(null);
    setLiveReply(null);
    try {
      const response = await fetch("/api/city/ask", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          ...(cityApiKey.trim() ? { "x-subq-api-key": cityApiKey.trim() } : {}),
        },
        body: JSON.stringify({ question }),
      });
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.error ?? `request failed (${response.status})`);
      setLiveReply(payload as LiveReply);
    } catch (error) {
      setLiveError(error instanceof Error ? error.message : String(error));
    } finally {
      setLiveLoading(false);
    }
  }

  const central = erased ? data.after.central_question : data.before.central_question;

  return (
    <div className={styles.shell}>
      <header className={styles.masthead}>
        <div className={styles.kicker}>
          The Human Archive <span className={styles.dot}>·</span> An archive case
        </div>
        <h1 className={styles.title}>THE CITY THAT FORGOT PLATO</h1>
        <p className={styles.deck}>
          Plato&apos;s books have vanished. His enemies, students and biographers are
          still talking. Decide what the city can honestly put on a plaque.
        </p>
        <div className={styles.statsRow}>
          <span className={styles.stat}>
            <b>{data.meta.corpus.before.sections.toLocaleString()}</b> sections before
          </span>
          <span className={styles.stat}>
            <b>{data.meta.corpus.after.sections.toLocaleString()}</b> surviving
          </span>
          <span className={styles.stat}>
            <b>{shortNumber(data.meta.corpus.before.prompt_tokens)}</b> prompt tokens before
          </span>
          <span className={styles.stat}>
            <b>{shortNumber(data.meta.corpus.after.prompt_tokens)}</b> after
          </span>
          <span className={`${styles.stat} ${styles.recordedStat}`}>{data.meta.label}</span>
        </div>
      </header>

      <section className={styles.stage}>
        <div className={styles.cityColumn}>
          {!erased && (
            <div className={styles.caseBrief}>
              <div className={styles.briefHead}>
                <span>Case brief</span>
                <button onClick={() => setBriefOpen((value) => !value)}>
                  {briefOpen ? "hide" : "show"}
                </button>
              </div>
              {briefOpen && (
                <>
                  <p>
                    You are the city archivist. Plato&apos;s books have vanished; the
                    testimony about him has not. Decide what Athens can honestly carve.
                  </p>
                  <ol>
                    {briefSteps.map((step) => (
                      <li key={step.label} className={step.done ? styles.stepDone : ""}>
                        <span>{step.done ? "✓" : "○"}</span> {step.label}
                      </li>
                    ))}
                  </ol>
                  <button className={styles.tourButton} onClick={startTour}>
                    ▶ Play the guided case
                  </button>
                </>
              )}
            </div>
          )}
          <div className={styles.sceneFrame}>
            <AthensScene active={activePlace} visited={visited} onSelect={visit} />
            <div className={styles.candleGlow} aria-hidden />
          </div>
          <nav className={styles.places} aria-label="Places in the city">
            {data.places.map((place) => (
              <button
                key={place.id}
                className={`${styles.placeButton} ${activePlace === place.id ? styles.placeActive : ""}`}
                onClick={() => visit(place.id)}
              >
                <span className={styles.placeName}>{place.name}</span>
                <span className={styles.placeEpigraph}>{place.epigraph}</span>
                {visited[place.id] && <span className={styles.visitedMark}>visited</span>}
              </button>
            ))}
          </nav>

          <div className={styles.placePanel}>
            <div className={styles.panelHead}>
              <h2>{activePlaceData.name}</h2>
              <p>{activePlaceData.epigraph}</p>
            </div>

            {activePlace === "archive" && (
              <div
                className={`${styles.leadCard} ${leadRemoving ? styles.leadRemoving : ""} ${
                  leadRemoved ? styles.leadGone : ""
                }`}
              >
                {!leadRemoved ? (
                  <>
                    <div className={styles.leadKicker}>A tempting lead</div>
                    <h3>{data.lead.title}</h3>
                    <p>{data.lead.claim}</p>
                    <div className={styles.leadActions}>
                      <button className={styles.ghostButton} onClick={openLead}>
                        Open the cited passage
                      </button>
                      <span className={styles.citationLine}>[{data.lead.citation}]</span>
                    </div>
                    {erased && (
                      <p className={styles.leadAfterErase}>
                        This clue survived the erasure because it was never Plato&apos;s.
                        Open it before you trust it.
                      </p>
                    )}
                  </>
                ) : (
                  <div className={styles.leadStamp}>
                    <span>Removed from Plato&apos;s board</span>
                    <p>
                      The One and the Dyad passage concerns Pythagoras. It does not
                      settle the wider debate about Plato&apos;s unwritten teaching.
                    </p>
                  </div>
                )}
              </div>
            )}

            {placeFindings.length === 0 && (
              <p className={styles.muted}>
                No recorded finding for this place. The archive has nothing here that
                Savant could honestly carve.
              </p>
            )}

            {placeFindings.map((finding) => {
              const isCarved = carved.includes(finding.slot);
              return (
                <article key={finding.slot} className={styles.findingCard}>
                  <div className={styles.findingTop}>
                    <h3>{finding.claim}</h3>
                    {statusBadge(finding.status)}
                  </div>
                  <p className={styles.explanation}>{finding.explanation}</p>
                  <div className={styles.findingMeta}>
                    <span>
                      {finding.evidence.length} verified passage
                      {finding.evidence.length === 1 ? "" : "s"}
                    </span>
                    {finding.evidence[0] && (
                      <span className={styles.citationLine}>[{finding.evidence[0].passage_id}]</span>
                    )}
                  </div>
                  <div className={styles.cardActions}>
                    <button
                      className={styles.ghostButton}
                      onClick={() => openFinding(finding, "before", "Before the erasure")}
                    >
                      Open the evidence
                    </button>
                    <button
                      className={`${styles.carveButton} ${isCarved ? styles.carvedButton : ""}`}
                      onClick={() => toggleCarve(finding.slot)}
                    >
                      {isCarved ? "Carved into the plaque" : "Carve into the plaque"}
                    </button>
                  </div>
                </article>
              );
            })}
          </div>
        </div>

        <div className={styles.plaqueColumn}>
          <div className={`${styles.plaque} ${erasing ? styles.plaqueErasing : ""} ${erased ? styles.plaqueErased : ""}`}>
            <div className={styles.plaqueEdge} />
            <div className={styles.plaqueHead}>
              <span className={styles.plaqueKicker}>{erased ? "The plaque after the erasure" : "The unfinished plaque"}</span>
              <h2>What did Plato teach that he never wrote down?</h2>
            </div>
            {erased && plaqueVerdict && (
              <p className={styles.plaqueVerdict}>{plaqueVerdict}.</p>
            )}

            {!erased && (
              <div className={styles.plaqueLines}>
                {carvedFindings.length === 0 && (
                  <p className={styles.blankLine}>
                    The plaque is blank. Visit the city, open the evidence, and carve
                    what survives.
                  </p>
                )}
                {carvedFindings.map((finding) => (
                  <button
                    key={finding.slot}
                    className={styles.plaqueLine}
                    onClick={() => openFinding(finding, "before", "Carved before the erasure")}
                  >
                    <span className={styles.lineText}>{finding.claim}</span>
                    <span className={styles.lineMeta}>
                      {statusBadge(finding.status)}
                      <span className={styles.openMark}>open evidence →</span>
                    </span>
                  </button>
                ))}
              </div>
            )}

            {erased && (
              <div className={styles.changedLines}>
                {data.changes.map((change, index) => (
                  <button
                    key={change.slot}
                    className={styles.changeLine}
                    style={{ animationDelay: `${index * 90}ms` }}
                    onClick={() => setDrawer({ kind: "change", change })}
                  >
                    <div className={styles.changeTop}>
                      {outcomeBadge(change.outcome)}
                      <span className={styles.changeTitle}>{change.title}</span>
                      {change.evidence_shift === "replaced" && (
                        <span className={styles.shiftTag}>evidence replaced</span>
                      )}
                      {change.evidence_shift === "lost" && (
                        <span className={styles.shiftTag}>no citation survived</span>
                      )}
                      {change.evidence_shift === "gained" && (
                        <span className={styles.shiftTag}>evidence added</span>
                      )}
                      {change.evidence_shift === "narrowed" && (
                        <span className={styles.shiftTag}>evidence narrowed</span>
                      )}
                      {auditBySlot[change.slot] && (
                        <span className={styles.auditTag}>
                          audit: {auditBySlot[change.slot].verdict}
                        </span>
                      )}
                    </div>
                    <span className={styles.lineText}>
                      {(change.after ?? change.before)?.claim ?? "No claim survived."}
                    </span>
                    <span className={styles.openMark}>compare before and after →</span>
                  </button>
                ))}
              </div>
            )}

            <div className={`${styles.centralLine} ${central && (central.status === "unresolved" || central.status === "unsupported") ? styles.unfinished : ""}`}>
              <span className={styles.centralLabel}>The central question</span>
              <span className={styles.centralAnswer}>
                {central?.answer || "Not yet answered."}
              </span>
              {central && statusBadge(central.status)}
              {central && (central.status === "unresolved" || central.status === "unsupported") && (
                <span className={styles.unfinishedStamp}>UNFINISHED</span>
              )}
            </div>

            <details className={styles.legend}>
              <summary>What the badges mean</summary>
              <div className={styles.legendGrid}>
                {EVIDENCE_LEGEND.map(([status, text]) => (
                  <div key={status}>
                    {statusBadge(status)}
                    <span>{text}</span>
                  </div>
                ))}
              </div>
              <p>
                After the erasure the plaque also marks each line as survived, now
                later testimony, became disputed, lost its support, rewritten or new.
              </p>
            </details>

            {sealed && (
              <div className={styles.sealBlock}>
                <div className={styles.waxSeal}>Θ</div>
                <p>
                  The plaque is sealed with what the city can defend: the man, his
                  household, his school, and the questions the archive cannot settle.
                </p>
                {central?.why && <p className={styles.sealWhy}>{central.why}</p>}
                {sealed && data.comparison && (
                  <a className={styles.scrollCue} href="#comparison">
                    Read the long-context comparison ↓
                  </a>
                )}
              </div>
            )}
          </div>

          <div className={styles.shelf}>
            <div className={styles.shelfHead}>
              <span>Plato&apos;s books in this archive</span>
              <span>{data.excluded_works.reduce((total, work) => total + work.sections, 0)} sections</span>
            </div>
            <ul>
              {data.excluded_works.map((work, index) => (
                <li
                  key={work.doc_id}
                  className={erased ? styles.ash : ""}
                  style={{ transitionDelay: `${index * 110}ms` }}
                >
                  <span className={styles.bookTitle}>{work.title}</span>
                  <span className={styles.bookMeta}>{work.sections} sections</span>
                </li>
              ))}
            </ul>
            <p className={styles.shelfNote}>
              {erased
                ? `Removed by the documented exclusion rule: ${data.meta.corpus.after.excluded_sections?.toLocaleString() ?? "130"} sections, ${data.meta.corpus.after.excluded_tokens_proxy_estimate?.toLocaleString() ?? "81,183"} estimated tokens. Everything else stayed.`
                : "These are the works the erasure will remove. The rest of the archive stays."}
            </p>
          </div>

          {!erased && (
            <button
              className={`${styles.eraseButton} ${allVisited ? styles.eraseReady : ""}`}
              onClick={erase}
              disabled={!allVisited || erasing}
            >
              {erasing ? "The books are turning to ash…" : "Erase Plato's Books"}
            </button>
          )}
          {!allVisited && !erased && (
            <p className={styles.eraseHint}>Visit all three places before you erase.</p>
          )}

          {erased && summaryEntries.length > 0 && (
            <div className={styles.summaryStrip}>
              {summaryEntries.map(([outcome, count]) => (
                <div
                  key={outcome}
                  className={`${styles.summaryItem} ${count === 0 ? styles.summaryZero : ""}`}
                >
                  <b>{count}</b>
                  <span>{OUTCOME_LABEL[outcome] ?? outcome}</span>
                </div>
              ))}
            </div>
          )}

          {erased && (
            <details className={styles.provenance}>
              <summary>How this was recorded</summary>
              <ul>
                <li>
                  Model <code>{data.meta.model}</code>, reasoning effort high, one request per
                  run over the whole eligible archive.
                </li>
                <li>
                  Before: {data.before.prompt_tokens?.toLocaleString()} prompt tokens,{" "}
                  {data.before.elapsed_seconds}s.
                </li>
                <li>
                  After: {data.after.prompt_tokens?.toLocaleString()} prompt tokens,{" "}
                  {data.after.elapsed_seconds}s.
                </li>
                <li>{data.meta.corpus.after.exclusion_rule}</li>
                <li>
                  Playback is recorded. The live field sends a fresh question to the API.
                </li>
              </ul>
            </details>
          )}

          {erased && !sealed && (
            <button className={styles.sealButton} onClick={() => setSealed(true)}>
              Seal the plaque
            </button>
          )}
          {erased && (
            <button className={styles.resetButton} onClick={reset}>
              Begin again
            </button>
          )}
        </div>
      </section>

      {data.comparison && (
        <section id="comparison" className={styles.wideSection}>
          <div className={styles.sectionHead}>
            <span className={styles.sectionKicker}>Why the long context matters</span>
            <h2>Same model. Same questions. Two contexts.</h2>
            <p>
              One request held the whole surviving archive. The other held only BM25
              passages from the same archive, under a 10K-token budget per question.
              Reference evidence was verified by hand before the run.
            </p>
          </div>
          <div className={styles.comparisonTableWrap}>
            <table className={styles.comparisonTable}>
              <thead>
                <tr>
                  <th>Question</th>
                  <th>Type</th>
                  <th>Long-context recall</th>
                  <th>Retrieval recall</th>
                  <th>Long unsupported</th>
                  <th>Retrieval unsupported</th>
                </tr>
              </thead>
              <tbody>
                {data.comparison.questions.map((question) => (
                  <tr
                    key={question.id}
                    className={question.id === data.comparison?.highlight_question ? styles.highlightRow : ""}
                  >
                    <td>
                      <b>{question.id}</b> {question.question}
                    </td>
                    <td>{question.type.replace("_", " ")}</td>
                    <td>{question.long.reference_recall == null ? "n/a" : question.long.reference_recall.toFixed(2)}</td>
                    <td>{question.short.reference_recall == null ? "n/a" : question.short.reference_recall.toFixed(2)}</td>
                    <td>{question.long.unsupported_citations.length}</td>
                    <td>{question.short.unsupported_citations.length}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <details className={styles.referenceDetails}>
            <summary>Reference evidence, verified by hand before the run</summary>
            {data.comparison.questions.map((question) => (
              <div key={question.id}>
                <b>{question.id}</b> {question.note}{" "}
                <span className={styles.citationLine}>
                  {question.reference_ids.length
                    ? question.reference_ids.join(" · ")
                    : "no reference passage - the correct answer is a refusal"}
                </span>
              </div>
            ))}
          </details>
          <div className={styles.comparisonNote}>
            <p>
              <b>Observed:</b> {data.comparison.observed_difference} No result is
              rounded up: a tie is reported as a tie, and a missing reference is
              reported as missing.
            </p>
            {unsupportedGap && unsupportedGap.gap > 0 && (
              <p>
                <b>Clearest difference:</b> {unsupportedGap.question.id} - retrieval
                cited {unsupportedGap.question.short.unsupported_citations.length}{" "}
                unsupported passages, long context cited{" "}
                {unsupportedGap.question.long.unsupported_citations.length}.
              </p>
            )}
            <p className={styles.muted}>
              Settings: {data.comparison.settings.model as string}, effort{" "}
              {data.comparison.settings.effort as string},{" "}
              {data.comparison.settings.short_budget_per_question as number} tokens per
              question for retrieval. Full results in{" "}
              <code>research/plato/city/data/comparison.json</code>.
            </p>
          </div>
          {data.comparison_high && (
            <p className={styles.muted}>
              Robustness check at {data.comparison_high.effort} reasoning effort, same two
              conditions: mean reference recall{" "}
              {recall(data.comparison_high.long_aggregate.mean_reference_recall)} long-context
              vs {recall(data.comparison_high.short_aggregate.mean_reference_recall)}{" "}
              retrieval; unsupported citations{" "}
              {String(data.comparison_high.long_aggregate.total_unsupported_citations)} vs{" "}
              {String(data.comparison_high.short_aggregate.total_unsupported_citations)}.{" "}
              {data.comparison_high.observed_difference}. Both runs are kept in
              <code> research/plato/city/data</code>; neither replaces the other.
            </p>
          )}
          <div className={styles.widerBenchmark}>
            <span className={styles.sectionKicker}>Corroboration from the wider repository</span>
            <p>
              The repo&apos;s <b>Distributed Evidence Challenge</b> - five frozen questions
              whose evidence spans distant documents, three samples per arm - is built
              for exactly this. Native 3.5M context scored <b>{DISTRIBUTED_EVIDENCE.native}</b>{" "}
              citation recall against <b>{DISTRIBUTED_EVIDENCE.hybrid}</b> for hybrid
              retrieval ({DISTRIBUTED_EVIDENCE.nativeNormalized} vs{" "}
              {DISTRIBUTED_EVIDENCE.hybridNormalized} after citation-format
              normalization). The pilot ladder rises{" "}
              <b>{DISTRIBUTED_EVIDENCE.ladder}</b> from 100K to 3.5M.
            </p>
            <p className={styles.muted}>
              This is the repository&apos;s existing n=3 pilot, not part of tonight&apos;s
              four-question run above. On narrower extension questions retrieval is
              competitive, so the defensible claim is routing by task type - whole-archive
              reading for synthesis, retrieval for targeted lookup - not universal
              superiority. Full table: {DISTRIBUTED_EVIDENCE.source}.
            </p>
          </div>
        </section>
      )}

      {erased && data.review && (
        <section className={styles.wideSection}>
          <div className={styles.sectionHead}>
            <span className={styles.sectionKicker}>A second pass</span>
            <h2>The auditor reads the plaque</h2>
            <p>{data.review.overall}</p>
          </div>
          <div className={styles.reviewGrid}>
            {data.review.reviews.map((review, index) => (
              <button
                key={`${review.slot}-${index}`}
                className={styles.reviewCard}
                onClick={() => setDrawer({ kind: "review", review })}
              >
                <div className={styles.reviewTop}>
                  <span className={styles.reviewVerdict}>{review.verdict}</span>
                  <span className={styles.reviewSlot}>{review.slot.replace("_", " ")}</span>
                </div>
                <p>{review.problem ?? "No problem found."}</p>
                {review.correction && <p className={styles.reviewFix}>{review.correction}</p>}
                <span className={styles.openMark}>open the auditor&apos;s evidence →</span>
              </button>
            ))}
          </div>
        </section>
      )}

      {erased && (
        <section className={styles.wideSection}>
          <div className={styles.sectionHead}>
            <span className={styles.sectionKicker}>A live question</span>
            <h2>Ask the surviving city</h2>
            <p>
              This field is not recorded. It sends your question to Savant with the
              surviving archive in context - about{" "}
              {(data.meta.corpus.after.prompt_tokens ?? data.meta.corpus.after.tokens_proxy_estimate).toLocaleString()}{" "}
              tokens. It took about 90 seconds in our test.
            </p>
          </div>
          <form className={styles.liveForm} onSubmit={askLive}>
            <input
              type="password"
              value={cityApiKey}
              onChange={(event) => setCityApiKey(event.target.value)}
              placeholder="Your SubQ API key (live questions only; not stored)"
              autoComplete="off"
              aria-label="SubQ API key"
            />
            <input
              value={liveQuestion}
              onChange={(event) => setLiveQuestion(event.target.value)}
              placeholder="Who does the monad and dyad passage actually discuss?"
              maxLength={500}
              aria-label="Ask the surviving archive"
            />
            <button type="submit" disabled={liveLoading || !liveQuestion.trim()}>
              {liveLoading ? "Savant is reading…" : "Ask"}
            </button>
          </form>
          {liveLoading && (
            <div className={styles.liveLoading}>
              <span className={styles.flame} aria-hidden />
              The candle is burning. Savant is reading the whole surviving archive.
            </div>
          )}
          {liveError && <div className={styles.liveError}>{liveError}</div>}
          {liveReply && (
            <div className={styles.liveReply}>
              <div className={styles.liveReplyHead}>
                <span className={styles.liveTag}>Live Savant call</span>
                <span className={styles.muted}>
                  {liveReply.model}
                  {liveReply.usage?.prompt_tokens
                    ? ` · ${liveReply.usage.prompt_tokens.toLocaleString()} prompt tokens`
                    : ""}
                </span>
              </div>
              <p>{liveReply.answer}</p>
              <div className={styles.liveCitations}>
                {liveReply.citations.map((citation) => (
                  <button
                    key={citation.citation}
                    onClick={() => setDrawer({ kind: "live", citation, answer: liveReply.answer })}
                  >
                    [{citation.citation}]
                  </button>
                ))}
                {liveReply.rejected_citations.length > 0 && (
                  <span className={styles.rejected}>
                    rejected ids (no such passage): {liveReply.rejected_citations.join(", ")}
                  </span>
                )}
              </div>
            </div>
          )}
        </section>
      )}

      <footer className={styles.footer}>
        <p>
          Built on The Human Archive: Perseus Digital Library (CC BY-SA 4.0), Oracc /
          State Archives of Assyria (CC BY-SA 3.0), First1KGreek (per text), and the
          Vesuvius Challenge transcriptions. Case data: recorded SubQ Savant 1.4 runs
          over <code>data/packs/pack-3500k.jsonl</code>. Playback is labelled; the live
          field calls the API.
        </p>
        <p className={styles.muted}>
          Every quotation is the stored source text. Every citation was checked
          against the archive before it was rendered. The erasure is fiction; the
          texts are not.
        </p>
      </footer>

      {tourStep !== null && tourSteps[tourStep] && (
        <div className={styles.tourCaption} key={tourStep}>
          <span className={styles.tourProgress}>
            {String(tourStep + 1).padStart(2, "0")} / {tourSteps.length}
          </span>
          <p>{tourSteps[tourStep].caption}</p>
          <button onClick={() => setTourStep(null)}>Stop</button>
        </div>
      )}

      {drawer && (
        <div className={styles.drawerScrim} onClick={() => setDrawer(null)}>
          <aside
            className={styles.drawer}
            onClick={(event) => event.stopPropagation()}
            aria-label="Evidence drawer"
          >
            <button className={styles.drawerClose} onClick={() => setDrawer(null)}>
              close ✕
            </button>

            {drawer.kind === "finding" && (
              <>
                <div className={styles.drawerKicker}>{drawer.title}</div>
                <h2>{drawer.finding.claim}</h2>
                <div className={styles.drawerBadges}>{statusBadge(drawer.finding.status)}</div>
                <p className={styles.drawerExplanation}>{drawer.finding.explanation}</p>
                {drawer.finding.evidence.map((evidence) => (
                  <PassageBlock
                    key={`${evidence.passage_id}-${evidence.quote}`}
                    citation={evidence.passage_id}
                    passage={data.passages[evidence.passage_id]}
                    quote={evidence.quote}
                    person={evidence.person_discussed}
                  />
                ))}
                {drawer.finding.conflicting_testimony && (
                  <div className={styles.drawerNote}>
                    <b>Conflicting testimony.</b> {drawer.finding.conflicting_testimony}
                  </div>
                )}
                {drawer.finding.what_remains_unresolved && (
                  <div className={styles.drawerNote}>
                    <b>Unresolved.</b> {drawer.finding.what_remains_unresolved}
                  </div>
                )}
              </>
            )}

            {drawer.kind === "change" && (
              <>
                <div className={styles.drawerKicker}>Before and after the erasure</div>
                <h2>{drawer.change.title}</h2>
                <div className={styles.drawerBadges}>{outcomeBadge(drawer.change.outcome)}</div>
                <p className={styles.evidenceShiftNote}>
                  {drawer.change.evidence_shift === "replaced"
                    ? "The second run still supports this claim, but on different passages. Both sets are shown below."
                    : drawer.change.evidence_shift === "lost"
                      ? "The second run cited nothing for this claim. The first run's passages are shown below."
                      : drawer.change.evidence_shift === "narrowed"
                        ? "The second run kept this claim but dropped some of the first run's passages."
                        : drawer.change.evidence_shift === "gained"
                          ? "The second run kept this claim and added passages."
                          : "The two runs are independent Savant samples. A difference may come from the erasure or from the model's different reading; both are shown below so you can judge."}
                </p>
                {auditBySlot[drawer.change.slot] && (
                  <div className={styles.drawerNote}>
                    <b>Audit verdict: {auditBySlot[drawer.change.slot]?.verdict}.</b>{" "}
                    {auditBySlot[drawer.change.slot]?.problem}{" "}
                    {auditBySlot[drawer.change.slot]?.correction && (
                      <>Suggested correction: {auditBySlot[drawer.change.slot]?.correction} </>
                    )}
                    <button
                      className={styles.inlineLink}
                      onClick={() => openAudit(drawer.change.slot)}
                    >
                      Open the auditor&apos;s evidence →
                    </button>
                  </div>
                )}
                {drawer.change.before && (
                  <div className={styles.phaseBlock}>
                    <div className={styles.phaseLabel}>Before</div>
                    <p>{drawer.change.before.claim}</p>
                    <div className={styles.drawerBadges}>{statusBadge(drawer.change.before.status)}</div>
                    {drawer.change.before.evidence.map((evidence) => (
                      <PassageBlock
                        key={`b-${evidence.passage_id}-${evidence.quote}`}
                        citation={evidence.passage_id}
                        passage={data.passages[evidence.passage_id]}
                        quote={evidence.quote}
                        person={evidence.person_discussed}
                      />
                    ))}
                  </div>
                )}
                {drawer.change.after && (
                  <div className={styles.phaseBlock}>
                    <div className={styles.phaseLabel}>After</div>
                    <p>{drawer.change.after.claim}</p>
                    <div className={styles.drawerBadges}>{statusBadge(drawer.change.after.status)}</div>
                    {drawer.change.after.evidence.map((evidence) => (
                      <PassageBlock
                        key={`a-${evidence.passage_id}-${evidence.quote}`}
                        citation={evidence.passage_id}
                        passage={data.passages[evidence.passage_id]}
                        quote={evidence.quote}
                        person={evidence.person_discussed}
                      />
                    ))}
                  </div>
                )}
                {!drawer.change.after && (
                  <div className={styles.drawerNote}>
                    The second run returned no claim for this slot. The city cannot
                    honestly keep this line.
                  </div>
                )}
              </>
            )}

            {drawer.kind === "lead" && (
              <>
                <div className={styles.drawerKicker}>The tempting lead</div>
                <h2>{data.lead.title}</h2>
                <p>{data.lead.claim}</p>
                <PassageBlock
                  citation={data.lead.citation}
                  passage={data.passages[data.lead.citation]}
                />
                <PassageBlock
                  citation={data.lead.context_citation}
                  passage={data.passages[data.lead.context_citation]}
                />
                <div className={styles.revealBox}>
                  <div className={styles.revealStamp}>ΠΥΘΑΓΟΡΑΣ</div>
                  <p>{data.lead.reveal}</p>
                  <p className={styles.muted}>{data.lead.caveat}</p>
                </div>
                {!leadRemoved && (
                  <button className={styles.removeLeadButton} onClick={removeLead}>
                    Remove it from Plato&apos;s evidence board
                  </button>
                )}
              </>
            )}

            {drawer.kind === "review" && (
              <>
                <div className={styles.drawerKicker}>The auditor&apos;s second pass</div>
                <h2>{drawer.review.verdict}</h2>
                <p>{drawer.review.problem ?? "No problem found."}</p>
                {drawer.review.correction && (
                  <div className={styles.drawerNote}>
                    <b>Suggested correction.</b> {drawer.review.correction}
                  </div>
                )}
                {drawer.review.evidence.map((evidence) => (
                  <PassageBlock
                    key={`r-${evidence.passage_id}-${evidence.quote}`}
                    citation={evidence.passage_id}
                    passage={data.passages[evidence.passage_id]}
                    quote={evidence.quote}
                    person={evidence.person_discussed}
                  />
                ))}
              </>
            )}

            {drawer.kind === "live" && (
              <>
                <div className={styles.drawerKicker}>A live citation</div>
                <h2>[{drawer.citation.citation}]</h2>
                <p className={styles.muted}>{drawer.answer}</p>
                <div className={styles.passageBlock}>
                  <div className={styles.passageHead}>
                    <span className={styles.citationLine}>[{drawer.citation.citation}]</span>
                    <span className={styles.sourceLine}>
                      {drawer.citation.author}
                      {drawer.citation.work ? ` · ${drawer.citation.work}` : ""}
                    </span>
                  </div>
                  <blockquote className={styles.passageText}>{drawer.citation.text}</blockquote>
                </div>
              </>
            )}
          </aside>
        </div>
      )}
    </div>
  );
}
