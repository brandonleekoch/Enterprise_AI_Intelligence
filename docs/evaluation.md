# Independent evaluation

## Design

A trusted publisher derives one sealed operational export from a frozen syn-1 manifest. A separate worker executes only selected tasks. The reviewer joins completed artifacts to independent adjudication by partition, task and policy. It reconstructs permitted source projections and verifies evidence, quantities, financial amounts and workflow dependencies. The reviewer owns scorecards and never sends labels, scores or adjudicator credentials to a worker. Operational success alone cannot establish correctness.

```mermaid
flowchart LR
  A[Trusted syn-1 publisher] --> S[Single partition export]
  S --> W[Agent or graph worker]
  K[Read-only kb-1] --> W
  W --> R[Run and workflow snapshots]
  R --> E[Independent deterministic checks]
  S --> E
  K --> E
  L[Private OPS-1 labels] --> E
  E --> D[(Reviewer SQLite history)]
  R --> J[Optional blinded qualitative judge]
  J --> D
  H[Human adjudicator] --> D
  D --> T[JSON and CSV reports]
```

## Run an assessment

Use Python 3.12 with `uv sync --locked` and `source .venv/bin/activate`. From the repository root, use a fresh synthetic lab and a fresh knowledge folder. The default history is artifacts/reviewer. Supply a different private directory with --store before the subcommand.

```bash
lab=data/generated/review6
python -m intelligence.synthetic generate "$lab" --profile smoke --seed 42
python -m intelligence.synthetic validate "$lab"
python -m intelligence.retrieval --folder artifacts/ref6 generate
python -m intelligence.retrieval --folder artifacts/ref6 --index artifacts/ref6.sqlite index
python -m intelligence.evaluation benchmark "$lab" > artifacts/base.json
python -m intelligence.evaluation benchmark "$lab" --index artifacts/ref6.sqlite > artifacts/rag.json
python -m intelligence.evaluation benchmark "$lab" --index artifacts/ref6.sqlite --coordinated --simulate-review > artifacts/graph.json
base=$(python -c 'import json; print(json.load(open("artifacts/base.json"))["id"])')
rag=$(python -c 'import json; print(json.load(open("artifacts/rag.json"))["id"])')
graph=$(python -c 'import json; print(json.load(open("artifacts/graph.json"))["id"])')
python -m intelligence.evaluation compare "$base" "$rag"
python -m intelligence.evaluation compare "$rag" "$graph"
python -m intelligence.evaluation report "$graph" --text
python -m intelligence.evaluation report "$graph" --csv artifacts/graph.csv > artifacts/graph-report.json
python -m intelligence.evaluation history
```

The runner uses one ranked task per available capability per round, up to 20 rounds. It orders real tasks by eligible sibling count, case and task ID within each capability. Each round starts a new worker with a ten-minute outer timeout. These are matched, purposive samples. Ranking never uses expected results. Eligible counts cover the selected partition. Attempted counts cover recorded executions. Compare restricts to the intersection of task IDs with the same manifest, partition and rubric. Inspect same_configuration and same_mock_provider. Report workflow totals separately to avoid counting children twice.

Omit --simulate-review to retain real pauses. Only coordinated mock trials can simulate read-only continuation. The decision reviewer is simulated-test-only. This provides no human validation. For an actual interruption, use the [review procedure](orchestration.md) on the trial scope and output directory with the original index. Save the final inspect JSON separately. An earlier report remains a historical snapshot.

For an existing execution use the complete agent-run-1 JSON, or the entire coordinator inspect JSON and corresponding history directory. The agent CLI batch summary and the workflow summary-only export omit required provenance. Supply the exact syn-1 root and original knowledge snapshot if applicable.

```bash
agent=$(find "artifacts/reviewer/$base/output-1" -name '*.json' -print -quit)
python -m intelligence.evaluation agent "$lab" "$agent" > artifacts/assessment.json
card=$(python -c 'import json; print(json.load(open("artifacts/assessment.json"))["evaluation_id"])')
python -m intelligence.evaluation scorecard "$card"
out="artifacts/reviewer/$graph/output-1"
python -m intelligence.evaluation workflow "$lab" "$out/snapshot.json" "$out" --index artifacts/ref6.sqlite
```

Use --partition development by default. The other syn-1 partitions validation, held_out and adversarial require --independent-validation. Reserve held_out for a frozen, separately authorized validation pass. Never use individual held-out failures for tuning. Standard agent and coordinator commands still accept only development. The benchmark worker explicitly binds a single matching cohort and rejects a mixed or mislabeled export.

## Execution choices

Mock is the credential-free deterministic baseline. Use --index for knowledge and --coordinated for the actual LangGraph path. Benchmarking a live standalone agent requires --provider ollama or openai, --model with the exact identifier and --live. Only use approved synthetic data and an authorized endpoint. The OpenAI worker requires a separate EAI_WORKER_OPENAI_API_KEY. The graph's default zero cost budget denies unpriced calls. For priced live coordination, use the existing workflow CLI with explicit budgets and evaluate the resulting snapshot offline. No live service is required by tests.

For OS isolation build the coordinator as in [security](security.md) and add --container to a mock benchmark on Linux. Docker receives one read-only scope, an optional read-only index, a fresh writable result directory and the minimal JSON job on stdin. No private root or database is mounted. Both individual and graph benchmark paths use the coordinator image. Ordinary local subprocesses share the developer's OS identity.

## Optional qualitative review

```bash
python -m intelligence.evaluation judge "$card" "$agent" > artifacts/opinion.json
opinion=$(python -c 'import json; print(json.load(open("artifacts/opinion.json"))["id"])')
python -m intelligence.evaluation opinion "$opinion"
```

The default simulated opinion returns neutral fixture values. A human can independently read the run and record their own assessment with `adjudicate OPINION_ID REVIEWER REASON RATINGS_JSON`. Supply clarity, consistency and relevance as integers from 1 through 5, plus support as supported, unsupported or uncertain. The new opinion links the prior record and flags any rating disagreement. Reviewer names are local declarations.

A separately authorized judge may use the same explicit provider, model and live flags. OpenAI judging reads OPENAI_API_KEY only in the reviewer process. The provider sees bounded, untrusted summary, action and claims, with no label, producer identity or execution tools. Chunk references may occur within claims. Only validated ordinal ratings are accepted. Instruction injection can still bias subjective ratings. These records cannot modify a deterministic assessment or a critical gate. A human opinion and a workflow continuation are separate actions.

## Reproducibility and failure handling

The reviewer recomputes the operational export before assessing an existing run. Keep the original generator, lockfile, manifest and artifacts. A change in Parquet serialization may prevent exact scope matching. The evaluator reads selected labels through the private partition join. It does not call agent decision functions or use the anomaly ledger. Operational source projections and the retrieval backend are shared infrastructure, so correlated errors remain possible. Existing v1 Evaluation records remain supported. Card adds nullable dimensions, detailed checks, statuses and workflow links.

Each benchmark has a UUID and stores its selected tasks, configurations, digests, linked cards and aggregate measurements. SQLite inserts artifacts and audit events together. Reprocessing the same validated artifact with the same checks, evidence, inputs and rubric returns the stored evaluation and timestamp. A changed rubric or snapshot preserves older cards. Fresh executions have new identities and timings. Unreadable JSON, invalid contracts, corrupt ledgers or checksum failures stop intake. A crashed worker may leave an output folder without a finalized benchmark. Inspect it before any paid retry.

See the [rubric and denominators](evaluation-rubrics.md), [measured example](validation-06.md) and [decision](adr/007-review.md).
