"""The BlueHex agent: tactics + MCTS/RAVE with a Dijkstra-ordered root."""

from __future__ import annotations

import random
import time
from dataclasses import dataclass
from typing import Any, Literal

from bluehex.board import (
    Board,
    canonicalize,
    empty_cells,
    save_bridge,
    to_board,
    transpose_action,
    validate_board,
)
from bluehex.heuristics import dijkstra_score
from bluehex.mcts import MCTS, Node
from bluehex.union_find import build_uf, winner, winning_move

OrderingMode = Literal["off", "legacy", "fixed"]


@dataclass(frozen=True)
class AgentConfig:
    """Agent parameters.

    ``max_iterations`` (when set) replaces ``time_budget``, which makes runs
    reproducible together with ``seed``.

    ``dijkstra_ordering`` controls how root candidates are expanded:

    * ``"off"``: no ordering, random expansion.
    * ``"legacy"``: the original behaviour: candidates sorted by Dijkstra score but
      then expanded at a random index, so the ordering has no effect.
    * ``"fixed"``: the root always expands its best remaining candidate first.

    ``tactic_win_block`` and ``tactic_save_bridge`` select which tactics run when
    ``use_tactics`` is on (both by default): winning or blocking in one move, and
    answering an intrusion into one of our bridges.
    """

    time_budget: float | None = 9.0
    max_iterations: int | None = None
    c_explore: float = 1.0
    rave_k: int = 1000
    use_rave: bool = True
    dijkstra_ordering: OrderingMode = "fixed"
    use_tactics: bool = True
    tactic_win_block: bool = True
    tactic_save_bridge: bool = True
    use_candidate_filtering: bool = True
    seed: int | None = None

    def __post_init__(self) -> None:
        if self.dijkstra_ordering not in ("off", "legacy", "fixed"):
            raise ValueError(f"invalid dijkstra_ordering {self.dijkstra_ordering!r}")
        if self.time_budget is None and self.max_iterations is None:
            raise ValueError("set time_budget or max_iterations")


@dataclass(frozen=True)
class MoveResult:
    """A chosen move plus search statistics.

    ``source`` is one of ``win``, ``block``, ``bridge``, ``mcts`` or ``fallback``.
    """

    action: int
    row: int
    col: int
    iterations: int
    elapsed: float
    best_visits: int
    source: str
    value: float | None = None  # win-rate estimate of the chosen child (MCTS moves only)


class BlueHexAgent:
    """Hex agent using pre-MCTS tactics and MCTS with UCB1 + RAVE.

    It can play either colour: positions for ``-1`` are canonicalised to ``+1``
    (``-board.T``), searched, and the action is transposed back.
    """

    name = "bluehex"
    mcts_class: type[MCTS] = MCTS

    def __init__(self, config: AgentConfig | None = None) -> None:
        self.config = config or AgentConfig()
        self.rng = random.Random(self.config.seed)
        self.last_result: MoveResult | None = None

    def reset(self) -> None:
        """Re-seed the random generator."""
        self.rng = random.Random(self.config.seed)

    def select_move(self, board: Any, player: int = 1) -> int:
        """Return the chosen action (``row * size + col``) for ``player``."""
        return self.search(board, player).action

    def search(self, board: Any, player: int = 1) -> MoveResult:
        """Choose a move for ``player`` and return it with statistics.

        Raises:
            ValueError: invalid player, non-square board, invalid values, a board
                that already has a winner, or no empty cell.
        """
        if player not in (1, -1):
            raise ValueError(f"player must be 1 or -1, got {player!r}")
        raw = board.tolist() if hasattr(board, "tolist") else board
        validate_board(raw)
        grid = to_board(raw)
        if winner(grid) != 0:
            raise ValueError("the game is already over")
        if not empty_cells(grid):
            raise ValueError("no empty cell left")

        size = len(grid)
        result = self._search_p1(canonicalize(grid, player))
        if player == -1:
            action = transpose_action(result.action, size)
            result = MoveResult(
                action,
                *divmod(action, size),
                result.iterations,
                result.elapsed,
                result.best_visits,
                result.source,
                result.value,
            )
        self.last_result = result
        return result

    def decide_swap(self, board: Any, player: int) -> bool:
        """Swap-rule decision for the second player (``player``) after the opening move.

        Runs two searches with the configured budget and swaps if the estimated win rate
        after swapping (``1 - opponent's best value``) beats keeping the position and
        playing normally. Returns False if either estimate is missing (tactical moves).
        """
        grid = to_board(board.tolist() if hasattr(board, "tolist") else board)
        stones = [(r, c) for r, row in enumerate(grid) for c, v in enumerate(row) if v != 0]
        if len(stones) != 1 or grid[stones[0][0]][stones[0][1]] != -player:
            return False
        (row, col), size = stones[0], len(grid)
        keep = self.search(grid, player)
        swapped = [[0] * size for _ in range(size)]
        swapped[col][row] = player
        reply = self.search(swapped, -player)
        if keep.value is None or reply.value is None:
            return False
        return 1.0 - reply.value > keep.value

    def _make_mcts(self) -> MCTS:
        cfg = self.config
        return self.mcts_class(
            self.rng,
            c_explore=cfg.c_explore,
            rave_k=cfg.rave_k,
            use_rave=cfg.use_rave,
            expand_best_at_root=cfg.dijkstra_ordering == "fixed",
            candidate_filter=cfg.use_candidate_filtering,
        )

    def _search_p1(self, board: Board) -> MoveResult:
        """Search as player +1 (LEFT-RIGHT) on a canonical board."""
        cfg = self.config
        size = len(board)
        start = time.perf_counter()
        uf_p1 = build_uf(board, 1)
        uf_p2 = build_uf(board, -1)

        def quick(action: int, source: str) -> MoveResult:
            elapsed = time.perf_counter() - start
            return MoveResult(action, *divmod(action, size), 0, elapsed, 0, source)

        if cfg.use_tactics and cfg.tactic_win_block:
            win = winning_move(board, 1, uf_p1)
            if win is not None:
                return quick(win, "win")
            block = winning_move(board, -1, uf_p2)
            if block is not None:
                return quick(block, "block")
        if cfg.use_tactics and cfg.tactic_save_bridge:
            save = save_bridge(board, 1)
            if save is not None:
                return quick(save, "bridge")

        mcts = self._make_mcts()
        root = Node(
            board=[row[:] for row in board],
            player_to_move=1,
            candidates=mcts.candidates(board, 1),
            uf_p1=uf_p1,
            uf_p2=uf_p2,
        )
        if cfg.dijkstra_ordering != "off":
            # Ascending: the best candidate is last, so "fixed" mode can pop() it.
            root.not_explored.sort(key=lambda a: dijkstra_score(board, a, size))

        stats = mcts.run(root, cfg.time_budget, cfg.max_iterations)
        elapsed = time.perf_counter() - start

        if not root.children:
            action = empty_cells(board)[0]
            row, col = divmod(action, size)
            return MoveResult(action, row, col, stats.iterations, elapsed, 0, "fallback")

        best = max(root.children, key=lambda c: c.sims)
        action = best.prev_action
        assert action is not None
        return MoveResult(
            action,
            *divmod(action, size),
            stats.iterations,
            elapsed,
            best.sims,
            "mcts",
            best.wins / best.sims,
        )
