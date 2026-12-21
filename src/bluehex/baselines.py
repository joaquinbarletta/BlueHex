"""Baseline opponents for benchmarking."""

from __future__ import annotations

import random
from dataclasses import replace

from bluehex.agent import AgentConfig, BlueHexAgent
from bluehex.board import Board, empty_cells


class RandomAgent:
    """Plays a uniformly random empty cell."""

    name = "random"

    def __init__(self, seed: int | None = None) -> None:
        self.seed = seed
        self.rng = random.Random(seed)

    def reset(self) -> None:
        """Re-seed the generator."""
        self.rng = random.Random(self.seed)

    def decide_swap(self, board: Board, player: int) -> bool:
        """Swap with probability 1/2."""
        return self.rng.random() < 0.5

    def select_move(self, board: Board, player: int = 1) -> int:
        """Random legal action."""
        cells = empty_cells([list(row) for row in board])
        if not cells:
            raise ValueError("no empty cell left")
        return self.rng.choice(cells)


class PureMCTSAgent(BlueHexAgent):
    """Plain MCTS with UCB1: no RAVE, no tactics, no Dijkstra ordering.

    It keeps the same candidate filter and Union-Find rollouts, so differences
    against :class:`BlueHexAgent` isolate RAVE, tactics and ordering.
    """

    name = "pure-mcts"

    def __init__(self, config: AgentConfig | None = None) -> None:
        base = config or AgentConfig()
        super().__init__(replace(base, use_rave=False, use_tactics=False, dijkstra_ordering="off"))
