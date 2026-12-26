#!/usr/bin/env bash
# Private reviewer only. Never reuse an output directory.
set -euo pipefail
source .venv/bin/activate
out=artifacts/final12
mkdir -p artifacts
mkdir "$out"
git rev-parse HEAD > "$out/revision"
git diff --exit-code HEAD -- intelligence uv.lock
time python -m intelligence.synthetic generate "$out/lab" --profile enterprise --seed 42
time python -m intelligence.synthetic validate "$out/lab"
time python -m intelligence.retrieval --folder "$out/books" generate --profile enterprise
time python -m intelligence.retrieval --folder "$out/books" --index "$out/kb.sqlite" index
time python -m intelligence.evaluation.retrieval_benchmark "$out/kb.sqlite" --k 3 > "$out/search.json"
for split in development validation adversarial held_out; do
  for mode in single graph; do
    args=()
    if [[ $mode == graph ]]; then args=(--coordinated --simulate-review); fi
    echo "$split $mode"
    time python -m intelligence.evaluation --store "$out/history" benchmark "$out/lab" --partition "$split" --independent-validation --rounds 3 --index "$out/kb.sqlite" "${args[@]}" > "$out/$split-$mode.json"
  done
done
