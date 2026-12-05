#!/bin/bash
export KUBECONFIG=/tmp/kc-iv
cd ~/Desktop/idea-validator-review
export EVAL_USER=$(kubectl -n idea-validator get secret app-secrets -o jsonpath='{.data.EVAL_USER}'|base64 -d)
export EVAL_PASSWORD=$(kubectl -n idea-validator get secret app-secrets -o jsonpath='{.data.EVAL_PASSWORD}'|base64 -d)
export EVAL_IMAGE_TAG=240717a EVAL_SCORER_MODEL=hosted-gemini-flash GATEWAY_URL=http://127.0.0.1/api
rm -f /tmp/claude-1000/rep1.json /tmp/claude-1000/rep1.rows.jsonl
exec ~/.local/bin/uv run python eval/dev/baseline.py --ideas /tmp/claude-1000/ideas3.jsonl --out /tmp/claude-1000/rep1.json
