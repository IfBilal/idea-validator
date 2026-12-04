"""Relevance judge for structured claims: is each verbatim quote about THIS idea and dimension?

A model answers one thing per quote (true or false) in one batched call. It never sees scores,
verdicts or other claims. Any failure, an exhausted budget or a reply of the wrong shape means
"not reached" (``None``): the checker then removes the claim and says so; nothing passes silently.
"""

import html
import json
import re
from collections.abc import Sequence
from pathlib import Path

from common.context import run_id_var
from common.logging import get_logger

from ..clients.llm import LlmClient
from .budget import RequestBudget, current_budget
from .structured import FactForJudge

PROMPT_FILE = "relevance@v1.md"  # config/prompts.yaml marks it active
MAX_TOKENS = 600  # hosted reasoning models spend part of it thinking (config/llm.yaml)
MAX_QUOTE_CHARS = 400
JSON_HINT = '\n\nReply with one JSON object only: {"relevant": [true or false, one per passage]}.'
_PLACEHOLDER = re.compile(r"\{(idea_text|dimension|passage_blocks)\}")

log = get_logger("critic.relevance_judge")


class LlmRelevanceJudge:
    def __init__(
        self,
        client: LlmClient,
        prompts_dir: Path,
        *,
        max_calls: int = 8,
        deadline_s: float = 60.0,
    ) -> None:
        self._client = client
        self._max_calls = max_calls
        self._deadline_s = deadline_s
        self._fallback_budget = RequestBudget()  # only used outside a request scope (tests)
        text = (prompts_dir / PROMPT_FILE).read_text()
        body = text.split("\n---\n", 1)[1] if text.startswith("---") else text
        system, _, user = body.partition("## USER")
        self._system = system.replace("## SYSTEM", "", 1).strip()
        self._user = user.strip()

    async def relevant(
        self, idea: str, dimension: str | None, facts: Sequence[FactForJudge]
    ) -> Sequence[bool] | None:
        budget = current_budget() or self._fallback_budget
        if not run_id_var.get() or not budget.allow(self._max_calls, self._deadline_s):
            log.warning("relevance_judge_not_reached", calls=budget.calls)
            return None
        blocks = "\n".join(
            f'<passage n="{n}" card="{html.escape(f.card_name or "", quote=True)[:120]}">'
            f"{html.escape(f.quote[:MAX_QUOTE_CHARS], quote=False)}</passage>"
            for n, f in enumerate(facts, 1)
        )
        values = {
            "idea_text": html.escape(" ".join(idea.split()), quote=False),
            "dimension": dimension or "any",
            "passage_blocks": blocks,
        }
        user = _PLACEHOLDER.sub(lambda m: values[m.group(1)], self._user) + JSON_HINT
        try:
            raw = await self._client.complete(system=self._system, user=user, max_tokens=MAX_TOKENS)
            answer = json.loads(raw)["relevant"]
            if (
                not isinstance(answer, list)
                or len(answer) != len(facts)
                or not all(isinstance(a, bool) for a in answer)
            ):
                raise ValueError("relevant must be one boolean per passage")
        except Exception as exc:
            log.warning("relevance_judge_unavailable", error=type(exc).__name__)
            return None
        return answer
