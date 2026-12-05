"""The committed ``config/llm.yaml``: every alias reaches an allow-listed host with a key the tool layer gets."""

from pathlib import Path
from urllib.parse import urlsplit

import yaml

CONFIG = Path(__file__).resolve().parents[4] / "config"
ROOT = CONFIG.parent


def aliases() -> dict[str, dict[str, object]]:
    data = yaml.safe_load((CONFIG / "llm.yaml").read_text())
    return dict(data["aliases"])


def test_every_alias_host_is_on_the_allow_list() -> None:
    allowed = set(yaml.safe_load((CONFIG / "sources.yaml").read_text())["allow_list"])
    for name, alias in aliases().items():
        assert urlsplit(str(alias["base_url"])).hostname in allowed, name


def test_the_gemini_alias_exists_and_its_key_is_a_secret_of_the_tool_layer() -> None:
    gemini = aliases()["hosted-gemini"]
    assert gemini["provider"] == "gemini"
    assert str(gemini["base_url"]).startswith("https://generativelanguage.googleapis.com/")
    assert gemini["api_key_env"] == "GEMINI_API_KEY"
    generator = (ROOT / "scripts" / "gen_k8s.py").read_text()
    block = generator.split('"tools": {', 1)[1].split("},", 1)[0]
    assert (
        '"GEMINI_API_KEY"' in block and '"ZAI_API_KEY"' in block and '"OPENROUTER_API_KEY"' in block
    )
