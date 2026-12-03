"""``config/llm.yaml``: model aliases. Validated against the fetch allow-list at start-up."""

import re
from collections.abc import Iterable
from pathlib import Path
from typing import Any, Literal
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field

from common.config import load_yaml_config

_ENV_NAME = re.compile(r"[A-Z][A-Z0-9_]{1,63}")


class Alias(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    provider: str = Field(min_length=1, max_length=40)
    base_url: str
    model: str = Field(min_length=1, max_length=100)
    api_key_env: str = Field(pattern=_ENV_NAME.pattern)
    price_in_per_mtok: float = Field(ge=0, le=1000)
    price_out_per_mtok: float = Field(ge=0, le=1000)
    timeout_s: float = Field(default=30.0, gt=0, le=120)
    # the provider's token-per-minute cap (free tiers have one); calls are paced to fit under it
    tokens_per_minute: int | None = Field(default=None, ge=1000)
    # the provider's request-per-minute cap (some free tiers have a low one); calls queue under it
    requests_per_minute: int | None = Field(default=None, ge=1)
    # reasoning models spend most of max_tokens thinking; 'low' keeps a score call short and cheap
    reasoning_effort: Literal["low", "medium", "high"] | None = None
    # a reasoning model that thinks before it answers needs room: the answer is empty when the
    # thinking uses the whole max_tokens (glm-4.5-flash: 799 of 800 in a probe). The call gets at
    # least this many.
    min_completion_tokens: int | None = Field(default=None, ge=1, le=4096)
    # concurrent requests the provider allows at once (Z.ai's free model answers HTTP 429 code 1302
    # to the second parallel call); further calls wait their turn inside M5
    max_concurrency: int | None = Field(default=None, ge=1, le=16)
    # aliases tried in order when this one is rate limited, over its daily cap or failing (#285)
    fallback: list[str] = Field(default_factory=list, max_length=3)


class LlmConfig(BaseModel):
    model_config = ConfigDict(extra="allow", frozen=True)

    version: str = "l1"
    aliases: dict[str, Alias]


def parse_llm_config(data: dict[str, Any], allow_list: Iterable[str]) -> LlmConfig:
    config = LlmConfig.model_validate(data)
    allowed = {h.strip().lower().rstrip(".") for h in allow_list}
    for name, alias in config.aliases.items():
        parts = urlsplit(alias.base_url)
        if parts.scheme != "https" or parts.username or parts.password or "@" in parts.netloc:
            raise ValueError(f"alias {name}: base_url must be plain https without credentials")
        if parts.port not in (None, 443):
            raise ValueError(f"alias {name}: only port 443 is allowed")
        host = (parts.hostname or "").lower().rstrip(".")
        if host not in allowed:
            raise ValueError(f"alias {name}: host {host!r} is not on the allow-list")
        chain = [name, *alias.fallback]
        if len(set(chain)) != len(chain):
            raise ValueError(f"alias {name}: the fallback chain repeats an alias")
        for other in alias.fallback:
            if other not in config.aliases:
                raise ValueError(f"alias {name}: fallback {other!r} is not an alias")
            if config.aliases[other].fallback:
                raise ValueError(f"alias {name}: fallback {other!r} has a fallback of its own")
    return config


def load_llm_config(allow_list: Iterable[str], config_dir: Path | None = None) -> LlmConfig:
    return parse_llm_config(load_yaml_config("llm", config_dir=config_dir), allow_list)
