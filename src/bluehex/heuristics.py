"""Shortest-path (Dijkstra) heuristics for Hex."""

from __future__ import annotations

import heapq
import math

from bluehex.board import HEX_DIRS, Board


def dijkstra(board: Board, player: int, size: int) -> float:
    """Minimum number of empty cells ``player`` still needs to connect its edges.

    Own stones cost 0, empty cells cost 1, opponent stones are walls.
    Returns ``inf`` if the player can no longer connect.
    """
    dist = [[math.inf] * size for _ in range(size)]
    heap: list[tuple[float, int, int]] = []

    for i in range(size):
        row, col = (i, 0) if player == 1 else (0, i)
        if board[row][col] == -player:
            continue
        cost = 0 if board[row][col] == player else 1
        dist[row][col] = cost
        heapq.heappush(heap, (cost, row, col))

    while heap:
        d, row, col = heapq.heappop(heap)
        if d > dist[row][col]:
            continue
        for dr, dc in HEX_DIRS:
            r, c = row + dr, col + dc
            if 0 <= r < size and 0 <= c < size and board[r][c] != -player:
                nd = d + (0 if board[r][c] == player else 1)
                if nd < dist[r][c]:
                    dist[r][c] = nd
                    heapq.heappush(heap, (nd, r, c))

    best = math.inf
    for i in range(size):
        row, col = (i, size - 1) if player == 1 else (size - 1, i)
        best = min(best, dist[row][col])
    return best


def dijkstra_score(board: Board, action: int, size: int) -> float:
    """Score a ``+1`` move as (opponent distance - own distance) after playing it.

    Higher is better: 1000 if the move wins outright, 500 if it cuts the opponent off.
    Works on a copy; ``board`` is never mutated.
    """
    row, col = divmod(action, size)
    trial = [r[:] for r in board]
    trial[row][col] = 1
    d_own = dijkstra(trial, 1, size)
    d_opp = dijkstra(trial, -1, size)
    if d_own == 0:
        return 1000
    if d_opp == math.inf:
        return 500
    return d_opp - d_own
