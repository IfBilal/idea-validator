def test_the_judge_prompt_is_the_active_one_in_the_registry() -> None:
    """config/prompts.yaml marks critic@v2 active; the code must load that file, not an old one."""
    from pathlib import Path

    import yaml

    from svc_critic.services.llm_judge import PROMPT_FILE

    root = Path(__file__).resolve().parents[4]
    active = yaml.safe_load((root / "config" / "prompts.yaml").read_text())["active"]
    assert f"{active['critic']}.md" == PROMPT_FILE
