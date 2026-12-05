"""Table of ideas of known rough size against M7 (issue #272, proposal; see the evidence file)."""

import pytest

from svc_analyst.services.features import is_huge, needs_gpu, required_compute

HUGE = [  # beyond one student team in a semester (>= 4,000 h)
    "A self-driving car software stack that works on every road in the world.",
    "A search engine that indexes the whole web.",
    "A web browser with its own rendering engine.",
    "Train a large language model from scratch.",
    "A new large language model trained from scratch.",
    "A new programming language with a compiler and standard library.",
    "An autonomous vehicle software system for city driving.",
    "Build a new operating system with its own kernel.",
]
ORDINARY = [  # must not be flagged: same words, no build of the huge thing
    "A script that renames files in a folder by date.",
    "A to-do list app with reminders and tags.",
    "A marketplace where students sell used textbooks, with payments.",
    "A hospital appointment booking system for one clinic.",
    "A tool that explains compiler errors in plain words.",
    "A news digest about self-driving cars for commuters.",
    "A blog post series on how search engines rank pages.",
]
GPU = [
    "Train a neural network to classify plant diseases from leaf photos.",
    "A language model trained from scratch on Urdu poems.",
    "Fine-tune a small language model on university rules.",
    "Train a deep neural network for speech recognition.",
    "Train a large language model from scratch.",
]
NO_GPU = [
    "A to-do list app with reminders and tags.",
    "A chatbot that calls a hosted language model API for answers.",
    "A tool that explains compiler errors in plain words.",
    "A neural network diagram drawing tool for teachers.",
]


@pytest.mark.parametrize("idea", HUGE)
def test_very_large_scope_is_flagged(idea: str) -> None:
    assert is_huge(idea)


@pytest.mark.parametrize("idea", ORDINARY)
def test_ordinary_ideas_are_not_flagged(idea: str) -> None:
    assert not is_huge(idea)


@pytest.mark.parametrize("idea", GPU)
def test_gpu_patterns(idea: str) -> None:
    assert needs_gpu(idea)
    assert required_compute(idea) != "laptop"


@pytest.mark.parametrize("idea", NO_GPU)
def test_no_gpu_for_plain_ideas(idea: str) -> None:
    assert not needs_gpu(idea)
