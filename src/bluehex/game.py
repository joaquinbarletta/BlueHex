"""Game engine: state, legal moves, turn order and win detection."""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Protocol

from bluehex.board import Board, empty_board
from bluehex.union_find import UnionFind, apply_move, build_uf


class IllegalMoveError(ValueError):
    """Raised for out-of-range, occupied, or post-game moves."""


class Player(Protocol):
    """Anything that can pick a move."""

    name: str

    def select_move(self, board: Board, player: int) -> int: ...


def _wants_swap(agent: object, board: Board, player: int) -> bool:
    """Ask an agent whether to swap; agents without ``decide_swap`` never swap."""
    decide = getattr(agent, "decide_swap", None)
    return bool(decide(board, player)) if decide is not None else False


class HexGame:
    """A Hex game with incremental win detection.

    Args:
        size: board side.
        first_player: colour that moves first (``1`` = LEFT-RIGHT, ``-1`` = TOP-BOTTOM).
        swap_rule: allow the second player, as their first turn, to :meth:`swap`.
    """

    def __init__(self, size: int, first_player: int = 1, swap_rule: bool = False) -> None:
        if size < 1:
            raise ValueError("size must be >= 1")
        if first_player not in (1, -1):
            raise ValueError("first_player must be 1 or -1")
        self.size = size
        self.first_player = first_player
        self.board: Board = empty_board(size)
        self.to_move = first_player
        self.moves: list[tuple[int, int]] = []  # (player, action)
        self.winner = 0
        self.swap_rule = swap_rule
        self.swapped = False
        self._ufs = {1: UnionFind(size), -1: UnionFind(size)}

    @property
    def is_over(self) -> bool:
        """True once a player has connected their edges."""
        return self.winner != 0

    def legal_actions(self) -> list[int]:
        """Empty cells (none once the game is over)."""
        if self.is_over:
            return []
        n = self.size
        return [r * n + c for r in range(n) for c in range(n) if self.board[r][c] == 0]

    def can_swap(self) -> bool:
        """True if the side to move may swap now (swap rule on, exactly one move played)."""
        return self.swap_rule and len(self.moves) == 1 and not self.is_over

    def swap(self) -> None:
        """Take over the opening stone.

        The first player's stone at ``(r, c)`` becomes a stone of the swapping colour at
        ``(c, r)``: the mirror image under ``-board.T``, so the swapper inherits exactly the
        position the opener had. Colours stay with their players; the opener moves next.
        """
        if not self.can_swap():
            raise IllegalMoveError("swap is only allowed as the second player's first turn")
        opener, action = self.moves[0]
        n = self.size
        row, col = divmod(action, n)
        swapper = -opener
        self.board[row][col] = 0
        self.board[col][row] = swapper
        self._ufs = {1: build_uf(self.board, 1), -1: build_uf(self.board, -1)}
        self.moves.append((swapper, col * n + row))
        self.swapped = True
        self.to_move = opener
        # No win check needed: a swap happens after exactly one stone, and a single
        # stone only wins on a 1x1 board, where the opening move already ended the game.

    def play(self, action: int) -> int:
        """Place a stone for the side to move. Returns the winner (0 if none yet)."""
        if self.is_over:
            raise IllegalMoveError("the game is over")
        n = self.size
        if not isinstance(action, int) or not 0 <= action < n * n:
            raise IllegalMoveError(f"action {action!r} is off the board")
        row, col = divmod(action, n)
        if self.board[row][col] != 0:
            raise IllegalMoveError(f"cell ({row}, {col}) is occupied")
        player = self.to_move
        self.board[row][col] = player
        self.moves.append((player, action))
        if apply_move(self._ufs[player], self.board, player, row, col):
            self.winner = player
        self.to_move = -player
        return self.winner


@dataclass
class GameRecord:
    """Result of one finished game between agents ``a`` and ``b``."""

    size: int
    a_player: int
    first_player: int
    winner: int
    moves: list[int] = field(default_factory=list)
    a_time: float = 0.0
    b_time: float = 0.0
    swapped: bool = False

    @property
    def a_won(self) -> bool:
        """True if agent ``a`` won."""
        return self.winner == self.a_player


def play_game(
    agent_a: Player,
    agent_b: Player,
    size: int,
    a_player: int = 1,
    first_player: int = 1,
    swap_rule: bool = False,
) -> GameRecord:
    """Play a full game; ``agent_a`` plays colour ``a_player``.

    With ``swap_rule`` the second player is asked ``decide_swap(board, player)`` after
    the opening move (agents without that method never swap).
    """
    game = HexGame(size, first_player, swap_rule=swap_rule)
    agents = {a_player: agent_a, -a_player: agent_b}
    spent = {a_player: 0.0, -a_player: 0.0}
    while not game.is_over:
        player = game.to_move
        t0 = time.perf_counter()
        if game.can_swap() and _wants_swap(agents[player], [r[:] for r in game.board], player):
            game.swap()
        else:
            game.play(agents[player].select_move(game.board, player))
        spent[player] += time.perf_counter() - t0
    return GameRecord(
        size=size,
        a_player=a_player,
        first_player=first_player,
        winner=game.winner,
        moves=[a for _, a in game.moves],
        a_time=spent[a_player],
        b_time=spent[-a_player],
        swapped=game.swapped,
    )
