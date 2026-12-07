#!/usr/bin/env bash
# Run the fine-tuned scorer (scorer-lora@v1) on the host GPU and point the cluster's `llm-local` at it.
# For the live demo laptop (RTX 4050 6 GB, 16 GB RAM). Needs: NVIDIA driver + nvidia-container-toolkit, docker, kind cluster up.
# usage: scripts/gpu_llm_up.sh [path/to/scorer-lora-v1.gguf]   (downloads the release GGUF when omitted)
set -euo pipefail
cd "$(dirname "$0")/.."
source scripts/lib/kube_guard.sh
use_project_cluster

nvidia-smi -L >/dev/null 2>&1 || { echo "no NVIDIA GPU/driver found (nvidia-smi failed); the CPU llm-local keeps working" >&2; exit 2; }
docker run --rm --gpus all --entrypoint nvidia-smi ghcr.io/ggml-org/llama.cpp:server-cuda -L >/dev/null 2>&1 \
  || { echo "docker cannot see the GPU: install nvidia-container-toolkit" >&2; exit 2; }

gguf="${1:-}"
if [ -z "$gguf" ]; then
  mkdir -p models
  gh release download scorer-lora-v1-provisional -R IfBilal/idea-validator --pattern '*.gguf' --dir models --skip-existing
  gguf="$(ls models/*.gguf | head -1)"
fi
[ -f "$gguf" ] || { echo "no such file: $gguf" >&2; exit 2; }

# same 4096 tokens per slot as the CPU deployment (24576 / 6); 4 slots because the GPU decodes one at a time anyway
docker rm -f iv-llm-gpu >/dev/null 2>&1 || true
docker run -d --name iv-llm-gpu --gpus all --restart unless-stopped -p 8081:8081 \
  -v "$(cd "$(dirname "$gguf")" && pwd)":/models:ro ghcr.io/ggml-org/llama.cpp:server-cuda \
  -m "/models/$(basename "$gguf")" -ngl 99 -c 16384 -np 4 --host 0.0.0.0 --port 8081 --no-webui >/dev/null
for _ in $(seq 60); do curl -fsS http://127.0.0.1:8081/health >/dev/null 2>&1 && break; sleep 2; done
curl -fsS http://127.0.0.1:8081/health >/dev/null || { docker logs iv-llm-gpu | tail -20; exit 1; }

docker pull -q alpine/socat:1.8.0.0 >/dev/null
docker tag alpine/socat:1.8.0.0 localhost:5001/socat:1.8.0.0 && docker push -q localhost:5001/socat:1.8.0.0 >/dev/null
gateway="$(docker network inspect kind -f '{{range .IPAM.Config}}{{.Gateway}} {{end}}' | tr ' ' '\n' | grep -m1 '\.')"
# only the pod and its network policy change; every other deployed image/tag is left alone
kubectl -n idea-validator patch statefulset llm-local --type strategic -p '{"spec":{"template":{"spec":{"containers":[{"name":"llm-local",
  "image":"localhost:5001/socat:1.8.0.0","command":["sh","-c"],
  "args":["exec socat TCP-LISTEN:8080,fork,reuseaddr TCP:'"$gateway"':8081"],
  "resources":{"requests":{"cpu":"50m","memory":"16Mi"},"limits":{"cpu":"500m","memory":"64Mi"}}}]}}}}' >/dev/null
kubectl -n idea-validator patch networkpolicy np-llm-local --type json -p \
  '[{"op":"replace","path":"/spec/egress","value":[{"to":[{"ipBlock":{"cidr":"172.18.0.0/16"}}],"ports":[{"protocol":"TCP","port":8081}]}]}]' >/dev/null
kubectl -n idea-validator rollout status statefulset/llm-local --timeout=180s
echo "scorer now runs on the GPU via $gateway:8081; undo: kubectl apply -f k8s/base/data/llm-local.yaml -f k8s/base/netpol/services.yaml && docker rm -f iv-llm-gpu"
