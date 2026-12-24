# Synthetic OPS-1 lab

[Runbook and methodology](../../docs/synthetic.md) · [Data dictionary](../../docs/dictionary.md) · [Policy and benchmarks](../../docs/benchmarks.md)

The generator and CLI are trusted offline tools. The downstream entry point is `operational(folder)` in storage.py. Mount only a scoped operational export for downstream use. Never provide execution agents with this build environment.
