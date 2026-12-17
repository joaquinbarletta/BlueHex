"""The refactored agent must pick exactly the same moves as the original code.

Both are made deterministic: the original by seeding the global ``random`` module
and faking ``time.time`` so its loop runs exactly N iterations; the refactor with
``AgentConfig(seed=..., max_iterations=N)``.
"""

from __future__ import annotations

import numpy as np
import pytest

from hexai.agent import AgentConfig, HexAgent

from .conftest import load_original, random_position

ITERATIONS = 300

POSITIONS = [
    (size, stones, seed)
    for size, stones in [(5, 2), (5, 6), (7, 0), (7, 4), (7, 10), (9, 8), (9, 20), (11, 14)]
    for seed in range(3)
]


class _FakeTime:
    """Replaces the ``time`` module inside the original: allows exactly ``n`` loop checks."""

    def __init__(self, iterations: int) -> None:
        self.calls = 0
        self.iterations = iterations

    def time(self) -> float:
        self.calls += 1
        # call 1 computes the deadline; calls 2..n+1 are loop checks that must pass.
        return 0.0 if self.calls <= self.iterations + 1 else 1e9


def _original_agent(module):
    """The original agent class, found by its interface (its name is not hard-coded)."""
    for obj in vars(module).values():
        if isinstance(obj, type) and hasattr(obj, "action") and hasattr(obj, "childUCB1"):
            return obj()
    raise LookupError("agent class not found in the original module")


def _original_move(module, board, seed: int) -> int:
    module.random.seed(seed)
    module.time = _FakeTime(ITERATIONS)
    return _original_agent(module).action(np.array(board))


@pytest.mark.parametrize(("size", "stones", "seed"), POSITIONS)
def test_same_moves_as_original(size: int, stones: int, seed: int) -> None:
    module = load_original()
    board = random_position(size, stones, seed=1000 * size + 10 * stones + seed)
    expected = _original_move(module, board, seed)
    agent = HexAgent(
        AgentConfig(
            seed=seed, max_iterations=ITERATIONS, time_budget=None, dijkstra_ordering="legacy"
        )
    )
    assert agent.select_move(board, 1) == expected


def test_original_fake_time_runs_exact_iterations() -> None:
    """Sanity check of the harness itself."""
    module = load_original()
    fake = _FakeTime(ITERATIONS)
    module.time = fake
    module.random.seed(0)
    _original_agent(module).action(np.zeros((7, 7), dtype=int))
    assert fake.calls == ITERATIONS + 2
