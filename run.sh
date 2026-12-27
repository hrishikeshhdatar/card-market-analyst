#!/bin/sh
# Rebuild everything from the raw RBI pages. One to three minutes.
set -e; cd "$(dirname "$0")"; mkdir -p out
python3 src/build_db.py raw out/cards.duckdb
python3 src/impact.py out/cards.duckdb out/impact.json
python3 src/robust.py out/cards.duckdb out/impact.json out/robust.json
python3 src/evaluate.py out/cards.duckdb out/eval.json
python3 src/calibrate.py out/cards.duckdb out/calib.json
python3 src/monthly.py out/cards.duckdb site/runs.json
python3 src/scorecard.py out/cards.duckdb
python3 src/ai_cases.py out/cards.duckdb site/cases.json > /dev/null
python3 src/page_data.py
python3 src/make_memo.py
python3 src/verify.py
