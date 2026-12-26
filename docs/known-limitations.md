# Limits and owner decisions

- Synthetic data, common templates and disclosed seeds limit generalization. Three ranked rounds per partition select related cases. These are purposefully small samples. Repeated measurements of the same tasks are paired. No inference about real customers, incident rates or model quality follows.
- Operational, workflow and executive inference is simulated. Provider fixtures exercise contracts and failure modes. No live model cost, latency or semantic correctness has been measured. Hash embeddings have collisions and the enterprise index adds substantial latency.
- The reviewer runs separately from the worker but shares the local principal. Architectural separation and data flow are verified for trusted code. Hostile-code isolation, tenant security and permanent audit storage require separate infrastructure.
- The public replay retains the original failure. The v1.1 candidate has no deployment authorization. Human reviews in benchmark execution are simulated. Actual integrations require owner-approved adapters, permissions and reconciliation.
- The 28-day chart is illustrative. The recorded histories do not support longitudinal claims. All financial outputs depend on assumptions. Successful completion does not guarantee productivity.
- Local Chromium mobile emulation does not cover physical devices, Safari, Firefox, assistive technologies or formal accessibility conformance. One instance has no high availability. Free hosting can sleep. The [external smoke test](validation-12.md#public-deployment) was a point-in-time check. Monitor TLS, availability, host logging and provider quotas after deployment.
- Checksums detect drift against a trusted release. They are not signatures. Base image tags and GitHub action tags can change. Consider digest pinning and image provenance before wider distribution.

## License review

The repository already contained the [MIT license](../LICENSE) at the reviewed base. No license was selected, changed or republished separately. The owner can retain the existing terms or obtain legal review of a prospective alternative such as Apache-2.0 or proprietary distribution, subject to contributor rights and prior grants.

The [browser notices](../frontend/public/third-party.txt) ship at /third-party.txt. They include Inter under OFL 1.1, React, React DOM and Scheduler under MIT, D3 modules under ISC and Lucide's bundled notices. Preserve the full texts with redistributed assets.

Python environment metadata includes MIT, BSD, Apache, PSF and MPL terms including certifi. Some packages lack a normalized license field. Keep upstream licenses in installed distributions and review bundled native code and base OS notices before distributing images. Check file-level source obligations if modifying MPL components. This inventory is informational and does not provide legal clearance.
