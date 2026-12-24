#!/usr/bin/env bash
# Use only trusted syn-1 development exports. Keep private state in a dedicated volume.
set -euo pipefail
scope=$(realpath "${1:?supply a published development directory}")
history=$(realpath -m "${2:?supply a dedicated workflow directory}")
shift 2
test -f "$scope/scope.json"
[[ "$history/" != "$scope/"* && "$scope/" != "$history/"* ]]
[[ "$scope$history" != *,* ]]
mkdir -p -m 700 "$history"
if [[ ! -f "$history/.workflow-history" ]]; then
    test -z "$(ls -A "$history")"
    touch "$history/.workflow-history"
fi
user_id=$(id -u)
if [[ "$user_id" == 0 ]]; then user_id=10001; fi
mounts=()
options=()
if [[ -n "${EAI_KNOWLEDGE_INDEX:-}" ]]; then
    kb=$(realpath "$EAI_KNOWLEDGE_INDEX")
    [[ -f "$kb" && "$kb" != *,* ]]
    mounts=(--mount "type=bind,source=$kb,target=/kb.sqlite,readonly")
    options=(--knowledge /kb.sqlite)
fi
docker run "${mounts[@]}" --rm --user "$user_id" --read-only --network none --cap-drop ALL \
  --pids-limit 128 --memory 1g --security-opt=no-new-privileges \
  --mount "type=bind,source=$scope,target=/scope,readonly" \
  --mount "type=bind,source=$history,target=/runs" \
  --tmpfs /tmp:rw,noexec,nosuid,size=64m \
  enterprise-ai:coordinator --history /runs "${options[@]}" --scope /scope "$@"
