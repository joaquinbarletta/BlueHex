"""Monte Carlo Tree Search with UCB1 + RAVE (AMAF) and Union-Find rollouts."""

from __future__ import annotations

import math
import random
import time
from dataclasses import dataclass

from bluehex.board import Board, candidate_actions, clone_board, empty_cells
from bluehex.union_find import UnionFind, apply_move


class Node:
    """A search-tree node.

    ``wins`` counts wins for the player who made the move leading here
    (``-player_to_move``). ``rave_wins``/``rave_sims`` are AMAF statistics keyed by
    action, from the perspective of ``player_to_move``.
    """

    __slots__ = (
        "board",
        "children",
        "not_explored",
        "parent",
        "player_to_move",
        "prev_action",
        "rave_sims",
        "rave_wins",
        "sims",
        "terminal_winner",
        "uf_p1",
        "uf_p2",
        "wins",
    )

    def __init__(
        self,
        board: Board,
        player_to_move: int,
        candidates: list[int],
        uf_p1: UnionFind,
        uf_p2: UnionFind,
        prev_action: int | None = None,
        parent: Node | None = None,
        terminal_winner: int = 0,
    ) -> None:
        self.board = board
        self.player_to_move = player_to_move
        self.prev_action = prev_action
        self.children: list[Node] = []
        self.parent = parent
        self.wins = 0
        self.sims = 0
        self.terminal_winner = terminal_winner
        self.not_explored = candidates if terminal_winner == 0 else []
        self.uf_p1 = uf_p1
        self.uf_p2 = uf_p2
        self.rave_wins: dict[int, int] = {}
        self.rave_sims: dict[int, int] = {}

    def is_fully_expanded(self) -> bool:
        """True once every candidate action has a child."""
        return not self.not_explored

    def is_terminal(self) -> bool:
        """True if the game is decided here or no move is left."""
        return self.terminal_winner != 0 or (not self.not_explored and not self.children)


@dataclass(frozen=True)
class SearchStats:
    """Outcome of one search run."""

    iterations: int
    elapsed: float


