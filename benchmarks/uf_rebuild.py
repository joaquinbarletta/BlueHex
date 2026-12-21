"""Benchmark-only MCTS variant that rebuilds Union-Find from scratch at every state.

It is functionally equivalent to :class:`bluehex.mcts.MCTS` (same tree, same rollouts,
same winner detection) but pays O(n^2) per state instead of O(alpha(n)) per move.
Used only to measure the speed-up of the incremental Union-Find.
"""

from __future__ import annotations

from bluehex.agent import BlueHexAgent
from bluehex.board import clone_board, empty_cells
from bluehex.mcts import MCTS, Node
from bluehex.union_find import build_uf


class RebuildUFMCTS(MCTS):
    """MCTS whose expansion and rollouts recompute connectivity from the full board."""

    def expand(self, node: Node) -> Node:
        if self.expand_best_at_root and node.parent is None:
            action = node.not_explored.pop()
        else:
            action = node.not_explored.pop(self.rng.randrange(len(node.not_explored)))
        board = clone_board(node.board)
        row, col = divmod(action, len(board))
        player = node.player_to_move
        board[row][col] = player
        uf_p1, uf_p2 = build_uf(board, 1), build_uf(board, -1)
        won = (uf_p1 if player == 1 else uf_p2).is_winner()
        child = Node(
            board=board,
            player_to_move=-player,
            candidates=self.candidates(board, -player),
            uf_p1=uf_p1,
            uf_p2=uf_p2,
            prev_action=action,
            parent=node,
            terminal_winner=player if won else 0,
        )
        node.children.append(child)
        return child

    def simulate(self, node: Node) -> tuple[int, set[int], set[int]]:
        if node.terminal_winner != 0:
            return node.terminal_winner, set(), set()
        board = clone_board(node.board)
        player = node.player_to_move
        size = len(board)
        cells = empty_cells(board)
        self.rng.shuffle(cells)
        actions = {1: set(), -1: set()}
        for action in cells:
            row, col = divmod(action, size)
            board[row][col] = player
            actions[player].add(action)
            if build_uf(board, player).is_winner():
                return player, actions[1], actions[-1]
            player = -player
        return 0, actions[1], actions[-1]


class RebuildUFAgent(BlueHexAgent):
    """BlueHexAgent using :class:`RebuildUFMCTS`."""

    name = "bluehex-rebuild-uf"
    mcts_class = RebuildUFMCTS
