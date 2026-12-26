#!/usr/bin/env bash
set -euo pipefail
name=$(docker run -d --read-only --cap-drop ALL --security-opt no-new-privileges --memory 512m --cpus 1 --pids-limit 96 -p 127.0.0.1:8120:8000 nexus-demo:12)
trap 'docker stop -t 18 "$name" >/dev/null; docker logs "$name"; docker rm "$name" >/dev/null' EXIT
export DEMO_URL=http://127.0.0.1:8120
curl --retry 12 --retry-delay 1 --retry-all-errors -fsS "$DEMO_URL/ready"
curl -fsS "$DEMO_URL/health"
curl -fsS "$DEMO_URL/" | grep -q /assets/
docker exec "$name" .venv/bin/python -c 'from pathlib import Path
import os
assert os.getuid()==10001 and not os.access("/app",os.W_OK)
assert not any(Path(p).exists() for p in ("artifacts","intelligence/evaluation","intelligence/synthetic"))
assert not list(Path("/app").rglob("*.sqlite"))'
npm --prefix frontend test
docker exec "$name" grep -E "VmRSS|VmHWM" /proc/1/status
