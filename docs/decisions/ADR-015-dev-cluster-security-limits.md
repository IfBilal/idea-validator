# ADR-015: security limits accepted on the dev cluster, and what production would do

Status: accepted by Bilal (Dev B), 2026-11-30, as the honest record of the limits for the dev cluster; each row keeps its production answer. Owner: Dev A. Source: judgment-day audits (`docs/audits/2026-11-29/`).

These are real, reproduced or read-in-code findings that are **not fixed in code** because the fix is either large
or changes behaviour the team has not agreed on. Each has a stated reason and a production answer. Nothing here is
hidden: the report's security section must quote this list.

| Limit | Why it is accepted here | Production answer |
|---|---|---|
| No TLS on the ingress (M4, audit) | The cluster is one laptop; traffic never leaves 127.0.0.1. HTTPS with a self-signed certificate would break the Jenkins smoke test and every local script for no gain. | ingress-nginx TLS with cert-manager, HSTS, `ssl-redirect`. |
| One shared `INTERNAL_TOKEN` and one Postgres superuser URL for every service; Qdrant has no API key (E2/M3) | NetworkPolicies (default deny, generated from the CALLS table, tested) are the separation. Per-service tokens need a token table in `gen_k8s.py`, a secret per service and a change to every client. | One token per caller pair, one DB role per schema, Qdrant API key, rotated by the secret manager. |
| Account lockout can be used to lock a known email for 15 minutes (A5, reproduced by the repo's own test) | The lock is what stops password guessing; M2 cannot tell the owner from an attacker. The gateway limits each IP to 5 logins a minute, which limits the attacker's rate, not the victim's lock. | Lock per (account, client) with a global per-account ceiling, or add a second factor; needs an M2 schema change. |
| No per-user daily run cap or email verification (A3) | The shared LLM budget is the real cost cap (`config/budgets.yaml`, Redis ledger, 0.05 USD per run) and the demo has a handful of users. | Per-user daily quota in the gateway ledger and verified emails. |
| Container images are pinned by tag, not digest (GitHub Actions are pinned by SHA since #178) | Local registry, tags are commit SHAs. | Pin base images by digest and sign. |
| Register answers 409 for a known email (L3) | The endpoint is rate limited; hiding it needs an email-sending path that does not exist. | Always answer 202 and send a mail. |
| `{idea_text}` is not delimited inside the scorer prompt (L1) | The input rail refuses injection phrases and look-alike letters (#171, #177), the scorer accepts a score only when it cites real evidence ids, and M11 is plain code: a user can at worst steer their own scores. | Wrap user text in a delimited block and add it to the injection corpus. |

Fixed in code during the audit: compose ports on loopback, evidence id escaping, Cyrillic/Greek look-alikes in the input
rail, profile skills and interests through the rail, the dependency audit (was `|| true` on the wrong environment), action
pinning, redaction key test, the flaky timing test.
