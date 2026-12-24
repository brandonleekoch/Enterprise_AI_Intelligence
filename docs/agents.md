# Operational agents · local guide

## Walkthrough

Use Python 3.12, Bash and the locked dependencies from the repository root. Start with new dataset and export paths. The trusted offline publisher verifies operational checksums, selects the development cohort using the syn-1 partition logic and writes a reduced export with a scope receipt. It needs the original manifest. The execution CLI does not.

```bash
uv sync --locked
source .venv/bin/activate
python -m intelligence.synthetic generate data/generated/lab3 --profile smoke
python -m intelligence.synthetic validate data/generated/lab3
scope=data/generated/agent-inputs
python -m intelligence.synthetic.publish data/generated/lab3 "$scope"
ops() { python -m intelligence.agents "$@"; }
ops list
ops tasks "$scope" invoice --limit 3
task=$(ops tasks "$scope" invoice --limit 1)
ops run "$scope" invoice "$task"
for workflow in invoice reconcile support quality compliance report; do
  ops batch "$scope" "$workflow" --limit 2
done
```

Use the printed run UUID with `ops inspect RUN_UUID` or `ops inspect RUN_UUID --export artifacts/example.json`. Supply `--history DIRECTORY` before the command to change the default artifacts/runs location. Use `--emit-records` to print complete JSON Lines instead of compact receipts. Both modes save records. The execution CLI accepts only the reduced development export, including when the original scale is smoke or enterprise.

## Single-run architecture

```mermaid
flowchart LR
  subgraph Offline["Trusted preparation"]
    Data[Operational Parquet] --> Publish[Development publisher]
    Manifest[Manifest] --> Publish
  end
  Publish --> Mount[Read-only scoped inputs]
  subgraph Runner["One workflow per request"]
    Mount --> Host[Task binding]
    Instruction[Versioned instructions] --> Runtime
    Host --> Tools[Allowlisted reads]
    Runtime --> Tools
    Tools --> Checks[Business calculations]
    Tools --> Evidence[Source digests]
    Checks --> Signals[Minimized facts and choices]
    Signals --> Provider[Structured provider]
    Provider --> Validation[Validate recommendation]
    Checks --> Result[Build result]
    Validation --> Result
    Result --> History[Run artifact]
    Evidence --> History
    Runtime --> History
  end
```

No agent invokes another. A bounded batch executes one workflow sequentially. There is no evaluator or production approval service. A recommendation never executes a business action.

## Agent responsibilities

Each workflow is independently selected through the CLI. All agents use synthetic OPS-1 and read-only [tools](../intelligence/tools/README.md). The model prioritizes an evidence-backed next step and focus. The host owns the calculations, facts and concise summaries. Mock mode selects the first allowed options.

|Agent|Deterministic work and escalation|Limits|
|---|---|---|
|invoice|Check order and vendor identity, repeated invoice numbers, combined quantities, unit prices, extended totals and terms. Report signed observed-minus-expected cents and review mismatches.|Assumes the syn-1 two-bill bundle. Incomplete bundles need evidence. Price and total deltas must not be added as independent losses.|
|reconcile|Link journal, payment and invoice keys. Check reused bank references and per-invoice net payments including signed adjustments. Flag amount differences. Request missing legs.|Partial payments with unique references are valid. Missing evidence establishes no loss. No disbursement authority.|
|support|Route offline symptoms to urgent availability and charge symptoms to standard billing. Check four-hour and 48-hour response limits, prior intake references and conflicting text. Escalate outages.|Unknown symptoms use the outer SLA. Controlled vocabulary and conflict template only. No open-ended support conversation.|
|quality|Diagnose missing, mistyped, invalid or inconsistent ticket fields, recurrence and unresolved customer links. Prioritize remediation.|Applies to intake data only. Other tools reject malformed types at the boundary.|
|compliance|Check manager signoff from 250,000 cents, receipt availability and register conflicts. Cite policy and transaction. Abstain on conflict.|Fictional OPS-1 only. No legal assessment, approval or rejection.|
|report|Compute prior manual workload, completions, handling minutes, errors, fixes, rates, on-time count and last versus first handling time. Request incomplete history.|Two historical runs per generated case. A descriptive comparison cannot establish a population trend. No AI impact estimates.|

