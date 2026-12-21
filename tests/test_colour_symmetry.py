"""Colour symmetry: a game and its mirror image (-board.T) must be identical move by move.

The agent canonicalises -1 positions to +1, so an agent playing a position as -1 must make
exactly the transposed move it makes in the mirrored position as +1 (same seed). Playing a
whole game twice, the second time with colours and opener swapped, therefore has to reproduce
the first game transposed, with the mirrored winner. Any canonicalisation bug, or anything
colour-dependent in the engine, breaks this.
"""

from __future__ import annotations

import pytest

from bluehex.agent import AgentConfig, BlueHexAgent
from bluehex.baselines import PureMCTSAgent
from bluehex.board import transpose_action
from bluehex.game import play_game


def _pair(kind: str, seed: int, **cfg):
    config = {"max_iterations": 150, "time_budget": None, **cfg}
    cls = PureMCTSAgent if kind == "pure" else BlueHexAgent
    return cls(AgentConfig(seed=seed, **config)), cls(AgentConfig(seed=seed + 1, **config))


@pytest.mark.parametrize(
    ("kind", "cfg"),
    [
        ("full", {}),
        ("full", {"use_candidate_filtering": False}),
        ("full", {"use_rave": False, "dijkstra_ordering": "legacy"}),
        ("pure", {}),
    ],
)
@pytest.mark.parametrize("size", [5, 7])
def test_mirrored_game_is_the_transposed_game(kind: str, cfg: dict, size: int) -> None:
    a1, b1 = _pair(kind, 10, **cfg)
    original = play_game(a1, b1, size, a_player=1, first_player=1)
    a2, b2 = _pair(kind, 10, **cfg)
    mirrored = play_game(a2, b2, size, a_player=-1, first_player=-1)
    assert mirrored.moves == [transpose_action(m, size) for m in original.moves]
    assert mirrored.winner == -original.winner
