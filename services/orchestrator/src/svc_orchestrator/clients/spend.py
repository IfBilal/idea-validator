"""M5 spend client: what the model calls of one run have cost, to mirror into the budget ledger."""

from common.budget import Spend

from .base import BaseClient


class SpendClient(BaseClient):
    name = "M5 tools"

    async def total(self, run_id: str) -> Spend:
        data = await self._call("GET", f"/llm/spend/{run_id}")
        if not isinstance(data, dict):
            raise self.bad("M5 returned a spend answer that is not an object")
        tokens, cost = data.get("tokens"), data.get("cost_usd")
        if not isinstance(tokens, int) or isinstance(tokens, bool) or tokens < 0:
            raise self.bad("M5 returned an invalid token count")
        if not isinstance(cost, int | float) or isinstance(cost, bool) or cost < 0:
            raise self.bad("M5 returned an invalid cost")
        return Spend(tokens=tokens, cost_usd=float(cost))

    async def retry_after(self) -> int:
        """Seconds until M5 expects a model to answer again (0: now)."""
        data = await self._call("GET", "/llm/availability")
        wait = data.get("retry_after_s") if isinstance(data, dict) else None
        if not isinstance(wait, int) or isinstance(wait, bool) or wait < 0:
            raise self.bad("M5 returned an invalid availability answer")
        return wait
