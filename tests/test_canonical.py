"""Player canonicalisation (-1 -> +1 via -board.T) and input validation."""

from __future__ import annotations

import numpy as np
import pytest

from bluehex.agent import AgentConfig, BlueHexAgent
from bluehex.board import (
    HEX_DIRS,
    candidate_actions,
    canonicalize,
    empty_board,
    transpose_action,
)
from bluehex.heuristics import dijkstra_score
from bluehex.union_find import winner

from .conftest import random_position


def test_transposition_maps_hex_dirs_onto_itself() -> None:
    assert {(dc, dr) for dr, dc in HEX_DIRS} == set(HEX_DIRS)


def test_canonicalize_is_minus_transpose() -> None:
    board = random_position(6, 9, seed=3)
    expected = (-np.array(board).T).tolist()
    assert canonicalize(board, -1) == expected
    assert canonicalize(board, 1) == board
    assert canonicalize(board, 1) is not board


def test_canonicalize_is_an_involution() -> None:
    board = random_position(7, 12, seed=4)
    assert canonicalize(canonicalize(board, -1), -1) == board


def test_canonicalize_swaps_winner() -> None:
    board = empty_board(4)
    for r in range(4):
        board[r][1] = -1  # -1 connects TOP-BOTTOM
    assert winner(board) == -1
    assert winner(canonicalize(board, -1)) == 1


def test_canonicalize_preserves_adjacency() -> None:
    size = 5
    for a in range(size * size):
        r, c = divmod(a, size)
        for dr, dc in HEX_DIRS:
            nr, nc = r + dr, c + dc
            if 0 <= nr < size and 0 <= nc < size:
                ta, tb = transpose_action(a, size), transpose_action(nr * size + nc, size)
                (tr, tc), (ur, uc) = divmod(ta, size), divmod(tb, size)
                assert (ur - tr, uc - tc) in HEX_DIRS


@pytest.mark.parametrize("seed", range(6))
def test_select_move_as_minus_one_equals_canonical_plus_one(seed: int) -> None:
    size = 7
    board = random_position(size, 8, seed=seed)
    # make it -1's turn: add one +1 stone on an empty cell
    empty = [(r, c) for r in range(size) for c in range(size) if board[r][c] == 0]
    r0, c0 = empty[seed % len(empty)]
    board[r0][c0] = 1
    if winner(board):
        pytest.skip("generated position already decided")
    cfg = AgentConfig(seed=seed, max_iterations=200, time_budget=None)
    move_neg = BlueHexAgent(cfg).select_move(board, -1)
    move_canon = BlueHexAgent(cfg).select_move(canonicalize(board, -1), 1)
    assert move_neg == transpose_action(move_canon, size)


def test_minus_one_wins_top_bottom_in_one() -> None:
    board = empty_board(4)
    for r in (0, 1, 3):
        board[r][2] = -1
    board[0][0] = board[1][0] = board[3][0] = 1
    agent = BlueHexAgent(AgentConfig(seed=0, max_iterations=50, time_budget=None))
    result = agent.search(board, -1)
    assert (result.row, result.col) == (2, 2)
    assert result.source == "win"


@pytest.mark.parametrize(
    ("board", "message"),
    [
        ([[0, 0], [0]], "square"),
        ([[0, 2], [0, 0]], "invalid cell"),
        ([[0, 0.5], [0, 0]], "invalid cell"),
        ([], "empty"),
        ([[1, 1], [0, 0]], "already over"),
    ],
)
def test_invalid_boards_are_rejected(board, message: str) -> None:
    agent = BlueHexAgent(AgentConfig(max_iterations=10, time_budget=None))
    with pytest.raises(ValueError, match=message):
        agent.select_move(board, 1)


def test_invalid_player_is_rejected() -> None:
    with pytest.raises(ValueError, match="player"):
        BlueHexAgent(AgentConfig(max_iterations=10)).select_move(empty_board(3), 2)


def test_accepts_numpy_board() -> None:
    agent = BlueHexAgent(AgentConfig(seed=1, max_iterations=50, time_budget=None))
    assert agent.select_move(np.zeros((5, 5), dtype=np.int8), 1) == 12


def test_config_validation() -> None:
    with pytest.raises(ValueError):
        AgentConfig(dijkstra_ordering="bogus")  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        AgentConfig(time_budget=None, max_iterations=None)


def test_fixed_ordering_expands_best_root_candidate_first() -> None:
    """With 'fixed' and a single iteration, the only root child is the top Dijkstra move."""
    board = random_position(7, 6, seed=11)
    agent = BlueHexAgent(AgentConfig(seed=0, max_iterations=1, time_budget=None, use_tactics=False))
    move = agent.select_move(board, 1)
    cands = candidate_actions(board, 1)
    best = sorted(cands, key=lambda a: dijkstra_score(board, a, 7))[-1]
    assert move == best
