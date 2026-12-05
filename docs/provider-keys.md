# Provider keys for the LLM fallback chain (#285)

Only M5 (tools) holds these keys and reaches the providers. Every key is optional: an empty one only
switches that provider off (its alias is skipped, no call is made). Limits are in `config/llm.yaml`
with the date and source; re-check them on the provider's page before you rely on them.

## Sign up in this order (you do this, in person)
1. **Cerebras** (cloud.cerebras.ai) -> `CEREBRAS_API_KEY`. Same model as the default (gpt-oss-120b), 5 requests/min.
2. **OpenRouter** (openrouter.ai/keys) -> `OPENROUTER_API_KEY`. Free `:free` models only; 20 requests/min, 50/day
   until $10 of credit has been bought (do not buy; 50/day is a reserve, not a main road).
3. **Mistral** (console.mistral.ai) -> `MISTRAL_API_KEY`. The 2026-12-03 key answered 402: if it asks for payment, skip it.
4. **GitHub Models**: a GitHub token with the `models` scope -> `GITHUB_MODELS_TOKEN`. Small input cap on the free tier.
5. Already wired: Groq (`GROQ_API_KEY`), Google AI Studio (`GEMINI_API_KEY`), Z.ai (`ZAI_API_KEY`).

Skip any provider that asks for card details or whose terms forbid this use. Free tiers may log or train on
prompts: the idea text is what is sent; no profile identifiers are.

## Where to type them
1. The git-ignored `.env`: put the value after the name (`CEREBRAS_API_KEY=...`). Nowhere else.
2. `make secrets` (writes `app-secrets`), then redeploy tools: `make deploy TAG=<sha>` or
   `kubectl -n idea-validator rollout restart deploy/tools`.
3. Check names only: `kubectl get secret app-secrets -n idea-validator -o json | jq -r '.data|keys[]'`.

## Verify one provider end to end
The internal token stays inside the pod; `allow_fallback: false` pins the call, so a success proves that
provider's key (use `hosted-openrouter`, `hosted-mistral`, `hosted-github` for the others):

    kubectl -n idea-validator exec deploy/tools -- python -c "import os,json,urllib.request as u;r=u.Request('http://localhost:8000/llm/v1/chat/completions',json.dumps({'run_id':'keycheck','agent':'check','model':'hosted-cerebras','allow_fallback':False,'max_tokens':400,'messages':[{'role':'user','content':'say ok'}]}).encode(),{'content-type':'application/json','x-internal-token':os.environ['INTERNAL_TOKEN']});print(u.urlopen(r).read().decode()[:300])"

The answer names `provider` and `model`; a call answered by a fallback has `fallback_from` set.
This command was written without a real key and has not been run.

## Rules
One account per provider; no second accounts or projects to get around a limit. Never paste a key into git,
an issue, a PR, a chat, a log or a screenshot. If one leaks, revoke it at the provider at once.
