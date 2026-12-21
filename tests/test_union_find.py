"""Union-Find: edge semantics, copies and incremental == rebuilt."""

from __future__ import annotations

import random

import pytest

from bluehex.board import empty_board
from bluehex.union_find import UnionFind, apply_move, build_uf, winner, winning_move


def _line(size: int, player: int) -> list[tuple[int, int]]:
    """A straight winning chain: a row for +1 (LEFT-RIGHT), a column for -1 (TOP-BOTTOM)."""
    mid = size // 2
    return [(mid, i) for i in range(size)] if player == 1 else [(i, mid) for i in range(size)]


@pytest.mark.parametrize("player", [1, -1])
@pytest.mark.parametrize("size", [1, 3, 7])
def test_win_on_correct_edges(player: int, size: int) -> None:
    board = empty_board(size)
    for r, c in _line(size, player):
        board[r][c] = player
    assert build_uf(board, player).is_winner()
    assert winner(board) == player


@pytest.mark.parametrize("player", [1, -1])
def test_no_win_on_wrong_edges(player: int) -> None:
    size = 5
    board = empty_board(size)
    for r, c in _line(size, -player):  # the line that would win for the *other* player
        board[r][c] = player
    assert not build_uf(board, player).is_winner()
    assert winner(board) == 0


def test_hex_diagonal_chain_wins() -> None:
    # (r, c) -> (r+1, c-1) is a hex neighbour: an anti-diagonal is a winning chain.
    size = 4
    board = empty_board(size)
    for i in range(size):
        board[i][size - 1 - i] = -1
    assert winner(board) == -1


def test_main_diagonal_is_not_connected() -> None:
    # (r, c) -> (r+1, c+1) is NOT adjacent on a hex grid.
    size = 4
    board = empty_board(size)
    for i in range(size):
        board[i][i] = -1
    assert winner(board) == 0


def test_copy_is_independent() -> None:
    uf = UnionFind(3)
    clone = uf.copy()
    clone.union(0, 1)
    clone.union(1, clone.START)
    assert clone.find(0) == clone.find(clone.START)
    assert uf.find(0) != uf.find(1)
    assert uf.parent == list(range(11))
    uf.union(4, 5)
    assert clone.find(4) != clone.find(5)


def test_union_by_rank_and_path_compression() -> None:
    uf = UnionFind(4)
    for i in range(15):
        uf.union(i, i + 1)
    root = uf.find(0)
    assert all(uf.find(i) == root for i in range(16))
    assert all(uf.parent[i] == root for i in range(16))  # fully compressed after finds
    assert max(uf.rank) <= 4  # log2(16)


def _partition(uf: UnionFind, nodes: list[int]) -> set[frozenset[int]]:
    groups: dict[int, set[int]] = {}
    for n in nodes:
        groups.setdefault(uf.find(n), set()).add(n)
    return {frozenset(g) for g in groups.values()}


@pytest.mark.parametrize("seed", range(20))
def test_incremental_equals_rebuilt(seed: int) -> None:
    rng = random.Random(seed)
    size = rng.randint(2, 9)
    board = empty_board(size)
    ufs = {1: UnionFind(size), -1: UnionFind(size)}
    cells = list(range(size * size))
    rng.shuffle(cells)
    player = rng.choice([1, -1])
    for a in cells:
        r, c = divmod(a, size)
        board[r][c] = player
        won = apply_move(ufs[player], board, player, r, c)
        for p in (1, -1):
            rebuilt = build_uf(board, p)
            nodes = [i for i in range(size * size) if board[i // size][i % size] == p]
            nodes += [rebuilt.START, rebuilt.END]
            assert _partition(ufs[p], nodes) == _partition(rebuilt, nodes)
            assert ufs[p].is_winner() == rebuilt.is_winner()
        assert won == build_uf(board, player).is_winner()
        player = -player


def test_winning_move_finds_gap() -> None:
    board = empty_board(4)
    board[1] = [1, 1, 0, 1]
    assert winning_move(board, 1, build_uf(board, 1)) == 1 * 4 + 2
    assert winning_move(board, -1, build_uf(board, -1)) is None
