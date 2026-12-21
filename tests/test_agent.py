"""Agent behaviour: tactics, legality, budgets and properties of the game."""

from __future__ import annotations

import random

import pytest

from bluehex.agent import AgentConfig, BlueHexAgent
from bluehex.board import empty_board, empty_cells
from bluehex.mcts import MCTS, Node
from bluehex.union_find import UnionFind, build_uf, winner

from .conftest import random_position


def _agent(**kw) -> BlueHexAgent:
    kw.setdefault("seed", 0)
    kw.setdefault("max_iterations", 100)
    kw.setdefault("time_budget", None)
    return BlueHexAgent(AgentConfig(**kw))


@pytest.mark.parametrize("player", [1, -1])
def test_wins_in_one(player: int) -> None:
    board = empty_board(5)
    for i in (0, 1, 3, 4):
        r, c = (2, i) if player == 1 else (i, 2)
        board[r][c] = player
    # opponent stones elsewhere, opponent also threatening (win has priority over block)
    for i in (0, 1, 3, 4):
        r, c = (i, 0) if player == 1 else (0, i)
        board[r][c] = -player
    result = _agent().search(board, player)
    assert (result.row, result.col) == (2, 2)
    assert result.source == "win"


@pytest.mark.parametrize("player", [1, -1])
def test_blocks_opponent_win_in_one(player: int) -> None:
    board = empty_board(5)
    for i in (0, 1, 2, 4):
        r, c = (i, 1) if player == 1 else (1, i)  # opponent's almost-complete chain
        board[r][c] = -player
    board[4][4] = player
    board[0][4] = player
    board[2][4] = player
    result = _agent().search(board, player)
    expected = (3, 1) if player == 1 else (1, 3)
    assert (result.row, result.col) == expected
    assert result.source == "block"


def test_tactics_can_be_disabled() -> None:
    board = empty_board(5)
    for i in (0, 1, 3, 4):
        board[2][i] = 1
    result = _agent(use_tactics=False, max_iterations=300).search(board, 1)
    assert result.source == "mcts"
    assert result.iterations == 300


@pytest.mark.parametrize("size", range(3, 12))
@pytest.mark.parametrize("player", [1, -1])
def test_always_returns_legal_move(size: int, player: int) -> None:
    rng = random.Random(size * 7 + player)
    for trial in range(3):
        board = random_position(size, rng.randrange(0, size * size // 2), seed=rng.random())
        if player == -1:
            empties = empty_cells(board)
            a = rng.choice(empties)
            board[a // size][a % size] = 1
            if winner(board) or not empty_cells(board):
                continue
        result = _agent(max_iterations=60, seed=trial).search(board, player)
        assert board[result.row][result.col] == 0
        assert result.action == result.row * size + result.col


@pytest.mark.parametrize("ordering", ["off", "legacy", "fixed"])
@pytest.mark.parametrize("use_rave", [True, False])
def test_all_variants_play_legal_moves(ordering: str, use_rave: bool) -> None:
    board = random_position(7, 10, seed=5)
    result = _agent(dijkstra_ordering=ordering, use_rave=use_rave).search(board, 1)
    assert board[result.row][result.col] == 0
    assert result.best_visits > 0


def test_same_seed_same_move_and_reset() -> None:
    board = random_position(7, 6, seed=9)
    a = _agent(seed=42, max_iterations=200)
    first = a.select_move(board, 1)
    assert _agent(seed=42, max_iterations=200).select_move(board, 1) == first
    a.reset()
    assert a.select_move(board, 1) == first
    assert a.last_result is not None and a.last_result.action == first


def test_time_budget_is_respected() -> None:
    agent = BlueHexAgent(AgentConfig(time_budget=0.2, seed=1, use_tactics=False))
    result = agent.search(random_position(7, 4, seed=1), 1)
    assert result.iterations > 0
    assert 0.15 < result.elapsed < 1.0


def test_zero_iterations_falls_back_to_first_empty() -> None:
    board = random_position(5, 4, seed=2)
    result = _agent(max_iterations=0, use_tactics=False).search(board, 1)
    assert result.source == "fallback"
    assert result.action == empty_cells(board)[0]


def test_mcts_requires_a_budget() -> None:
    root = Node(empty_board(3), 1, [4], UnionFind(3), UnionFind(3))
    with pytest.raises(ValueError):
        MCTS(random.Random(0)).run(root, None, None)


def test_terminal_node_simulation_returns_winner() -> None:
    node = Node(empty_board(3), 1, [0], UnionFind(3), UnionFind(3), terminal_winner=-1)
    assert node.is_terminal() and node.not_explored == []
    assert MCTS(random.Random(0)).simulate(node) == (-1, set(), set())


@pytest.mark.parametrize("seed", range(200))
def test_random_full_games_have_exactly_one_winner(seed: int) -> None:
    """Hex has no draws: filling the board always yields exactly one connected player."""
    rng = random.Random(seed)
    size = rng.randint(1, 11)
    board = empty_board(size)
    cells = list(range(size * size))
    rng.shuffle(cells)
    player = rng.choice([1, -1])
    for a in cells:
        board[a // size][a % size] = player
        player = -player
    wins = [build_uf(board, p).is_winner() for p in (1, -1)]
    assert wins.count(True) == 1


@pytest.mark.parametrize("seed", range(30))
def test_random_games_stop_with_single_winner(seed: int) -> None:
    rng = random.Random(seed)
    size = rng.randint(2, 9)
    board = empty_board(size)
    player = 1
    while winner(board) == 0:
        a = rng.choice(empty_cells(board))
        board[a // size][a % size] = player
        player = -player
    w = winner(board)
    assert w == -player  # the last mover won


def _bridge_intrusion() -> list[list[int]]:
    """Red bridge (2,1)-(1,3) with blue in carrier cell (1,2); the save is (2,2)."""
    board = empty_board(5)
    board[2][1] = board[1][3] = 1
    board[1][2] = board[4][4] = -1
    return board


def test_save_bridge_can_be_disabled_alone() -> None:
    board = _bridge_intrusion()
    assert _agent().search(board, 1).source == "bridge"
    assert _agent(tactic_win_block=False).search(board, 1).source == "bridge"
    assert _agent(tactic_save_bridge=False).search(board, 1).source == "mcts"


def test_win_block_can_be_disabled_alone() -> None:
    board = empty_board(5)
    for c in (0, 1, 3, 4):
        board[2][c] = 1
    board[0][0] = board[0][1] = board[4][4] = -1
    assert _agent(tactic_save_bridge=False).search(board, 1).source == "win"
    result = _agent(tactic_win_block=False, max_iterations=300).search(board, 1)
    assert result.source != "win"
