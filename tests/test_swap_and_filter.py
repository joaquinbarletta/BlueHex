"""Swap rule, swap decisions, candidate filtering switch and move value estimates."""

from __future__ import annotations

import random

import pytest

from bluehex.agent import AgentConfig, BlueHexAgent
from bluehex.arena import AgentSpec, run_match
from bluehex.baselines import PureMCTSAgent, RandomAgent
from bluehex.board import candidate_actions, canonicalize, empty_board, empty_cells
from bluehex.game import HexGame, IllegalMoveError, play_game
from bluehex.mcts import MCTS, Node
from bluehex.union_find import UnionFind

from .conftest import random_position


def _agent(**kw) -> BlueHexAgent:
    return BlueHexAgent(
        AgentConfig(**{"time_budget": None, "max_iterations": 100, "seed": 0, **kw})
    )


# --------------------------------------------------------------------------- engine
@pytest.mark.parametrize("opener", [1, -1])
def test_swap_mirrors_stone_and_flips_colour(opener: int) -> None:
    game = HexGame(5, first_player=opener, swap_rule=True)
    assert not game.can_swap()
    game.play(1 * 5 + 3)  # (1, 3)
    before = [row[:] for row in game.board]
    assert game.can_swap() and game.to_move == -opener
    game.swap()
    assert game.board[1][3] == 0 and game.board[3][1] == -opener
    # the swapped board is the opener's position seen through -board.T
    assert game.board == canonicalize(before, -1)
    assert game.to_move == opener and game.swapped
    assert game.moves[1] == (-opener, 3 * 5 + 1)
    assert not game.can_swap()
    with pytest.raises(IllegalMoveError):
        game.swap()


def test_swap_needs_rule_and_exactly_one_move() -> None:
    game = HexGame(4)
    game.play(5)
    with pytest.raises(IllegalMoveError):
        game.swap()
    game = HexGame(4, swap_rule=True)
    with pytest.raises(IllegalMoveError):
        game.swap()
    game.play(5)
    game.play(6)
    with pytest.raises(IllegalMoveError):
        game.swap()


def test_win_detection_after_swap() -> None:
    game = HexGame(3, first_player=1, swap_rule=True)
    game.play(0 * 3 + 1)  # +1 at (0, 1)
    game.swap()  # becomes -1 at (1, 0)
    for action in (8, 0, 7):  # +1 (2,2), -1 (0,0), +1 (2,1)
        assert game.play(action) == 0
    assert game.play(6) == -1  # -1 (2,0): column 0 joins TOP and BOTTOM


class _AlwaysSwap(RandomAgent):
    def decide_swap(self, board, player) -> bool:
        return True


def test_play_game_with_swap() -> None:
    rec = play_game(RandomAgent(1), _AlwaysSwap(2), size=5, a_player=1, first_player=1,
                    swap_rule=True)  # fmt: skip
    assert rec.swapped
    r, c = divmod(rec.moves[0], 5)
    assert rec.moves[1] == c * 5 + r
    assert rec.winner in (1, -1)
    rec = play_game(RandomAgent(1), _AlwaysSwap(2), size=5, swap_rule=False)
    assert not rec.swapped


def test_agents_without_decide_swap_never_swap() -> None:
    class Plain:
        name = "plain"

        def __init__(self) -> None:
            self.rng = random.Random(0)

        def select_move(self, board, player) -> int:
            return self.rng.choice(empty_cells(board))

    assert not play_game(Plain(), Plain(), size=4, swap_rule=True).swapped


# --------------------------------------------------------------------------- decisions
def test_hexagent_swaps_a_centre_opening() -> None:
    board = empty_board(5)
    board[2][2] = 1  # the strongest opening
    assert _agent(max_iterations=2000).decide_swap(board, -1) is True


def test_decide_swap_requires_single_opponent_stone() -> None:
    agent = _agent()
    assert agent.decide_swap(empty_board(5), -1) is False
    board = empty_board(5)
    board[2][2] = -1  # own stone, not the opponent's
    assert agent.decide_swap(board, -1) is False
    board[0][0] = 1
    assert agent.decide_swap(board, -1) is False


def test_pure_mcts_can_decide_swap_and_random_is_seeded() -> None:
    board = empty_board(5)
    board[0][4] = -1
    assert isinstance(PureMCTSAgent(AgentConfig(max_iterations=200, seed=1)).decide_swap(board, 1),
                      bool)  # fmt: skip
    a, b = RandomAgent(7), RandomAgent(7)
    assert [a.decide_swap(board, 1) for _ in range(20)] == [b.decide_swap(board, 1)
                                                            for _ in range(20)]  # fmt: skip


def test_run_match_with_swap_is_reproducible() -> None:
    spec_a = AgentSpec("bluehex", "bluehex", {"max_iterations": 40, "time_budget": None})
    spec_b = AgentSpec("random", "random")
    one = run_match(spec_a, spec_b, n_games=8, size=4, seed=3, swap_rule=True)
    two = run_match(spec_a, spec_b, n_games=8, size=4, seed=3, swap_rule=True, workers=2)
    assert [r.moves for r in one.records] == [r.moves for r in two.records]
    assert [r.swapped for r in one.records] == [r.swapped for r in two.records]


# --------------------------------------------------------------------------- filtering
def test_filter_switch_controls_expansion_candidates() -> None:
    board = empty_board(5)
    board[2][2] = 1
    on = MCTS(random.Random(0), candidate_filter=True)
    off = MCTS(random.Random(0), candidate_filter=False)
    assert on.candidates(board, -1) == candidate_actions(board, -1)
    assert off.candidates(board, -1) == empty_cells(board)
    root = Node(board, -1, off.candidates(board, -1), UnionFind(5), UnionFind(5))
    child = off.expand(root)
    assert len(child.not_explored) == 23  # every empty cell, not just neighbours


def test_unfiltered_agent_considers_whole_board() -> None:
    """On an empty board the filter only offers the centre; without it anything goes."""
    filtered = _agent(max_iterations=1, use_tactics=False)
    assert filtered.select_move(empty_board(7), 1) == 24
    moves = {
        _agent(max_iterations=1, use_tactics=False, use_candidate_filtering=False,
               dijkstra_ordering="off", seed=s).select_move(empty_board(7), 1)
        for s in range(10)
    }  # fmt: skip
    assert len(moves) > 1


@pytest.mark.parametrize("player", [1, -1])
def test_unfiltered_agent_plays_legal_moves(player: int) -> None:
    board = random_position(7, 10, seed=3)
    agent = _agent(use_candidate_filtering=False, max_iterations=200)
    result = agent.search(board, player)
    assert board[result.row][result.col] == 0


def test_move_value_is_a_probability() -> None:
    result = _agent(max_iterations=300, use_tactics=False).search(random_position(7, 6, 1), 1)
    assert result.source == "mcts" and 0.0 <= result.value <= 1.0
    tactic = empty_board(3)
    tactic[1][0] = tactic[1][1] = 1
    assert _agent().search(tactic, 1).value is None
