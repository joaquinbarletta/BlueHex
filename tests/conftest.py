"""Shared test helpers."""

from __future__ import annotations

import importlib.util
import random
from pathlib import Path
from types import ModuleType

from bluehex.board import Board, empty_board
from bluehex.union_find import winner

LEGACY_PATH = Path(__file__).resolve().parents[1] / "legacy" / "agent.py"


def load_original() -> ModuleType:
    """Import the original agent, versioned unchanged (except the class name) in legacy/."""
    spec = importlib.util.spec_from_file_location("legacy_agent", LEGACY_PATH)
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
