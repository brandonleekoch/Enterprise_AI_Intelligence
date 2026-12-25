# Milestone 11 validation

## Checks performed

|Check|Local outcome|
|---|---|
|Locked Python validation via bash infra/check.sh|210 tests passed in 78.55 seconds, including 11 new API tests|
|Ruff lint, format and strict mypy|Passed, 102 typed source files|
|Tracked secret scan and pip-audit|Passed, no known dependency vulnerabilities reported|
|npm ci, lint, strict TypeScript and Vite production build|Passed with Node 24.22.3 and npm 11.19.1|
|npm audit|Zero known vulnerabilities reported|
|Playwright on local Chromium|4 tests passed in 19.0 seconds in the final screenshot run|
|Docker API|Image built during development. The local VFS driver exhausted storage at startup. Final container execution remains unverified|

Run the following after [setup](demo-mode.md). Chromium defaults to /usr/bin/chromium. Set CHROMIUM to an installed Chromium executable elsewhere. Stop stale development servers before a new run. Playwright can start both services.

```bash
bash infra/check.sh
cd frontend
npm ci
npm run lint
npm run build
npm audit
CAPTURE=1 npm test
```

The existing GitHub workflow runs the Python checks. Frontend and browser evidence above comes from local testing. Vite reported client directive warnings from the icon package during bundling. The app is entirely client-rendered. Browser validation used Vite's development proxy, with a separate production build check.

## Evidence and limitations

All eight sections were captured at 1440 × 1024 and 390 × 844 with full-page capture. See the [gallery](dashboard.md). Visual review led to revised mobile node placement. Bounding-box tests checked six keyboard controls at 320, 390, 768, 1024, 1184, 1280 and 1340 pixels. The suite exercised reduced motion, theme switching, keyboard selection, workflow dependencies, search, filtering, empty cohorts, zero volume without payback, JSON download, a multi-turn question, reset and privilege rejection. These checks do not establish accessibility certification or compatibility with all browsers.

The snapshot replays [the measured development cohorts](validation-07.md). The health capture includes 156 executions and 150 reviewed events, including activity outside the four samples. A single known critical finding holds the compliance role. The 28-day monitoring series is illustrative. Model inference was simulated throughout. The default scenario reproduces the 62.85% illustrative loaded ROI and month 13 payback. The final dashboard is local only.

The original proxy rewrote Host and caused same-origin POST rejection. Preserving Host fixed it. Initial scanning flagged private report hash strings. Public configuration aliases and release-derived evidence IDs now replace them without scanner exceptions. Tests cover invalid provider, role, file path, oversized and foreign-origin requests, stale and altered releases, rate limits, denied questions and consistency with direct finance calculations. Docker staging files were restored and compared to their private temporary copies after the disk failure.
