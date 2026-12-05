#!/bin/bash
export KUBECONFIG=/tmp/kc-iv
cd ~/Desktop/idea-validator-review
export EVAL_USER=$(kubectl -n idea-validator get secret app-secrets -o jsonpath='{.data.EVAL_USER}'|base64 -d)
export EVAL_PASSWORD=$(kubectl -n idea-validator get secret app-secrets -o jsonpath='{.data.EVAL_PASSWORD}'|base64 -d)
export EVAL_IMAGE_TAG=a92f244 EVAL_SCORER_MODEL=hosted-chain GATEWAY_URL=http://127.0.0.1/api
rm -f /tmp/claude-1000/demo10.json /tmp/claude-1000/demo10.rows.jsonl
exec ~/.local/bin/uv run python eval/dev/baseline.py --ideas /tmp/claude-1000/ideas10.jsonl --out /tmp/claude-1000/demo10.json
