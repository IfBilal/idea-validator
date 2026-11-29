def test_the_judge_prompt_is_the_active_one_in_the_registry() -> None:
    """config/prompts.yaml marks critic@v2 active; the code must load that file, not an old one."""
    from pathlib import Path

    import yaml

    from svc_critic.services.llm_judge import PROMPT_FILE

    root = Path(__file__).resolve().parents[4]
    active = yaml.safe_load((root / "config" / "prompts.yaml").read_text())["active"]
    assert f"{active['critic']}.md" == PROMPT_FILE


def test_the_critic_image_copies_the_prompt_file_the_judge_loads() -> None:
    """Found by Jenkins run 36: the Dockerfile copied critic@v1.md, the code loaded critic@v2.md, and the
    pod crashed at start with FileNotFoundError (the deploy rolled back, so nothing broke live)."""
    from pathlib import Path

    from svc_critic.services.llm_judge import PROMPT_FILE

    root = Path(__file__).resolve().parents[4]
    dockerfile = (root / "services" / "critic" / "Dockerfile").read_text()
    assert f"prompts/{PROMPT_FILE}" in dockerfile
    assert (root / "prompts" / PROMPT_FILE).exists()
