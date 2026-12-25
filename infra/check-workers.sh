#!/usr/bin/env bash
set -euo pipefail
for target in ${TARGETS:-agent coordinator}; do
  image="enterprise-ai:governance-$target"
  docker build "$@" -f infra/Dockerfile --target "$target" -t "$image" .
  docker run --rm --read-only --network none --cap-drop ALL --security-opt no-new-privileges --entrypoint .venv/bin/python "$image" -B -c '
import importlib.util as util, os, sys, socket
assert os.getuid()==10001 and os.statvfs("/app").f_flag & os.ST_RDONLY
assert {name for _,name in socket.if_nameindex()} <= {"lo"}
for name in ("evaluation","finance","analytics","governance","executive","synthetic"):
    assert util.find_spec("intelligence."+name) is None
assert not os.path.exists("/app/artifacts")
assert not any(k in os.environ for k in ("OPENAI_API_KEY","FINANCE_TOKEN","GOVERNANCE_TOKEN"))
from intelligence.agents.runtime import execute
if sys.argv[1]=="coordinator":
    from intelligence.orchestration.service import Coordinator
else:
    assert util.find_spec("intelligence.orchestration") is None
print(sys.argv[1],os.getuid(),"isolation passed")
' "$target"
done
