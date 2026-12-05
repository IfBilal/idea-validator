"""Throwaway launcher (not committed): the REAL gateway and orchestrator admission code, with a
fake world underneath whose scorer always answers 429 (the model quota is gone)."""
import asyncio, sys
import httpx, uvicorn
from pydantic import SecretStr
from langgraph.checkpoint.memory import MemorySaver
from svc_gateway.clients.coordination import MemoryIdempotencyStore, MemoryStreamGate
from svc_gateway.clients.orchestrator import OrchestratorClient
from svc_gateway.config import Settings as GwSettings
from svc_gateway.main import build_app as gw_app
from svc_gateway.ratelimit import MemoryRateLimiter
from svc_gateway.testing import FakeM2, ScriptedBus, clients, INTERNAL_TOKEN
from common.http import ServiceClient
from svc_orchestrator.config import Settings as OrchSettings
from svc_orchestrator.main import build_app as orch_app
from svc_orchestrator.services.runs import RunService
from svc_orchestrator.testing import FakeWorld, Rig

cap = int(sys.argv[1])
world = FakeWorld()
world.faults[("validators", "POST /score-all")] = [429] * 1000
async def slow(service, route):
    if route == "POST /search":
        await asyncio.sleep(3)  # hold admitted runs open so the others meet a full house
world.before = slow
rig = Rig(world, max_retries=0)
config = rig.config.model_copy(update={"max_concurrent_runs": cap, "max_runs_per_user": 5})
service = RunService(context_factory=rig.context, checkpointer=MemorySaver(), config=config)
m3_app = orch_app(OrchSettings(internal_token=SecretStr("t")), service=service)
class Fwd(httpx.AsyncBaseTransport):
    async def handle_async_request(self, request):
        # lifespan-free ASGI call
        return await httpx.ASGITransport(app=m3_app).handle_async_request(request)
m3 = ServiceClient("http://m3.test", timeout_s=5, backoff_s=0, internal_token="t", transport=Fwd(), retry_rate_limit=False)
import uuid as _u, httpx as _h
class M2(FakeM2):
    users = {}
    def __call__(self, request):
        p = request.url.path
        if p == "/internal/users":
            import json; b = json.loads(request.content)
            if b["email"] in self.users: return _h.Response(409, json={"error": {"message": "exists"}})
            self.users[b["email"]] = (str(_u.uuid4()), b["password"]); return _h.Response(201, json={"user_id": self.users[b["email"]][0]})
        if p == "/internal/auth/login":
            import json; b = json.loads(request.content); u = self.users.get(b["email"])
            if not u or u[1] != b["password"]: return _h.Response(401, json={"error": {"message": "no"}})
            return _h.Response(200, json={"user_id": u[0]})
        return super().__call__(request)
m2 = M2()
ideas, _, profiles = clients(m2, __import__("svc_gateway.testing", fromlist=["FakeM3"]).FakeM3())
app = gw_app(GwSettings(jwt_secret=SecretStr("s"*40), ui_origin="https://ui.test", require_input_rail=False, user_runs_per_min=100, user_per_min=1000, ip_per_min=10000, login_per_min=1000, register_per_min=1000),
    limiter=MemoryRateLimiter(), profiles=profiles, ideas=ideas, orchestrator=OrchestratorClient(m3), events=ScriptedBus(),
    store=MemoryIdempotencyStore(), gate=MemoryStreamGate())
uvicorn.run(app, port=8099, log_level="warning")
