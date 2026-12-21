"""Game engine, baselines, arena and the benchmark-only UF variant."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from bluehex.agent import AgentConfig, BlueHexAgent
from bluehex.arena import AgentSpec, run_match, schedule, wilson_interval
from bluehex.baselines import PureMCTSAgent, RandomAgent
from bluehex.game import HexGame, IllegalMoveError, play_game

from .conftest import random_position

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "benchmarks"))
from uf_rebuild import RebuildUFAgent


def test_game_turns_and_win() -> None:
    game = HexGame(3, first_player=-1)
    assert game.to_move == -1
    for action in (1, 0, 4, 3):  # -1: col 1 top..., +1: col 0
        game.play(action)
    assert game.winner == 0 and game.to_move == -1
    assert game.play(7) == -1  # (0,1),(1,1),(2,1) -> TOP-BOTTOM
    assert game.is_over and game.legal_actions() == []
    with pytest.raises(IllegalMoveError, match="over"):
        game.play(8)


@pytest.mark.parametrize("action", [-1, 9, 1.0])
def test_game_rejects_off_board(action) -> None:
    with pytest.raises(IllegalMoveError, match="off the board"):
        HexGame(3).play(action)


def test_game_rejects_occupied_and_bad_args() -> None:
    game = HexGame(3)
    game.play(4)
    with pytest.raises(IllegalMoveError, match="occupied"):
        game.play(4)
    with pytest.raises(ValueError):
        HexGame(0)
    with pytest.raises(ValueError):
        HexGame(3, first_player=0)


def test_random_agent_is_legal_and_reproducible() -> None:
    board = random_position(5, 8, seed=1)
    a, b = RandomAgent(3), RandomAgent(3)
    moves = [a.select_move(board, 1) for _ in range(5)]
    assert moves == [b.select_move(board, 1) for _ in range(5)]
    assert all(board[m // 5][m % 5] == 0 for m in moves)
    a.reset()
    assert a.select_move(board, 1) == moves[0]
    with pytest.raises(ValueError):
        RandomAgent(0).select_move([[1, -1], [-1, 1]], 1)


def test_pure_mcts_overrides_features() -> None:
    agent = PureMCTSAgent(AgentConfig(use_rave=True, use_tactics=True, max_iterations=5))
    cfg = agent.config
    assert (cfg.use_rave, cfg.use_tactics, cfg.dijkstra_ordering) == (False, False, "off")
    assert cfg.max_iterations == 5
    assert PureMCTSAgent().config.time_budget == 9.0


def test_play_game_records_result() -> None:
    a = BlueHexAgent(AgentConfig(max_iterations=30, time_budget=None, seed=0))
    rec = play_game(a, RandomAgent(1), size=4, a_player=-1, first_player=1)
    assert rec.winner in (1, -1)
    assert len(set(rec.moves)) == len(rec.moves)
    assert rec.a_won == (rec.winner == -1)
    assert rec.a_time > 0 and rec.b_time >= 0


def test_wilson_interval() -> None:
    low, high = wilson_interval(50, 100)
    assert low == pytest.approx(0.4038, abs=1e-3) and high == pytest.approx(0.5962, abs=1e-3)
    low, high = wilson_interval(10, 10)
    assert high == pytest.approx(1.0) and low == pytest.approx(0.7225, abs=1e-3)
    assert wilson_interval(0, 0) == (0.0, 1.0)
    for n in range(1, 300):
        for k in (0, n):  # extremes, where float error used to exclude p from the interval
            lo, hi = wilson_interval(k, n)
            assert lo <= k / n <= hi


def test_schedule_balances_colours_and_first_move() -> None:
    s = schedule(8)
    assert sorted(s) == sorted([(1, 1), (-1, -1), (1, -1), (-1, 1)] * 2)


def test_agent_spec_validation() -> None:
    with pytest.raises(ValueError):
        AgentSpec("x", "alphazero")
    assert isinstance(AgentSpec("r", "random").build(0), RandomAgent)
    assert isinstance(AgentSpec("p", "pure-mcts", {"max_iterations": 3}).build(0), PureMCTSAgent)


def test_run_match_is_reproducible_and_parallel_consistent() -> None:
    spec_a = AgentSpec("bluehex", "bluehex", {"max_iterations": 40, "time_budget": None})
    spec_b = AgentSpec("random", "random")
    serial = run_match(spec_a, spec_b, n_games=8, size=4, seed=5, workers=1)
    parallel = run_match(spec_a, spec_b, n_games=8, size=4, seed=5, workers=2)
    assert [r.moves for r in serial.records] == [r.moves for r in parallel.records]
    assert serial.a_wins == sum(r.a_won for r in serial.records)
    assert serial.games_a_first == 4
    assert serial.ci_low <= serial.winrate <= serial.ci_high
    assert "records" not in serial.summary()


@pytest.mark.parametrize("seed", range(4))
def test_rebuild_uf_variant_plays_identical_moves(seed: int) -> None:
    """The slow benchmark variant must be an apples-to-apples copy of the real search."""
    board = random_position(7, 6 + seed, seed=seed)
    cfg = AgentConfig(max_iterations=150, time_budget=None, seed=seed, use_tactics=False)
    assert RebuildUFAgent(cfg).select_move(board, 1) == BlueHexAgent(cfg).select_move(board, 1)
