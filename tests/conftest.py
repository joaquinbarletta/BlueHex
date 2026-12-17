"""Shared test helpers."""

from __future__ import annotations

import importlib.util
import random
from pathlib import Path
from types import ModuleType

import pytest

from hexai.board import Board, empty_board
from hexai.union_find import winner

ORIGINAL_PATH = Path(__file__).resolve().parents[1] / "original" / "hex_agent.py"


def load_original() -> ModuleType:
    """Import the original (private, untracked) agent, or skip the test."""
    if not ORIGINAL_PATH.exists():
        pytest.skip("original/hex_agent.py not available (not part of the repo)")
    spec = importlib.util.spec_from_file_location("original_hex_agent", ORIGINAL_PATH)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def random_position(size: int, n_stones: int, seed: int) -> Board:
    """A random legal, undecided position where +1 is to move (equal stone counts)."""
    rng = random.Random(seed)
    while True:
        board = empty_board(size)
        cells = rng.sample(range(size * size), n_stones)
        player = 1
        for a in cells:
            r, c = divmod(a, size)
            board[r][c] = player
            player = -player
        if winner(board) == 0:
            return board
