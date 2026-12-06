"""Builds the typed module clients from service URLs and the per-run-kind config."""

from collections.abc import Mapping
from dataclasses import dataclass

import httpx

from common.http import ServiceClient

from ..services.run_config import RunConfig
from .analyst import AnalystClient
from .critic import CriticClient
from .ideation import IdeationClient
from .kb import KbClient
from .profile import ProfileClient
from .scouts import ScoutsClient
from .spend import SpendClient
from .validators import ValidatorsClient
from .verdict import VerdictClient

SERVICES = ("profile", "kb", "analyst", "scouts", "validators", "verdict", "critic", "ideation")


@dataclass(frozen=True)
class Clients:
    profile: ProfileClient
    kb: KbClient
    analyst: AnalystClient
    scouts: ScoutsClient
    validators: ValidatorsClient
    verdict: VerdictClient
    critic: CriticClient
    ideation: IdeationClient
    _http: tuple[ServiceClient, ...]
    spend: SpendClient | None = None  # M5's per-run model spend, when its address is known

    async def aclose(self) -> None:
        for http in self._http:
            await http.aclose()


def build_clients(
    urls: Mapping[str, str],
    config: RunConfig,
    *,
    internal_token: str | None,
    backoff_s: float = 0.2,
    transport: httpx.AsyncBaseTransport | None = None,
) -> Clients:
    """One ``ServiceClient`` per target, each with the timeout the workflow table gives it."""
    created: list[ServiceClient] = []

    def make(
        service: str,
        timeout_s: float,
        *,
        retry_rate_limit: bool = True,
        retry_timeouts: bool = True,
    ) -> ServiceClient:
        client = ServiceClient(
            urls[service],
            timeout_s=timeout_s,
            max_retries=config.max_retries,
            internal_token=internal_token,
            backoff_s=backoff_s,
            transport=transport,
            retry_rate_limit=retry_rate_limit,
            retry_timeouts=retry_timeouts,
        )
        created.append(client)
        return client

    t = config.timeouts
    return Clients(
        profile=ProfileClient(make("profile", t.profile), make("profile", t.cache)),
        kb=KbClient(make("kb", t.kb_search)),
        analyst=AnalystClient(make("analyst", t.features)),
        scouts=ScoutsClient(make("scouts", t.scout)),
        validators=ValidatorsClient(
            make("validators", t.scorer, retry_rate_limit=False, retry_timeouts=False)
        ),
        verdict=VerdictClient(make("verdict", t.verdict)),
        critic=CriticClient(make("critic", max(t.critic, t.approval), retry_rate_limit=False)),
        ideation=IdeationClient(make("ideation", t.llm, retry_rate_limit=False)),
        _http=tuple(created),
        spend=SpendClient(make("tools", t.cache)) if "tools" in urls else None,
    )
