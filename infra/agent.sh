#!/usr/bin/env bash
# Run after building the agent target. Only a scoped export is mounted.
set -euo pipefail
scope=$(realpath "${1:?supply a development export}")
shift
test -f "$scope/scope.json"
uid_number=$(id -u)
if [[ $uid_number == 0 ]]; then uid_number=10001; fi
mounts=()
options=()
if [[ -n "${EAI_KNOWLEDGE_INDEX:-}" ]]; then
    kb=$(realpath "$EAI_KNOWLEDGE_INDEX")
    [[ -f "$kb" && "$kb" != *,* ]]
    mounts=(--mount "type=bind,source=$kb,target=/kb.sqlite,readonly")
    options=(--knowledge /kb.sqlite)
fi
docker run "${mounts[@]}" --user "$uid_number" --rm --read-only --network none --cap-drop ALL \
  --security-opt=no-new-privileges --pids-limit 128 --memory 1g \
  --mount "type=bind,source=$scope,target=/scope,readonly" \
  --tmpfs /tmp:rw,noexec,nosuid,size=32m \
  --tmpfs /runs:rw,noexec,nosuid,uid=$uid_number,gid=10001,size=32m \
  enterprise-ai:agent --history /runs "${options[@]}" batch /scope "$@" --emit-records
