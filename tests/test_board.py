"""Hex geometry, bridges and candidate generation."""

from __future__ import annotations

from bluehex.board import (
    BRIDGE_PATTERNS,
    HEX_DIRS,
    candidate_actions,
    empty_board,
    empty_cells,
    save_bridge,
    to_board,
)


def test_hex_dirs_are_six_symmetric_offsets() -> None:
    assert len(set(HEX_DIRS)) == 6
    assert all((-dr, -dc) in HEX_DIRS for dr, dc in HEX_DIRS)


def test_bridge_patterns_count_and_shape() -> None:
    assert len(BRIDGE_PATTERNS) == 6
    offsets = {b for b, _, _ in BRIDGE_PATTERNS}
    assert offsets == {(1, 1), (-1, -1), (2, -1), (-2, 1), (1, -2), (-1, 2)}
    for (br, bc), (ar, ac), (cr, cc) in BRIDGE_PATTERNS:
        assert (ar + cr, ac + cc) == (br, bc)
        assert (ar, ac) in HEX_DIRS and (cr, cc) in HEX_DIRS
        # both carriers are adjacent to each other and to the far stone
        assert (cr - ar, cc - ac) in HEX_DIRS
        assert (br - ar, bc - ac) in HEX_DIRS and (br - cr, bc - cc) in HEX_DIRS


def test_save_bridge_answers_intrusion() -> None:
    board = empty_board(5)
    board[1][1] = 1
    board[2][2] = 1  # bridge (1, 1); carriers (1, 2) and (2, 1)
    assert save_bridge(board, 1) is None
    board[1][2] = -1
    assert save_bridge(board, 1) == 2 * 5 + 1
    board[1][2] = 0
    board[2][1] = -1
    assert save_bridge(board, 1) == 1 * 5 + 2


def test_save_bridge_ignores_dead_bridge() -> None:
    board = empty_board(5)
    board[1][1] = board[2][2] = 1
    board[1][2] = board[2][1] = -1
    assert save_bridge(board, 1) is None


def test_candidates_empty_board_is_centre() -> None:
    assert candidate_actions(empty_board(7), 1) == [24]
    assert candidate_actions(empty_board(4), -1) == [10]


def test_candidates_include_neighbours_and_own_bridges() -> None:
    board = empty_board(7)
    board[3][3] = 1
    own = set(candidate_actions(board, 1))
    other = set(candidate_actions(board, -1))
    neighbours = {(3 + dr) * 7 + 3 + dc for dr, dc in HEX_DIRS}
    bridges = {(3 + br) * 7 + 3 + bc for (br, bc), _, _ in BRIDGE_PATTERNS}
    assert own == neighbours | bridges
    assert other == neighbours


def test_candidates_fallback_to_all_empty() -> None:
    board = [[1, -1, 0], [-1, 1, -1], [1, -1, 1]]
    assert candidate_actions(board, 1) == [2]
    assert empty_cells(board) == [2]


def test_to_board_converts_and_copies() -> None:
    src = [[1, 0], [0, -1]]
    out = to_board(src)
    assert out == src and out is not src and out[0] is not src[0]
