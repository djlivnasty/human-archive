#!/usr/bin/env python3
"""Build web/data/discoveries.json from the doxography collation.

Each entry is a source-conflict lead found by reading the whole shelf, with
exact passages pulled from the archive and an honest literature status. The
page is labelled "leads, not discoveries".

    python scripts/build_discoveries.py
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PACK = ROOT / "data" / "packs" / "pack-3500k.jsonl"
SHELVES = ROOT / "data" / "shelves"
OUTPUT = ROOT / "web" / "data" / "discoveries.json"

ESTABLISHED = "established in modern scholarship"
DOCUMENTED = "obscure but documented"
UNCHECKED = "not yet checked against the literature"

LEADS = [
    {
        "id": "D-01",
        "title": "Who first saw that the evening star is the morning star?",
        "doctrine": "Hesperus (evening star) and Phosphorus (morning star) are the same body.",
        "sides": [
            ("PER-TLG0004-001-ENG2:8.1.14", "Pythagoras"),
            ("PER-TLG0004-001-ENG2:9.3.23", "Parmenides (Favorinus); others say Pythagoras"),
        ],
        "status": ESTABLISHED,
        "note": "Diogenes himself reports both, and the Suda entry quotes him. Burnet and Calenda discuss it.",
        "falsifier": "A contemporary source naming a third discoverer, or evidence that one report is merely copied from the other.",
    },
    {
        "id": "D-02",
        "title": "Who sacrificed the ox for a geometry theorem?",
        "doctrine": "A geometer sacrificed an ox after proving a theorem about the right-angled triangle or the circle.",
        "sides": [
            ("PER-TLG0004-001-ENG2:1.1.24", "Thales (Pamphila)"),
            ("PER-TLG0004-001-ENG2:1.1.25", "Pythagoras (Apollodorus)"),
            ("PER-TLG0004-001-ENG2:8.1.12", "Pythagoras (Apollodorus, hypotenuse theorem)"),
        ],
        "status": ESTABLISHED,
        "note": "Heath, Dicks and the Loeb notes treat it as a stock anecdote transferred between figures.",
        "falsifier": "An early source tying the ox specifically to one theorem.",
    },
    {
        "id": "D-03",
        "title": "Was Epicurus taught by Nausiphanes?",
        "doctrine": "Whether Epicurus studied under Nausiphanes and Praxiphanes.",
        "sides": [
            ("PER-TLG0004-001-ENG2:10.1.13", "Apollodorus: pupil of Nausiphanes and Praxiphanes; Epicurus: self-taught"),
        ],
        "status": DOCUMENTED,
        "note": "The Loeb note doubts the Praxiphanes link on chronological grounds; Beghini 2019 argues it is a textual corruption.",
        "falsifier": "A contemporary witness to the teaching relationship.",
    },
    {
        "id": "D-04",
        "title": "Was the earth's sphericity Pythagoras's or Parmenides's idea?",
        "doctrine": "Who first declared the earth spherical.",
        "sides": [
            ("PER-TLG0004-001-ENG2:8.1.48", "Pythagoras (Theophrastus: Parmenides; Zeno: Hesiod)"),
            ("PER-TLG0004-001-ENG2:9.3.21", "Parmenides"),
        ],
        "status": DOCUMENTED,
        "note": "Diogenes records rival authorities within the same text.",
        "falsifier": "An early doxographic source settling the attribution.",
    },
    {
        "id": "D-05",
        "title": "Who began ethical philosophy?",
        "doctrine": "Whether Socrates invented ethics or improved an inquiry begun by Archelaus.",
        "sides": [
            ("PER-TLG0004-001-ENG2:2.4.16", "Archelaus treated ethics first; Socrates improved it"),
            ("PER-TLG0004-001-ENG2:2.5.20", "Socrates first discoursed on the conduct of life"),
            ("PER-TLG0004-001-ENG2:1.prol.18", "ethics started with Socrates"),
        ],
        "status": UNCHECKED,
        "note": "The Archelaus notice reads like a correction of the standard Socratic account.",
        "falsifier": "A source attributing ethical treatises to Archelaus, or to an earlier thinker.",
    },
    {
        "id": "D-06",
        "title": "Who taught Empedocles?",
        "doctrine": "Empedocles's philosophical master.",
        "sides": [
            ("PER-TLG0004-001-ENG2:8.2.54", "Pythagoras (Timaeus)"),
            ("PER-TLG0004-001-ENG2:8.2.55", "Parmenides (Theophrastus)"),
            ("PER-TLG0004-001-ENG2:8.2.56", "Xenophanes (Hermippus)"),
        ],
        "status": UNCHECKED,
        "note": "Three named ancient authorities disagree within one biography.",
        "falsifier": "A source showing that two of the reports derive from one intermediary.",
    },
    {
        "id": "D-07",
        "title": "How did Empedocles die?",
        "doctrine": "Volcano or ordinary death in the Peloponnese.",
        "sides": [
            ("PER-TLG0004-001-ENG2:8.2.69", "Hippobotus: leapt into Etna; a bronze slipper was thrown back"),
            ("PER-TLG0004-001-ENG2:8.2.73", "Fell from a carriage, broke his thigh, died in Megara"),
        ],
        "status": DOCUMENTED,
        "note": "Chitwood 1986 and the Stanford Encyclopedia treat the volcano leap as legend.",
        "falsifier": "An early independent historian reporting the volcano.",
    },
    {
        "id": "D-08",
        "title": "How did Pythagoras die?",
        "doctrine": "Killed at a bean field, or starved at Metapontum.",
        "sides": [
            ("PER-TLG0004-001-ENG2:8.1.39", "Killed by pursuers when he refused to cross a bean field"),
            ("PER-TLG0004-001-ENG2:8.1.40", "Dicaearchus and Heraclides: died of starvation at Metapontum"),
        ],
        "status": DOCUMENTED,
        "note": "Burkert and Riedweg discuss the rival traditions; the bean story may originate with Neanthes.",
        "falsifier": "A source showing the accounts are not independent.",
    },
    {
        "id": "D-09",
        "title": "What shape is the earth? Anaximander, two doxographers",
        "doctrine": "Spherical (Diogenes) or a pillar-like drum (Pseudo-Plutarch).",
        "sides": [
            ("PER-TLG0004-001-ENG2:2.1.1", "Diogenes: spherical, at the centre"),
            ("PER-TLG0094-003-ENG2:3.10", "Pseudo-Plutarch: smooth stone pillar"),
        ],
        "status": ESTABLISHED,
        "note": "Modern treatments regard Diogenes as suspect and the cylindrical earth as Anaximander's actual view.",
        "falsifier": "A source earlier than the Roman doxographers.",
    },
    {
        "id": "D-10",
        "title": "Of what is the soul made? Epicurus, two doxographers",
        "doctrine": "Three components (Diogenes) or four (Pseudo-Plutarch, Aetius, Lucretius).",
        "sides": [
            ("PER-TLG0004-001-ENG2:10.1.63", "Diogenes: fine particles like breath with heat, plus a third"),
            ("PER-TLG0094-003-ENG2:4.2", "Pseudo-Plutarch: fire, air, breath and an unnamed fourth"),
        ],
        "status": ESTABLISHED,
        "note": "The four-part scheme is the standard one in Aetius and Lucretius.",
        "falsifier": "An Epicurean text showing the three-part summary is original.",
    },
    {
        "id": "D-11",
        "title": "Plato's principles: two (God and matter) or three (God, matter, Idea)?",
        "doctrine": "Diogenes gives Plato two universal principles in one place, but says he assumes the Ideas to be principles in another; the Timaeus distinguishes three.",
        "sides": [
            ("PER-TLG0004-001-ENG2:3.1.69", "Diogenes: two principles, God and matter"),
            ("PER-TLG0004-001-ENG2:3.1.77", "Diogenes: the Ideas are causes and principles"),
            ("PER-TLG0059-031-ENG2:50", "Timaeus: that which becomes, that wherein, that wherefrom"),
        ],
        "status": ESTABLISHED,
        "note": "Scholarship treats Diogenes' two-principle scheme as Stoicized/Antiochan Platonism; doxographical modernization of Platonic tenets is discussed in the Stanford Encyclopedia entry on doxography.",
        "falsifier": "A source showing Diogenes' two accounts come from one coherent scheme.",
    },
    {
        "id": "D-12",
        "title": "Does memory prove the Ideas? Diogenes says so; the Phaedo argues differently",
        "doctrine": "Diogenes reports that Plato argued from memory to the existence of Ideas; in the Phaedo the Forms are a premise and recollection proves the soul's pre-existence.",
        "sides": [
            ("PER-TLG0004-001-ENG2:3.1.15", "Diogenes: memory is of something permanent, so Ideas exist"),
            ("PER-TLG0059-004-ENG2:76", "Phaedo: if the Forms exist, the soul existed before birth"),
        ],
        "status": DOCUMENTED,
        "note": "The Loeb notes compare it with Phaedo 96B and mark the fragment (Alcimus fr. 6) as generally condemned as spurious.",
        "falsifier": "A Platonic passage arguing from memory to the Ideas in Diogenes' direction.",
    },
]


def main() -> int:
    passages = {
        f"{record['doc_id']}:{record['section']}": record["text"]
        for record in map(json.loads, PACK.open(encoding="utf-8"))
    }
    for shelf in sorted(SHELVES.glob("*.jsonl")):
        for record in map(json.loads, shelf.open(encoding="utf-8")):
            passages.setdefault(f"{record['doc_id']}:{record['section']}", record["text"])
    output = []
    for lead in LEADS:
        sides = []
        for citation, attribution in lead["sides"]:
            text = passages.get(citation)
            if text is None:
                raise SystemExit(f"{lead['id']}: citation not in archive: {citation}")
            sides.append(
                {"citation": citation, "attribution": attribution, "passage": text[:1200]}
            )
        output.append({**{k: v for k, v in lead.items() if k != "sides"}, "sides": sides})

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(
        json.dumps(
            {
                "note": "Leads from whole-shelf source collation. Each is labelled by its literature status; none is presented as a new discovery.",
                "leads": output,
            },
            indent=2,
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )
    print(f"wrote {OUTPUT}: {len(output)} leads")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
