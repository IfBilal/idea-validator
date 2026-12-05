"""HTTP layer only: validate, call the fetch service, return the result. Internal endpoint."""

from typing import Annotated

from fastapi import APIRouter, Depends, Request

from common.errors import ValidationFailed
from common.schemas import FetchRequest, FetchResponse
from common.service import require_internal_token

from ..config import Settings
from ..models.llm import LlmRequest, LlmResponse
from ..services.fetch import FetchService
from ..services.llm import LlmService


def fetch_service(request: Request) -> FetchService:
    service: FetchService = request.app.state.fetch
    return service


def llm_service(request: Request) -> LlmService:
    service: LlmService = request.app.state.llm
    return service


def make_router(settings: Settings) -> APIRouter:
    router = APIRouter(dependencies=[Depends(require_internal_token(settings))])

    @router.post(
        "/fetch",
        response_model=FetchResponse,
        response_model_by_alias=True,
        response_model_exclude_none=True,
    )
    async def fetch(
        body: FetchRequest, service: Annotated[FetchService, Depends(fetch_service)]
    ) -> FetchResponse:
        return await service.fetch(body)

    @router.post("/llm/v1/chat/completions", response_model=LlmResponse)
    async def chat_completions(
        body: LlmRequest, service: Annotated[LlmService, Depends(llm_service)]
    ) -> LlmResponse:
        return await service.complete(body)

    @router.get("/llm/availability")
    async def llm_availability(
        service: Annotated[LlmService, Depends(llm_service)],
    ) -> dict[str, bool | int]:
        """Whether a model call can be made now, so a run can be refused before it starts."""
        wait = service.availability()
        return {"available": wait == 0, "retry_after_s": wait}

    @router.get("/llm/spend/{run_id}")
    async def llm_spend(
        run_id: str, service: Annotated[LlmService, Depends(llm_service)]
    ) -> dict[str, float | int]:
        """What the model calls of one run have cost so far: tokens and USD (the budget meter)."""
        if not 1 <= len(run_id) <= 64 or not run_id.replace("_", "").replace("-", "").isalnum():
            raise ValidationFailed("run_id must be 1 to 64 letters, digits, _ or -")
        tokens, cost = service.spend(run_id)
        return {"tokens": tokens, "cost_usd": float(cost)}

    return router
