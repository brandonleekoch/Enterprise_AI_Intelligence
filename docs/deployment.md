# Operating the synthetic demonstration

## Reproduce locally

From the repository root with Docker BuildKit, Node 24 and npm 11 installed, run

```bash
npm --prefix frontend ci
(cd frontend && npx playwright install --with-deps chromium)
docker build -f infra/Dockerfile --target api -t nexus-demo:12 .
bash infra/smoke12.sh
docker run --rm --read-only --cap-drop ALL --security-opt no-new-privileges --memory 512m --cpus 1 --pids-limit 96 -p 127.0.0.1:8000:8000 nexus-demo:12
```

Use [localhost](http://127.0.0.1:8000/) and stop with Ctrl+C. Smoke tests use port 8120 and stop their own container. Set CHROMIUM to an installed executable if needed. Behind a trusted corporate TLS interceptor add `--secret id=ca,src=/etc/ssl/certs/ca-certificates.crt` to the build. Never disable verification. Allow several GB for Docker build layers, especially with VFS. Check disk space before starting. The release stage assembles files in scratch to avoid copying a full runtime per source directory.

## Render after owner approval and merge

1. Record the reviewed main commit and verify both GitHub Actions jobs on that revision. Sign into Render and authorize the GitHub app for this repository only. Keep repository visibility unchanged.
2. Choose New → Blueprint, select the repository and main, then review [render.yaml](../render.yaml). Choose a unique service name if required. Confirm a single free Docker web service, no database, disk, environment group or paid option. Stop if free hosting is unavailable or terms introduce charges.
3. Use the repository root, Dockerfile path infra/Dockerfile and its default final stage and CMD. No build or start override. Port 8000, health path /ready, manual deployments, EAI_LOG_LEVEL=WARNING. Render supplies RENDER_EXTERNAL_HOSTNAME. Verify it matches the exact service hostname. No custom domain, model keys, credentials, persistent mounts or provider configuration.
4. Apply only after approval. Verify TLS, HTTP redirection and the external hostname. Check health and readiness. From a separate client use the commands below with the assigned URL. Keep it out of the README until verified.

```bash
export DEMO_URL=https://REPLACE-WITH-APPROVED-HOST
curl -fsS "$DEMO_URL/health"
curl -fsS "$DEMO_URL/ready"
curl -fsSI "$DEMO_URL/"
npm --prefix frontend test
```

Run the [leadership walkthrough](demo-walkthrough.md) and confirm the negative tests and exports. Verify host logs exclude request bodies and private data. Record release digest, external results, timestamp, revision and actual account cost before announcing availability.

## Resources, rollback and upkeep

Budget one small instance with 512 MiB RAM and one CPU target. Free-plan estimate is USD 0 within current account allowances, subject to provider availability, idle spin-down, build and bandwidth quotas. No paid inference. Check actual limits, forced HTTPS and edge timeouts with the owner. Hosting may provide different filesystem and CPU controls from local Docker.

Keep automatic deployment disabled. For regression suspend public access, select the last verified deployment in Render Events and roll back, or manually deploy its reviewed commit. If none exists keep suspended. Restore code, snapshot and digest together. Repeat probes and smoke tests. For suspected disclosure preserve redacted evidence and follow [incident handling](incident-management.md).

Monthly and after advisories, review lockfiles, base images, browser versions and third-party notices. Rebuild and rerun CI. Review every snapshot change for disclosure before replacing the pinned pair. Monitor readiness, latency, 429s and memory. Roll back unexpected changes. No public write or restore operation exists.
