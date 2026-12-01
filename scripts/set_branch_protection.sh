#!/usr/bin/env bash
# Require the pull-request checks on `main` (Project.pdf M14, Guide 4.2 and 8.1). Needs repo admin and the gh CLI.
# It keeps what is already set (1 approving review, dismiss stale reviews, conversation resolution) and adds the checks.
# usage: scripts/set_branch_protection.sh [owner/repo]     (default: the repo of the current directory)
set -euo pipefail
repo="${1:-$(gh repo view --json nameWithOwner --jq .nameWithOwner)}"
python3 - "$repo" <<'PY' | gh api -X PUT "repos/$repo/branches/main/protection" --input - --jq '{checks: (.required_status_checks.contexts | length), reviews: .required_pull_request_reviews.required_approving_review_count}'
import json, sys
checks = ["commitlint", "contracts", "integration-tests", "lint-type", "manifests", "registry", "retrieval-gate",
          "security", "ui-tests", "unit-tests", "docker-ui"]
checks += [f"docker ({s})" for s in ("agentops", "analyst", "critic", "gateway", "ideation", "kb", "orchestrator",
                                      "profile", "scorer", "scouts", "tools", "validators", "verdict")]
print(json.dumps({
    "required_status_checks": {"strict": False, "contexts": sorted(checks)},
    "enforce_admins": False,
    "required_pull_request_reviews": {"dismiss_stale_reviews": True, "require_code_owner_reviews": False,
                                      "required_approving_review_count": 1, "require_last_push_approval": False},
    "restrictions": None, "required_linear_history": False, "allow_force_pushes": False, "allow_deletions": False,
    "block_creations": False, "required_conversation_resolution": True, "lock_branch": False, "allow_fork_syncing": False,
}))
PY
echo "main now requires the checks listed in scripts/set_branch_protection.sh"
