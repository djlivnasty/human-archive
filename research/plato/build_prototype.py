#!/usr/bin/env python3
"""Generate the local "Real Plato" research prototype.

Embeds full passages from the r4 archive so every quotation is exact, then
writes a self-contained interactive case file at research/plato/index.html.
No deployment, no external assets.

    python research/plato/build_prototype.py
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PACK = ROOT / "data" / "packs" / "pack-3500k.jsonl"
OUT = Path(__file__).resolve().parent / "index.html"

# citation, category, label, evidence class, badge
SOURCES = [
    ("PER-TLG0004-001-ENG2:3.1.1", "Biography", "Birth and family", "direct ancient testimony", "green"),
    ("PER-TLG0004-001-ENG2:3.1.2", "Biography", "The Apollo legend", "legend / conflicting testimony", "amber"),
    ("PER-TLG0004-001-ENG2:3.1.5", "Biography", "Painter and poet", "direct ancient testimony", "green"),
    ("PER-TLG0004-001-ENG2:3.1.6", "Biography", "Socrates, then Cratylus", "direct ancient testimony", "green"),
    ("PER-TLG0004-001-ENG2:3.1.9", "Biography", "The Pythagorean books", "ancient testimony, attributed to Satyrus", "amber"),
    ("PER-TLG0004-001-ENG2:3.1.37", "Biography", "He names himself nowhere else", "direct ancient testimony", "green"),
    ("PER-TLG0004-001-ENG2:3.1.41", "Biography", "Buried in the Academy", "direct ancient testimony", "green"),
    ("PER-TLG0004-001-ENG2:3.1.43", "Biography", "The will", "document, quoted by Diogenes", "green"),
    ("PER-TLG0004-001-ENG2:3.1.46", "Biography", "The disciples", "direct ancient testimony", "green"),
    ("PER-TLG0004-001-ENG2:3.1.57", "Biography", "56 genuine dialogues", "ancient catalogue", "green"),
    ("PER-TLG0004-001-ENG2:3.1.78", "Biography", "Assimilation to God", "ancient paraphrase", "green"),
    ("PER-TLG0004-001-ENG2:3.1.86", "Unwritten", "Unwritten law", "not about Plato's doctrines", "red"),
    ("PER-TLG0004-001-ENG2:8.1.25", "Unwritten", "Monad and indefinite dyad", "Pythagorean doxography", "amber"),
    ("PER-TLG0094-003-ENG2:4.7", "Doxography", "The soul's immortality", "later doxography", "amber"),
    ("PER-TLG0094-003-ENG2:5.1", "Doxography", "Divination", "later doxography", "amber"),
    ("PER-TLG0094-003-ENG2:5.2", "Doxography", "Whence dreams arise", "later doxography", "amber"),
]

TIMELINE = [
    ("archaic", "Solon, Plato's maternal ancestor (per Diogenes)."),
    ("428/427 BCE", "Plato born at Athens; Ariston is named as his father."),
    ("399 BCE", "Socrates executed; Plato turns to Cratylus and others."),
    ("388/387 BCE", "First journey to Sicily; ransomed by Anniceris."),
    ("c. 387 BCE", "The Academy is founded; he is buried there in 348/7."),
    ("367, 361 BCE", "Second and third Sicilian journeys (Dion, Dionysius)."),
    ("348/347 BCE", "Plato dies; Speusippus succeeds him at the Academy."),
    ("c. 335 BCE", "Aristotle leaves the Academy; the school continues."),
    ("1st-2nd c. CE", "Doxographic portraits such as Pseudo-Plutarch's."),
    ("3rd c. CE", "Diogenes Laertius compiles the Life of Plato."),
]

CSS = """
:root { color-scheme: dark; }
* { box-sizing: border-box; }
body { margin: 0; background: #09090b; color: #e4e4e7; font-family: ui-sans-serif, system-ui, -apple-system, sans-serif; line-height: 1.55; }
header { padding: 48px 28px 24px; border-bottom: 1px solid #27272a; background: radial-gradient(1000px 300px at 20% -10%, rgba(16,185,129,.16), transparent); }
main { max-width: 980px; margin: 0 auto; padding: 28px; }
h1 { font-family: Georgia, serif; font-weight: 600; letter-spacing: -.02em; margin: 0 0 8px; font-size: 40px; }
h2 { font-family: Georgia, serif; font-weight: 600; margin: 36px 0 12px; font-size: 24px; }
h3 { margin: 0 0 4px; font-size: 15px; }
.kicker { text-transform: uppercase; letter-spacing: .28em; font-size: 11px; color: #34d399; margin-bottom: 12px; }
.sub { color: #a1a1aa; max-width: 720px; }
.chips { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 16px; }
.chip { border: 1px solid #3f3f46; border-radius: 999px; padding: 4px 10px; font-size: 12px; color: #d4d4d8; }
.chip b { color: #34d399; }
nav { display: flex; flex-wrap: wrap; gap: 6px; margin: 20px 0 8px; }
nav button { background: transparent; border: 1px solid #3f3f46; color: #a1a1aa; padding: 7px 14px; border-radius: 999px; cursor: pointer; font-size: 13px; }
nav button.active { background: #34d399; color: #052e22; border-color: #34d399; font-weight: 600; }
section { display: none; }
section.active { display: block; }
.card { border: 1px solid #27272a; background: #101014; border-radius: 14px; padding: 16px 18px; margin: 10px 0; }
details.card summary { cursor: pointer; list-style: none; }
details.card summary::-webkit-details-marker { display: none; }
.meta { display: flex; flex-wrap: wrap; gap: 10px; align-items: center; font-size: 12px; color: #71717a; }
.mono { font-family: ui-monospace, SFMono-Regular, Menlo, monospace; }
.badge { border-radius: 999px; padding: 2px 9px; font-size: 11px; border: 1px solid; }
.badge.green { color: #6ee7b7; border-color: #065f46; background: rgba(16,185,129,.1); }
.badge.amber { color: #fcd34d; border-color: #713f12; background: rgba(245,158,11,.1); }
.badge.red { color: #fda4af; border-color: #881337; background: rgba(244,63,94,.1); }
.passage { margin-top: 12px; border-top: 1px solid #27272a; padding-top: 10px; color: #d4d4d8; font-family: Georgia, serif; }
.filters { display: flex; gap: 6px; flex-wrap: wrap; margin: 12px 0; }
.filters button { background: #18181b; border: 1px solid #3f3f46; color: #a1a1aa; padding: 5px 12px; border-radius: 999px; cursor: pointer; font-size: 12px; }
.filters button.on { color: #052e22; background: #34d399; border-color: #34d399; }
.timeline { border-left: 2px solid #27272a; margin-left: 8px; padding-left: 20px; }
.timeline div { margin: 14px 0; position: relative; }
.timeline div::before { content: ""; position: absolute; left: -25px; top: 7px; width: 8px; height: 8px; border-radius: 50%; background: #34d399; }
.timeline b { color: #e4e4e7; }
ul.claims li { margin: 8px 0; }
.note { border-left: 3px solid #34d399; padding: 8px 14px; background: rgba(16,185,129,.06); color: #a1a1aa; font-size: 14px; }
footer { max-width: 980px; margin: 20px auto 60px; padding: 0 28px; color: #52525b; font-size: 12px; }
"""

JS = """
const data = __DATA__;
const timeline = __TIMELINE__;
function show(id) {
  document.querySelectorAll("section").forEach(s => s.classList.toggle("active", s.id === id));
  document.querySelectorAll("nav button").forEach(b => b.classList.toggle("active", b.dataset.tab === id));
}
function render() {
  const explorer = document.getElementById("explorer");
  explorer.innerHTML = data.map((item, i) => `
    <details class="card" data-cat="${item.category}">
      <summary>
        <h3>${item.label}</h3>
        <div class="meta">
          <span class="mono">${item.citation}</span>
          <span class="badge ${item.badge}">${item.evidence}</span>
          <span>${item.category}</span>
        </div>
      </summary>
      <div class="passage">${item.text.replace(/</g, "&lt;")}</div>
    </details>`).join("");
  document.getElementById("timeline").innerHTML = timeline.map(([when, what]) =>
    `<div><b>${when}</b> - ${what}</div>`).join("");
}
function filter(cat, button) {
  document.querySelectorAll(".filters button").forEach(b => b.classList.toggle("on", b === button));
  document.querySelectorAll("#explorer details").forEach(d => {
    d.style.display = (cat === "All" || d.dataset.cat === cat) ? "" : "none";
  });
}
document.addEventListener("DOMContentLoaded", () => {
  render();
  document.querySelector("nav button").classList.add("active");
  document.querySelector("section").classList.add("active");
});
"""

HTML = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>The Real Plato - research prototype</title>
<style>__CSS__</style>
</head>
<body>
<header>
  <div class="kicker">The Human Archive - research prototype</div>
  <h1>The Real Plato</h1>
  <p class="sub">What the archive can show about Plato the man, the school, the legend and the unwritten question - and what it cannot.</p>
  <div class="chips">
    <span class="chip"><b>4</b> Platonic works in the archive</span>
    <span class="chip"><b>225</b> Plato mentions in Diogenes</span>
    <span class="chip"><b>0</b> Seventh Letter testimony</span>
    <span class="chip"><b>0</b> Aristotle on Plato</span>
    <span class="chip">not published</span>
  </div>
</header>
<main>
  <nav>
    <button data-tab="man" onclick="show('man')">The Man</button>
    <button data-tab="unwritten" onclick="show('unwritten')">The Unwritten Question</button>
    <button data-tab="never" onclick="show('never')">What He Never Said</button>
    <button data-tab="unknown" onclick="show('unknown')">What Remains Unknown</button>
    <button data-tab="explorer" onclick="show('explorer')">Evidence Explorer</button>
    <button data-tab="timeline" onclick="show('timeline')">Timeline</button>
  </nav>

  <section id="man">
    <h2>The man, not the myth</h2>
    <p>Diogenes Laertius preserves a life with a birth story, a school, disciples and a will. The archive holds that life in full enough to see the ordinary person behind the legend.</p>
    <div class="note">Every quotation is from the r4 archive (Perseus English translation of Diogenes). The Greek original is not in this archive.</div>
    <div id="man-cards"></div>
    <p>Read in the Evidence Explorer: <span class="mono">3.1.1, 3.1.2, 3.1.43, 3.1.46, 3.1.78</span>.</p>
  </section>

  <section id="unwritten">
    <h2>Did Plato teach what he never wrote?</h2>
    <p>The historical question: did Plato teach a systematic doctrine orally that the dialogues do not contain?</p>
    <p><b>What this archive has:</b> no testimony about the lecture <i>On the Good</i>, no <span class="mono">agrapha dogmata</span>, no Seventh Letter, and no Aristotle on the One and the Dyad. The single One/Dyad passage is Diogenes on <i>Pythagoras</i> (<span class="mono">8.1.25</span>); the single "unwritten" passage is on unwritten <i>law</i> (<span class="mono">3.1.86</span>).</p>
    <p><b>What can be reconstructed here:</b> nothing about the content of unwritten doctrines. Only that a monad-dyad framework existed in the later tradition.</p>
    <p><b>Modern scholarship (not from the archive):</b> the Tuebingen School (Kraemer, Gaiser) reconstructs a theory of principles from Aristotle and early Academy testimony. Critics (Cherniss, Ferber, Wieland and others) argue the evidence is insufficient for a deliberately withheld system, that Aristotle may have systematized more than Plato taught, and that the principles may be a late tentative hypothesis. Literature check: web search, December 12, 2026, English sources only.</p>
    <p><b>What would change the conclusion:</b> adding Aristotle's <i>Metaphysics</i> and <i>Physics</i> testimony, the <i>On the Good</i> reports (Aristoxenus, Simplicius), the Seventh Letter, and Old Academy texts.</p>
  </section>

  <section id="never">
    <h2>What Plato never actually said</h2>
    <ul class="claims">
      <li><b>"I am the son of Apollo."</b> A legend reported by Speusippus, Clearchus and Anaxilaiades in Diogenes - in the same biography that names Ariston as his father.</li>
      <li><b>"I taught a secret doctrine of the One and the Dyad."</b> No such testimony in this archive; the dyad passage is about Pythagoras.</li>
      <li><b>"The world we see is a dream."</b> The dialogues that discuss this are absent, and nothing in the four present dialogues says it.</li>
      <li><b>"I never wrote anything."</b> Ancient tradition counts 56 genuine dialogues and discusses their style and order.</li>
      <li><b>"Soul is immortal because I said so."</b> That is Pseudo-Plutarch's doxographic summary of "Plato and Pythagoras".</li>
    </ul>
  </section>

  <section id="unknown">
    <h2>What remains unknown</h2>
    <ul class="claims">
      <li>The content, if any, of Plato's oral teaching.</li>
      <li>Whether the will and the birth anecdotes are reliable.</li>
      <li>The authenticity of the Epinomis (present) and Cleitophon (present).</li>
      <li>Whether Pseudo-Plutarch's Plato is Plato or the Academy's Plato.</li>
      <li>What the Herculaneum library knew of Plato outside our sample.</li>
    </ul>
  </section>

  <section id="explorer">
    <h2>Evidence Explorer</h2>
    <p>Every passage is the archive's own text, with its exact citation and an evidence class.</p>
    <div class="filters">
      <button class="on" onclick="filter('All', this)">All</button>
      <button onclick="filter('Biography', this)">Biography</button>
      <button onclick="filter('Doxography', this)">Doxography</button>
      <button onclick="filter('Unwritten', this)">Unwritten question</button>
    </div>
    <div id="explorer"></div>
  </section>

  <section id="timeline">
    <h2>Timeline</h2>
    <p>Standard chronology, added by hand; the corpus itself has no dates.</p>
    <div class="timeline" id="timeline"></div>
  </section>
</main>
<footer>Research prototype for internal review. Sources: Perseus Digital Library (CC BY-SA 4.0), via the r4 archive. No part of this is published or for sale.</footer>
<script>__JS__</script>
</body>
</html>
"""


def main() -> int:
    passages = {
        f"{record['doc_id']}:{record['section']}": record["text"]
        for record in map(json.loads, PACK.open(encoding="utf-8"))
    }
    data = []
    for citation, category, label, evidence, badge in SOURCES:
        text = passages.get(citation)
        if text is None:
            raise SystemExit(f"citation not in archive: {citation}")
        data.append(
            {
                "citation": citation,
                "category": category,
                "label": label,
                "evidence": evidence,
                "badge": badge,
                "text": text,
            }
        )
    html = (
        HTML.replace("__CSS__", CSS)
        .replace("__JS__", JS)
        .replace("__DATA__", json.dumps(data, ensure_ascii=False))
        .replace("__TIMELINE__", json.dumps(TIMELINE, ensure_ascii=False))
    )
    OUT.write_text(html, encoding="utf-8")
    print(f"wrote {OUT}: {len(data)} passages, {len(html):,} chars")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
