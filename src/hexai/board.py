"""Board representation, hex geometry and board-level helpers.

Conventions
-----------
* The board is a ``size x size`` grid with values in ``{-1, 0, 1}``.
* Player ``+1`` connects the LEFT and RIGHT edges; player ``-1`` connects TOP and BOTTOM.
* An action is the flat index ``row * size + col``.
* Internally boards are ``list[list[int]]`` (much faster to index than numpy arrays);
  :func:`to_board` accepts numpy arrays or nested sequences.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

Board = list[list[int]]

# Neighbour offsets on a rhombic hex grid (row, col).
HEX_DIRS: list[tuple[int, int]] = [(0, 1), (0, -1), (1, 0), (-1, 0), (1, -1), (-1, 1)]


def _build_bridge_patterns() -> list[tuple[tuple[int, int], tuple[int, int], tuple[int, int]]]:
    """Generate bridge patterns ``(bridge_offset, carrier_a, carrier_b)`` from ``HEX_DIRS``.

    Two stones form a bridge when they share exactly two empty common neighbours
    (the *carrier*). Summing two non-opposite, non-adjacent directions yields
    the six bridge offsets.
    """
    patterns = []
    for i in range(len(HEX_DIRS)):
        for j in range(i + 1, len(HEX_DIRS)):
            dr1, dc1 = HEX_DIRS[i]
            dr2, dc2 = HEX_DIRS[j]
            br, bc = dr1 + dr2, dc1 + dc2
            if (br, bc) in HEX_DIRS or (br == 0 and bc == 0):
                continue
            patterns.append(((br, bc), (dr1, dc1), (dr2, dc2)))
    return patterns


BRIDGE_PATTERNS = _build_bridge_patterns()


def to_board(board: Any) -> Board:
    """Return a fresh ``list[list[int]]`` copy of ``board`` (numpy array or nested sequence)."""
    if hasattr(board, "tolist"):
        board = board.tolist()
    return [[int(v) for v in row] for row in board]


def clone_board(board: Board) -> Board:
    """Shallow-copy each row of a list board."""
    return [row[:] for row in board]


def empty_board(size: int) -> Board:
    """Create an empty ``size x size`` board."""
    return [[0] * size for _ in range(size)]


def in_bounds(row: int, col: int, size: int) -> bool:
    """True if ``(row, col)`` lies on a ``size x size`` board."""
    return 0 <= row < size and 0 <= col < size


def empty_cells(board: Board) -> list[int]:
    """All empty cells as actions, in row-major order."""
    size = len(board)
    return [r * size + c for r in range(size) for c in range(size) if board[r][c] == 0]


def candidate_actions(board: Board, player: int) -> list[int]:
    """Candidate moves: empty cells adjacent to any stone plus bridge cells of own stones.

    On an empty board only the centre is proposed. If the filter yields nothing,
    every empty cell is returned.
    """
    size = len(board)
    candidates: set[int] = set()
    occupied_found = False

    for row in range(size):
        for col in range(size):
            if board[row][col] != 0:
                occupied_found = True

                for dr, dc in HEX_DIRS:
                    nr, nc = row + dr, col + dc
                    if 0 <= nr < size and 0 <= nc < size and board[nr][nc] == 0:
                        candidates.add(nr * size + nc)

                if board[row][col] == player:
                    for (dr2, dc2), _, _ in BRIDGE_PATTERNS:
                        nr, nc = row + dr2, col + dc2
                        if 0 <= nr < size and 0 <= nc < size and board[nr][nc] == 0:
                            candidates.add(nr * size + nc)

    if not occupied_found:
        center = size // 2
        return [center * size + center]

    return list(candidates) if candidates else empty_cells(board)


def save_bridge(board: Board, player: int) -> int | None:
    """If the opponent intruded into one of ``player``'s bridges, return the reply that saves it."""
    size = len(board)
    for r in range(size):
        for c in range(size):
            if board[r][c] != player:
                continue
            for (dr2, dc2), (dra, dca), (drb, dcb) in BRIDGE_PATTERNS:
                r2, c2 = r + dr2, c + dc2
                ra, ca = r + dra, c + dca
                rb, cb = r + drb, c + dcb
                if not (0 <= r2 < size and 0 <= c2 < size):
                    continue
                if not (0 <= ra < size and 0 <= ca < size):
                    continue
                if not (0 <= rb < size and 0 <= cb < size):
                    continue
                if board[r2][c2] != player:
                    continue
                if board[ra][ca] == -player and board[rb][cb] == 0:
                    return rb * size + cb
                if board[rb][cb] == -player and board[ra][ca] == 0:
                    return ra * size + ca
    return None


def canonicalize(board: Board, player: int) -> Board:
    """Return the board seen from ``player`` as if it were player ``+1``.

    For ``player == -1`` this is ``-board.T``: transposing swaps the axes (so the
    TOP-BOTTOM goal becomes LEFT-RIGHT) and negating swaps stone owners. The hex
    adjacency is preserved because ``(dr, dc) -> (dc, dr)`` maps ``HEX_DIRS`` onto itself.
    """
    if player == 1:
        return clone_board(board)
    size = len(board)
    return [[-board[c][r] for c in range(size)] for r in range(size)]


def transpose_action(action: int, size: int) -> int:
    """Map an action through the transposition ``(r, c) -> (c, r)``."""
    row, col = divmod(action, size)
    return col * size + row


def validate_board(board: Sequence[Sequence[int]]) -> None:
    """Raise ``ValueError`` unless ``board`` is a non-empty square grid of ``{-1, 0, 1}``."""
    size = len(board)
    if size == 0:
        raise ValueError("board must not be empty")
    for row in board:
        if len(row) != size:
            raise ValueError("board must be square")
        for v in row:
            if v not in (-1, 0, 1):
                raise ValueError(f"invalid cell value {v!r}; expected -1, 0 or 1")
