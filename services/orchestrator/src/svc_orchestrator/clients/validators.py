"""M9 Validators client: the four scorers run concurrently behind ``POST /score-all``."""

from dataclasses import dataclass, field
from typing import Any

from .base import BaseClient


@dataclass(frozen=True)
class ScoreAllResult:
    scores: list[Any]  # raw: validated one by one so a single bad item abstains on its own
    extra: dict[str, Any]
    errors: list[Any] = field(
        default_factory=list
    )  # M9's scorer errors: a failure, not thin evidence


class ValidatorsClient(BaseClient):
    name = "M9 validators"

    async def score_all(
        self,
        *,
        run_id: str,
        idea: str,
        profile: dict[str, Any],
        evidence: list[dict[str, Any]],
        features: dict[str, Any],
        only: list[str] | None = None,
        repairs: dict[str, str] | None = None,
    ) -> ScoreAllResult:
        body: dict[str, Any] = {
            "run_id": run_id,
            "idea": idea,
            "profile": profile,
            "evidence": evidence,
            "features": features,
        }
        if only:  # a repeat of rejected scores only (plan v3, step 4)
            body["only"] = only
            body["repairs"] = repairs or {}
        data = self._object(await self._call("POST", "/score-all", body), "score-all response")
        scores = data.get("scores")
        if not isinstance(scores, list):
            raise self.bad("M9 validators returned a score-all response without scores")
        extra = data.get("extra")
        errors = data.get("errors")
        return ScoreAllResult(
            scores,
            extra if isinstance(extra, dict) else {},
            errors if isinstance(errors, list) else [],
        )