class MCTS:
    """MCTS engine. Subclass and override ``expand``/``simulate`` to try variants.

    Args:
        rng: random source (all randomness goes through it, for reproducibility).
        c_explore: UCB1 exploration constant ``C``.
        rave_k: RAVE equivalence parameter ``K`` in ``beta = sqrt(K / (3N + K))``.
        use_rave: blend AMAF values into the selection score.
        candidate_filter: restrict expansions to :func:`candidate_actions` (cells next to
            a stone plus own bridge cells); ``False`` considers every empty cell.
        expand_best_at_root: at the root pop the *last* untried action (the best one
            when the list is sorted ascending by score) instead of a random one.
    """

    def __init__(
        self,
        rng: random.Random,
        c_explore: float = 1.0,
        rave_k: float = 1000,
        use_rave: bool = True,
        expand_best_at_root: bool = False,
        candidate_filter: bool = True,
    ) -> None:
        self.rng = rng
        self.c_explore = c_explore
        self.rave_k = rave_k
        self.use_rave = use_rave
        self.expand_best_at_root = expand_best_at_root
        self.candidate_filter = candidate_filter

    def candidates(self, board: Board, player: int) -> list[int]:
        """Moves a node may expand: filtered candidates or every empty cell."""
        if self.candidate_filter:
            return candidate_actions(board, player)
        return empty_cells(board)

    # --- tree policy -----------------------------------------------------------------
    def select_child(self, node: Node) -> Node:
        """Child maximising ``(1-b)*Q_ucb + b*Q_rave + C*sqrt(ln N / n)``."""
        best_val = -math.inf
        best_child = node.children[0]
        log_n = math.log(node.sims) if node.sims > 0 else 0.0
        use_rave = self.use_rave
        rave_sims = node.rave_sims
        beta = math.sqrt(self.rave_k / (3.0 * node.sims + self.rave_k))

        for child in node.children:
            if child.sims == 0:
                return child
            q = child.wins / child.sims
            explore = self.c_explore * math.sqrt(log_n / child.sims)
            if use_rave:
                rs = rave_sims.get(child.prev_action, 0)
                if rs > 0:
                    q_rave = node.rave_wins[child.prev_action] / rs
                    q = (1.0 - beta) * q + beta * q_rave
            val = q + explore
            if val > best_val:
                best_val = val
                best_child = child
        return best_child

    def select(self, node: Node) -> Node:
        """Descend while the node is fully expanded and not terminal."""
        while node.is_fully_expanded() and not node.is_terminal():
            node = self.select_child(node)
        return node

    def expand(self, node: Node) -> Node:
        """Create one child for an untried action, updating the Union-Finds incrementally."""
        if self.expand_best_at_root and node.parent is None:
            action = node.not_explored.pop()
        else:
            idx = self.rng.randrange(len(node.not_explored))
            action = node.not_explored.pop(idx)

        board = clone_board(node.board)
        size = len(board)
        row, col = divmod(action, size)
        player = node.player_to_move
        board[row][col] = player

        uf_p1 = node.uf_p1.copy()
        uf_p2 = node.uf_p2.copy()
        if player == 1:
            terminal = 1 if apply_move(uf_p1, board, 1, row, col) else 0
        else:
            terminal = -1 if apply_move(uf_p2, board, -1, row, col) else 0

        child = Node(
            board=board,
            player_to_move=-player,
            candidates=self.candidates(board, -player),
            uf_p1=uf_p1,
            uf_p2=uf_p2,
            prev_action=action,
            parent=node,
            terminal_winner=terminal,
        )
        node.children.append(child)
        return child

    # --- default policy ----------------------------------------------------------------
    def simulate(self, node: Node) -> tuple[int, set[int], set[int]]:
        """Uniform random rollout. Returns ``(winner, actions_p1, actions_p2)``."""
        if node.terminal_winner != 0:
            return node.terminal_winner, set(), set()

        board = clone_board(node.board)
        uf_p1 = node.uf_p1.copy()
        uf_p2 = node.uf_p2.copy()
        player = node.player_to_move
        size = len(board)

        cells = empty_cells(board)
        self.rng.shuffle(cells)

        actions_p1: set[int] = set()
        actions_p2: set[int] = set()
        for action in cells:
            row, col = divmod(action, size)
            board[row][col] = player
            if player == 1:
                actions_p1.add(action)
                if apply_move(uf_p1, board, 1, row, col):
                    return 1, actions_p1, actions_p2
            else:
                actions_p2.add(action)
                if apply_move(uf_p2, board, -1, row, col):
                    return -1, actions_p1, actions_p2
            player = -player
        return 0, actions_p1, actions_p2

    def backpropagate(
        self, node: Node | None, winner: int, actions_p1: set[int], actions_p2: set[int]
    ) -> None:
        """Update visit/win counts (and AMAF stats) from ``node`` up to the root."""
        use_rave = self.use_rave
        while node is not None:
            node.sims += 1
            if winner == -node.player_to_move:
                node.wins += 1
            if use_rave:
                rave_actions = actions_p1 if node.player_to_move == 1 else actions_p2
                won = winner == node.player_to_move
                rave_sims = node.rave_sims
                rave_wins = node.rave_wins
                for a in rave_actions:
                    if a in rave_sims:
                        rave_sims[a] += 1
                    else:
                        rave_sims[a] = 1
                        rave_wins[a] = 0
                    if won:
                        rave_wins[a] += 1
            node = node.parent

    # --- driver ------------------------------------------------------------------------
    def run(self, root: Node, time_budget: float | None, max_iterations: int | None) -> SearchStats:
        """Run iterations until ``max_iterations`` (if set) or ``time_budget`` seconds."""
        if max_iterations is None and time_budget is None:
            raise ValueError("either time_budget or max_iterations must be set")
        start = time.perf_counter()
        iterations = 0
        if max_iterations is not None:
            for _ in range(max_iterations):
                self._iterate(root)
            iterations = max_iterations
        else:
            deadline = start + time_budget
            while time.perf_counter() < deadline:
                self._iterate(root)
                iterations += 1
        return SearchStats(iterations=iterations, elapsed=time.perf_counter() - start)

    def _iterate(self, root: Node) -> None:
        node = self.select(root)
        if not node.is_terminal() and not node.is_fully_expanded():
            node = self.expand(node)
        winner, a1, a2 = self.simulate(node)
        self.backpropagate(node, winner, a1, a2)