## Providers and limits

Default mock is ops-sim-v1. It performs no inference or network access. Its word counts and zero provider latency and cost are simulated. Fault sequences are available to Python tests. The original echo demo remains unchanged.

Real adapters require both an explicit model and `--live`. Do not run these examples without authorization. Supply a supported installed model for Ollama or a structured-output-capable Chat Completions model for OpenAI. OpenAI reads OPENAI_API_KEY from the process environment only. Use a secret manager and never place the key in CLI arguments, files or logs. No automatic model downloads.

```bash
ops run "$scope" invoice "$task" --provider ollama --model "$LOCAL_MODEL" --live --requests 1
ops run "$scope" invoice "$task" --provider openai --model "$REMOTE_MODEL" --live --requests 1
```

- Ollama uses loopback port 11434 and /api/chat with a JSON Schema format. OpenAI uses HTTPS at api.openai.com/v1/chat/completions with strict JSON Schema. No caller URLs, redirects or environment proxies. Only the remote adapter sends authorization. Models must return their identifier, token counts and a conforming recommendation.
- The host sends operative instructions, computed metrics, issue codes, severities, relevant cent deltas and uncertainty. Ticket bodies, record keys, task UUIDs and fixture references are excluded. A remote request still transmits synthetic business information.
- The request cap defaults to 12 per invocation (1–1,000), including retries. Batch size defaults to five (1–500). Set the cap high enough for retries. Exhausting it stops further tasks. Timeout defaults to 15 seconds (positive, at most 120) per HTTP operation, with an elapsed-time check while reading and a 64 KiB response limit. This is not a process-wide hard deadline.
- Retry up to one additional time by default (0–3) on timeout, rate limit or unavailability. Real retries use short exponential backoff. Auth, invalid request and invalid output stop immediately. There is no automatic switch to mock.
- Optional integer `--input-rate` and `--output-rate` are USD per million tokens. Supply both. Without prices, cost_basis is unknown and the required v1 numeric cost field uses zero as a placeholder. Usage reflects the final successful response. Failed calls may have consumed unreported tokens. No billing reconciliation is performed.

## Instructions, structured results and history

Each [JSON instruction](../intelligence/agents/instructions) specifies workflow, role, tools, rules, required evidence, uncertainty, escalation, prohibited actions and model output. Bump its version on any behavioral change and the agent version for implementation changes. Keep tool names synchronized with the registry. The runtime checks these bindings and records the exact instruction bytes via SHA-256. No labels or generator shortcuts belong in instructions.

The model response is limited to action and focus strings in task-specific enumerations. Unexpected fields, unsupported choices or uncalibrated confidence claims are rejected. The host constructs Result with task, identity, policy, summary, metrics, recommendation, findings and source references. Findings carry observed and expected values, severity, action and optional exact-cent delta. A source must resolve within the execution's evidence records. A hash is over sorted compact JSON of projected fields with timestamps represented as strings.

A successful execution may return clear, confirmed, insufficient or conflicting. Confirmed describes an operational finding under the policy. It conveys no independent verification. Escalation is a separate Boolean, including urgent clear tickets. Missing and conflicting evidence defer a conclusion. Execution failures have a classified error and no result. Invalid CLI scope or task requests fail before dispatch.

Each agent-run-1 file wraps the unchanged Execution with workflow, UTC start and finish, stage, instruction version and digest, source manifest and scope digests, requested model, mode, cost basis, provider latency, attempts, retry count, provider errors and output digest. Execution includes the returned model, tool calls, argument digests, evidence, usage, result or error. Modes distinguish simulated, HTTP fixture and live adapter selection. A failed live selection does not imply inference occurred. End-to-end measured milliseconds include task binding, tool work, provider handling and result construction, excluding initial dataset loading and history I/O.

UUID filenames are created exclusively. Inspection checks identity, linked evidence, result shape and output digest. Records are local and editable by the owner. No tamper resistance, encryption or retention automation is implied. Keep exports private, avoid shared history paths and delete research artifacts after use.
