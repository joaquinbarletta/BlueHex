"""PureMCTSAgent must be exactly BlueHexAgent with RAVE, tactics and ordering switched off.

Same seed, same iteration budget, same position -> same move, same statistics.
"""

from __future__ import annotations

import random

import pytest

from bluehex.agent import AgentConfig, BlueHexAgent
from bluehex.baselines import PureMCTSAgent
from bluehex.game import play_game
from bluehex.union_find import winner

STRIPPED = {"use_rave": False, "use_tactics": False, "dijkstra_ordering": "off"}


def _positions(size: int, count: int, seed: int) -> list[tuple[list[list[int]], int]]:
    """Random legal positions without a winner, with the side to move."""
    rng = random.Random(seed)
    out = []
    while len(out) < count:
        board = [[0] * size for _ in range(size)]
        cells = list(range(size * size))
        rng.shuffle(cells)
        stones = rng.randrange(0, size * size // 2)
        player = 1
        for action in cells[:stones]:
            board[action // size][action % size] = player
            player = -player
        if winner(board) == 0:
            out.append((board, player))
    return out


@pytest.mark.parametrize("filtering", [True, False])
@pytest.mark.parametrize("size", [5, 7])
def test_same_move_and_statistics(size: int, filtering: bool) -> None:
    for i, (board, player) in enumerate(_positions(size, 12, seed=size)):
        cfg = {"max_iterations": 400, "time_budget": None, "seed": 100 + i}
        cfg["use_candidate_filtering"] = filtering
        stripped = BlueHexAgent(AgentConfig(**cfg, **STRIPPED)).search(board, player)
        pure = PureMCTSAgent(AgentConfig(**cfg)).search(board, player)
        assert (stripped.action, stripped.iterations, stripped.best_visits, stripped.value) == (
            pure.action,
            pure.iterations,
            pure.best_visits,
            pure.value,
        )
        assert stripped.source == pure.source


def test_pure_ignores_the_flags_it_switches_off() -> None:
    """PureMCTSAgent overrides RAVE/tactics/ordering even if the config enables them."""
    cfg = AgentConfig(max_iterations=10, time_budget=None, use_rave=True, use_tactics=True)
    pure = PureMCTSAgent(cfg).config
    assert (pure.use_rave, pure.use_tactics, pure.dijkstra_ordering) == (False, False, "off")
    assert pure.use_candidate_filtering is True


@pytest.mark.parametrize("size", [5, 7])
def test_same_full_game(size: int) -> None:
    cfg = {"max_iterations": 300, "time_budget": None}
    for seed in range(3):
        a1 = BlueHexAgent(AgentConfig(seed=2 * seed, **cfg, **STRIPPED))
        b1 = BlueHexAgent(AgentConfig(seed=2 * seed + 1, **cfg, **STRIPPED))
        a2 = PureMCTSAgent(AgentConfig(seed=2 * seed, **cfg))
        b2 = PureMCTSAgent(AgentConfig(seed=2 * seed + 1, **cfg))
        g1 = play_game(a1, b1, size, a_player=1, first_player=1)
        g2 = play_game(a2, b2, size, a_player=1, first_player=1)
        assert g1.moves == g2.moves
        assert g1.winner == g2.winner
