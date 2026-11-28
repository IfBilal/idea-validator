#!/usr/bin/env bash
# Copy a GGUF into the llm-local pod's volume (the pod has no internet). The pod waits for /models/model.gguf.
# usage: scripts/load_local_model.sh /path/to/model.gguf
set -euo pipefail
cd "$(dirname "$0")/.."
source scripts/lib/kube_guard.sh
use_project_cluster
gguf="${1:?usage: load_local_model.sh model.gguf}"
[ -f "$gguf" ] || { echo "no such file: $gguf" >&2; exit 2; }
kubectl -n idea-validator wait --for=condition=Ready=false pod/llm-local-0 --timeout=300s 2>/dev/null || true
kubectl -n idea-validator exec llm-local-0 -- true  # container must be running (it waits for the file)
kubectl -n idea-validator cp "$gguf" llm-local-0:/models/model.gguf.part
kubectl -n idea-validator exec llm-local-0 -- mv /models/model.gguf.part /models/model.gguf
echo "loaded $(basename "$gguf"); waiting for /health"
kubectl -n idea-validator wait --for=condition=Ready pod/llm-local-0 --timeout=600s
