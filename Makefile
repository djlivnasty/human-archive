# The Human Archive pipeline. Order matters: packs feed topics, topics feed
# LOC-R, and every corpus change invalidates benchmark results.

.PHONY: corpus topics locr validate matrix ladder report web test city all

corpus:
	python3 scripts/build_corpus.py pack
	python3 scripts/build_corpus.py counterfactual
	python3 scripts/build_corpus.py verify

topics:
	python3 scripts/build_topic_slice.py

discoveries:
	python3 scripts/build_discoveries.py

dossier:
	python3 scripts/export_dossier.py --id Q-0001 --out research/dossiers/Q-0001.md

locr: topics
	python3 scripts/build_locr_packs.py
	python3 scripts/build_locr_choice.py

validate:
	python3 scripts/validate_queries.py benchmarks/queries/seed.jsonl --packs 3500k --check-facts
	python3 scripts/validate_queries.py benchmarks/queries/ladder.jsonl

matrix:
	python3 scripts/run_benchmarks.py --pack 3500k --arms zero,base,cf,rag \
		--samples 5 --reasoning-effort low \
		--out benchmarks/results/matrix-3500k-r4.jsonl

ladder:
	python3 scripts/run_benchmarks.py --queries benchmarks/queries/ladder.jsonl \
		--ladder --arms base --samples 3 --reasoning-effort low \
		--out benchmarks/results/ladder-r4.jsonl

report:
	python3 scripts/report_benchmarks.py benchmarks/results/*-r4.jsonl \
		--out benchmarks/results/REPORT.md

web:
	python3 scripts/prepare_web_data.py

# THE CITY THAT FORGOT PLATO: two whole-archive Savant runs, an audit, the
# long-context vs retrieval comparison, and the recorded case for /city.
city:
	python3 research/plato/city/run_case.py all
	python3 research/plato/city/run_comparison.py
	python3 research/plato/city/export_web.py

test:
	python3 scripts/test_build_corpus.py
	python3 scripts/test_benchmarks.py
	python3 scripts/test_gate.py

all: corpus topics locr validate test
