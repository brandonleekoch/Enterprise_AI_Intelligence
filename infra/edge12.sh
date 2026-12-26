#!/usr/bin/env bash
# Simulate the host/origin contract behind the TLS edge with no external network.
set -euo pipefail
name=$(docker run -d --network none --read-only --cap-drop ALL --security-opt no-new-privileges -e RENDER_EXTERNAL_HOSTNAME=demo.invalid nexus-demo:12)
trap 'docker stop -t 18 "$name" >/dev/null; docker rm "$name" >/dev/null' EXIT
docker exec -i "$name" .venv/bin/python - <<'PY'
import http.client
import time

def probe(path, host="demo.invalid", origin="https://demo.invalid", body=None):
    connection = http.client.HTTPConnection("127.0.0.1", 8000, timeout=12)
    headers = {"Host": host, "Origin": origin, "Content-Type": "application/json", "Accept-Encoding": "gzip"}
    connection.request("GET" if body is None else "POST", path, body, headers)
    response = connection.getresponse()
    raw = response.read()
    connection.close()
    return response, len(raw)

for attempt in range(30):
    try:
        ready, _ = probe("/ready")
        assert ready.status == 200
        break
    except ConnectionRefusedError:
        time.sleep(1)
else:
    raise RuntimeError("startup timeout")
assert probe("/", host="other.invalid")[0].status == 400
assert probe("/api/v1/scenarios", origin="http://demo.invalid", body="{}")[0].status == 403
assert probe("/")[0].getheader("Strict-Transport-Security")
assert probe("/third-party.txt")[0].status == 200
for path, body in [("/api/v1/overview", None), ("/api/v1/scenarios", "{}")]:
    times = []
    for i in range(11):
        start = time.perf_counter()
        response, size = probe(path, body=body)
        times.append((time.perf_counter()-start)*1000)
        assert response.status == 200 and response.getheader("Content-Encoding") == "gzip"
    print(path, size, "compressed bytes, first ms", times[0], "warm mean ms", sum(times[1:])/10)
PY
