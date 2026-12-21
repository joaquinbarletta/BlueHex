import math

from bluehex.board import empty_board
from bluehex.heuristics import dijkstra, dijkstra_score


def test_dijkstra_empty_board_needs_size_stones() -> None:
    assert dijkstra(empty_board(5), 1, 5) == 5
    assert dijkstra(empty_board(5), -1, 5) == 5


def test_dijkstra_blocked_is_infinite() -> None:
    board = empty_board(3)
    for r in range(3):
        board[r][1] = -1  # full column of -1 walls off +1 (LEFT-RIGHT)
    assert dijkstra(board, 1, 3) == math.inf


def test_dijkstra_score_does_not_mutate_board() -> None:
    board = empty_board(5)
    board[2][2] = -1
    snapshot = [row[:] for row in board]
    dijkstra_score(board, 7, 5)
    assert board == snapshot


def test_dijkstra_score_winning_move() -> None:
    board = empty_board(3)
    board[0][0] = board[0][1] = 1
    assert dijkstra_score(board, 2, 3) == 1000
