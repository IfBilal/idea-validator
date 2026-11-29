"""HTTP layer only: parse, validate, call a service, map errors. Internal endpoints."""

import asyncio
import hmac
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query, Request
from pydantic import ValidationError

from common.errors import NotFound, Unavailable, ValidationFailed
from common.service import require_internal_token

from ..config import Settings
from ..models.drift import DriftReport
from ..models.registry import RegistryView
from ..models.traces import IngestResult, RunList, TraceFlat, TraceTree
from ..repositories.drift_store import DriftStore
from ..services.ingest import IngestService
from ..services.query import QueryService
from ..services.registry import RegistryService

USER_ID = r"^[A-Za-z0-9_.:-]{1,128}$"
ADMIN_HEADER = "X-Admin-Token"


def make_router(settings: Settings) -> APIRouter:
    router = APIRouter(dependencies=[Depends(require_internal_token(settings))])

    def scope(request: Request, user_id: str | None) -> str | None:
        """Reads are scoped to one user. Reading every user's data needs the separate admin
        credential: the shared internal token alone is refused (defence in depth, #101)."""
        if user_id is not None:
            return user_id
        expected = settings.admin_token.get_secret_value() if settings.admin_token else None
        given = request.headers.get(ADMIN_HEADER, "")
        if expected is not None and hmac.compare_digest(given.encode(), expected.encode()):
            return None
        raise ValidationFailed(
            "user_id is required (reading every user's data needs the admin credential)"
        )

    def ingest_service(request: Request) -> IngestService:
        service: IngestService | None = getattr(request.app.state, "ingest", None)
        if service is None:
            raise Unavailable("trace store is not configured (DATABASE_URL)")
        return service

    def query_service(request: Request) -> QueryService:
        service: QueryService | None = getattr(request.app.state, "query", None)
        if service is None:
            raise Unavailable("trace store is not configured (DATABASE_URL)")
        return service

    @router.get("/registry", response_model=RegistryView)
    async def get_registry(request: Request) -> RegistryView:
        registry_service: RegistryService = request.app.state.registry
        return await registry_service.view()

    @router.post("/drift", response_model=DriftReport)
    async def post_drift(request: Request) -> DriftReport:
        raw = await request.body()
        if len(raw) > settings.max_drift_bytes:
            raise ValidationFailed("drift report is too large")
        try:
            report = DriftReport.model_validate_json(raw)
        except ValidationError as exc:
            raise ValidationFailed("body is not a drift report") from exc
        store: DriftStore = request.app.state.drift
        try:
            await asyncio.to_thread(store.save, report)
        except OSError as exc:
            raise Unavailable("drift reports cannot be stored") from exc
        return report

    @router.get("/drift/latest", response_model=DriftReport)
    async def get_drift_latest(request: Request) -> DriftReport:
        store: DriftStore = request.app.state.drift
        report = await asyncio.to_thread(store.latest)
        if report is None:
            raise NotFound("no drift report yet")
        return report

    @router.post("/traces", response_model=IngestResult)
    async def post_traces(
        request: Request, service: Annotated[IngestService, Depends(ingest_service)]
    ) -> IngestResult:
        try:
            payload: Any = await request.json()
        except ValueError as exc:  # also UnicodeDecodeError
            raise ValidationFailed("body must be JSON: one trace record or a list of them") from exc
        if not isinstance(payload, dict | list):
            raise ValidationFailed("body must be a trace record or a list of trace records")
        try:
            return await service.ingest(payload)
        except ValidationError as exc:  # pragma: no cover - records are validated one by one
            raise ValidationFailed("invalid trace record") from exc

    @router.get("/runs/{run_id}/trace", response_model=TraceTree | TraceFlat)
    async def get_trace(
        request: Request,
        run_id: str,
        service: Annotated[QueryService, Depends(query_service)],
        flat: bool = False,
        user_id: Annotated[str | None, Query(pattern=USER_ID, max_length=128)] = None,
    ) -> TraceTree | TraceFlat:
        owner = scope(request, user_id)
        if flat:
            return await service.flat(run_id, owner)
        return await service.trace(run_id, owner)

    @router.get("/runs", response_model=RunList)
    async def get_runs(
        request: Request,
        service: Annotated[QueryService, Depends(query_service)],
        limit: Annotated[int | None, Query()] = None,
        after: Annotated[str | None, Query(max_length=200)] = None,
        user_id: Annotated[str | None, Query(pattern=USER_ID, max_length=128)] = None,
    ) -> RunList:
        return await service.runs(limit, after, scope(request, user_id))

    return router
