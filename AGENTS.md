# Development standards

- Inspect the branch, user changes, README and relevant decisions before editing. Work on a dedicated branch for the approved milestone only. Never merge without approval.
- Use Python 3.12 from the repository root, annotated APIs, uv add for dependencies and commit uv.lock. Keep adapters behind narrow contracts. Document consequential changes in docs/adr.
- Use synthetic inputs and deterministic mocks. Never require paid services in CI. Keep credentials, prompts and payloads out of logs. Default to read-only and require human authorization for side effects.
- Keep agents independent of evaluation. Never infer correctness from execution status or model assertions. Version wire changes and test rejection paths and evidence links.
- Stage intended files, review the diff and run bash infra/check.sh. Validate workflow edits with actionlint. Check Docker after runtime changes. Document actual results, limitations and deferred work.
