# Provider keys for the LLM fallback chain (#285)

Only M5 (tools) holds these keys and reaches the providers. Every key is optional: an empty one only
switches that provider off (its alias is skipped, no call is made). Limits are in `config/llm.yaml`
with the date and source; re-check them on the provider's page before you rely on them.

## The one provider wired (Bilal's decision on #285)
**OpenRouter** (openrouter.ai/keys) -> `OPENROUTER_API_KEY`. Free `:free` models only, no card. The account's own key
endpoint reported limit 50 and free tier on 2026-12-05; 20 requests/min and 50/day until $10 of credit is bought
(do not buy: 50/day is a reserve, not a main road). Cerebras (needs a payment method), Mistral (the Experiment plan
opts into training on prompts, and the 2026-12-03 key answered 402) and GitHub Models are not wired.
Already wired: Groq (`GROQ_API_KEY`), Google AI Studio (`GEMINI_API_KEY`), Z.ai (`ZAI_API_KEY`).

Free tiers may log or train on prompts: the idea text is what is sent; no profile identifiers are.

## Where to type them
1. The git-ignored `.env`: put the value after the name (`OPENROUTER_API_KEY=...`). Nowhere else.
2. `make secrets` (writes `app-secrets`), then redeploy tools: `make deploy TAG=<sha>` or
   `kubectl -n idea-validator rollout restart deploy/tools`.
3. Check names only: `kubectl get secret app-secrets -n idea-validator -o json | jq -r '.data|keys[]'`.

## Verify one provider end to end
The internal token stays inside the pod; `allow_fallback: false` pins the call, so a success proves that
the key (`hosted-openrouter`):

    kubectl -n idea-validator exec deploy/tools -- python -c "import os,json,urllib.request as u;r=u.Request('http://localhost:8000/llm/v1/chat/completions',json.dumps({'run_id':'keycheck','agent':'check','model':'hosted-openrouter','allow_fallback':False,'max_tokens':400,'messages':[{'role':'user','content':'say ok'}]}).encode(),{'content-type':'application/json','x-internal-token':os.environ['INTERNAL_TOKEN']});print(u.urlopen(r).read().decode()[:300])"

The answer names `provider` and `model`; a call answered by a fallback has `fallback_from` set.

## Rules
One account per provider; no second accounts or projects to get around a limit.

### Recorded exception, 2026-12-06 (owner-approved, deliberate)
Bilal decided, for the labelled-set run of 2026-12-06, to supply Gemini and Groq keys from additional accounts (his own
second account, and accounts of other people who agreed) because one free account's daily request cap ended the run
at 55 of 74 items. This goes against the rule above and against the providers' free-tier intent; the run records it
(`docs/report/REPORT.md` section 3 and 8, `docs/report/evidence/final/INDEX.md`). It is an exception for that run
only, not a way to operate the product: the product has one key slot per provider and no key rotation. Each key is
held only in a git-ignored `.env` and the cluster Secret, and the owners should revoke theirs afterwards. Never paste a key into git,
an issue, a PR, a chat, a log or a screenshot. If one leaks, revoke it at the provider at once.
