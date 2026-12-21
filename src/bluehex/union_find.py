"""Union-Find structure used to detect winning chains in O(alpha(n)) per move."""

from __future__ import annotations

from bluehex.board import HEX_DIRS, Board


class UnionFind:
    """Disjoint sets over the ``size*size`` cells plus two virtual edge nodes.

    ``START``/``END`` are the two goal edges of one player: LEFT/RIGHT for ``+1``,
    TOP/BOTTOM for ``-1`` (the mapping is done by :func:`apply_move`).
    Uses path compression and union by rank.
    """

    __slots__ = ("END", "START", "parent", "rank", "size")

    def __init__(self, size: int) -> None:
        self.size = size
        self.START = size * size
        self.END = size * size + 1
        self.parent = list(range(size * size + 2))
        self.rank = [0] * (size * size + 2)

    def find(self, x: int) -> int:
        """Return the root of ``x``'s set, compressing the path."""
        parent = self.parent
        root = x
        while parent[root] != root:
            root = parent[root]
        while parent[x] != root:
            parent[x], x = root, parent[x]
        return root

    def union(self, x: int, y: int) -> None:
        """Merge the sets of ``x`` and ``y`` (union by rank)."""
        rx, ry = self.find(x), self.find(y)
        if rx == ry:
            return
        rank = self.rank
        if rank[rx] < rank[ry]:
            self.parent[rx] = ry
        elif rank[rx] > rank[ry]:
            self.parent[ry] = rx
        else:
            self.parent[ry] = rx
            rank[rx] += 1

    def is_winner(self) -> bool:
        """True if both goal edges are connected."""
        return self.find(self.START) == self.find(self.END)

    def copy(self) -> UnionFind:
        """Independent copy."""
        new = UnionFind.__new__(UnionFind)
        new.size = self.size
        new.START = self.START
        new.END = self.END
        new.parent = self.parent[:]
        new.rank = self.rank[:]
        return new


def apply_move(uf: UnionFind, board: Board, player: int, row: int, col: int) -> bool:
    """Incrementally add a ``player`` stone at ``(row, col)`` to ``uf``.

    ``board`` must already contain the stone's neighbours (the stone itself may or
    may not be placed). Returns True if ``player`` is now connected edge to edge.
    """
    size = len(board)
    pos = row * size + col

    if player == 1:
        if col == 0:
            uf.union(pos, uf.START)
        if col == size - 1:
            uf.union(pos, uf.END)
    else:
        if row == 0:
            uf.union(pos, uf.START)
        if row == size - 1:
            uf.union(pos, uf.END)

    for dr, dc in HEX_DIRS:
        nr, nc = row + dr, col + dc
        if 0 <= nr < size and 0 <= nc < size and board[nr][nc] == player:
            uf.union(pos, nr * size + nc)

    return uf.is_winner()


def build_uf(board: Board, player: int) -> UnionFind:
    """Build ``player``'s connectivity from scratch."""
    size = len(board)
    uf = UnionFind(size)
    for row in range(size):
        for col in range(size):
            if board[row][col] != player:
                continue
            cell = row * size + col
            if player == 1:
                if col == 0:
                    uf.union(cell, uf.START)
                if col == size - 1:
                    uf.union(cell, uf.END)
            else:
                if row == 0:
                    uf.union(cell, uf.START)
                if row == size - 1:
                    uf.union(cell, uf.END)
            for dr, dc in HEX_DIRS:
                nr, nc = row + dr, col + dc
                if 0 <= nr < size and 0 <= nc < size and board[nr][nc] == player:
                    uf.union(cell, nr * size + nc)
    return uf


def winner(board: Board) -> int:
    """Return ``1`` or ``-1`` if that player has a winning chain, else ``0``."""
    if build_uf(board, 1).is_winner():
        return 1
    if build_uf(board, -1).is_winner():
        return -1
    return 0


def winning_move(board: Board, player: int, base_uf: UnionFind) -> int | None:
    """First empty cell (row-major) that wins immediately for ``player``, or None."""
    size = len(board)
    for row in range(size):
        for col in range(size):
            if board[row][col] == 0:
                trial = base_uf.copy()
                if apply_move(trial, board, player, row, col):
                    return row * size + col
    return None
