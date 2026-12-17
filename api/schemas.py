"""Request/response models and their validation rules."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, StrictInt, field_validator, model_validator

MIN_SIZE, MAX_SIZE = 3, 13
PlayerValue = Literal[1, -1]


def check_board(board: list[list[int]]) -> list[list[int]]:
    """Square, ``MIN_SIZE..MAX_SIZE``, values in ``{-1, 0, 1}``."""
    size = len(board)
    if not MIN_SIZE <= size <= MAX_SIZE:
        raise ValueError(f"board size must be between {MIN_SIZE} and {MAX_SIZE}")
    if any(len(row) != size for row in board):
        raise ValueError("board must be square")
    if any(v not in (-1, 0, 1) for row in board for v in row):
        raise ValueError("cell values must be -1, 0 or 1")
    return board


class MoveRequest(BaseModel):
    """Stateless move request."""

    board: list[list[StrictInt]] = Field(
        description="size x size grid: 1 = red (LEFT-RIGHT), -1 = blue (TOP-BOTTOM), 0 = empty",
        examples=[[[0, 0, 0], [0, 1, 0], [0, 0, 0]]],
    )
    player: PlayerValue = Field(description="colour to move: 1 (red) or -1 (blue)")
    time_budget: float | None = Field(
        default=None, gt=0, le=5, description="agent think time in seconds (max 5)"
    )

    _check_board = field_validator("board")(check_board)

    @model_validator(mode="after")
    def _turn_consistent(self) -> MoveRequest:
        mine = sum(v == self.player for row in self.board for v in row)
        theirs = sum(v == -self.player for row in self.board for v in row)
        # Whoever moved first has at most one stone more than the other.
        if theirs - mine not in (0, 1):
            raise ValueError(
                f"stone counts ({mine} for player {self.player}, {theirs} for the opponent) "
                "are inconsistent with it being this player's turn"
            )
        return self


class MoveResponse(BaseModel):
    """Agent's chosen move."""

    action: int = Field(description="row * size + col")
    row: int
    col: int
    iterations: int = Field(description="MCTS iterations (0 if a tactic decided)")
    elapsed_ms: float
    source: str = Field(description="win | block | bridge | mcts | fallback")


class GameCreate(BaseModel):
    """New human-vs-agent game."""

    size: int = Field(default=7, ge=MIN_SIZE, le=MAX_SIZE)
    human_player: PlayerValue = Field(default=1, description="1 = red, -1 = blue")
    first_player: PlayerValue = Field(default=1, description="colour that moves first")
    agent_time_budget: float = Field(default=1.0, gt=0, le=5)


class HumanMove(BaseModel):
    """A human move (0-based)."""

    row: StrictInt = Field(ge=0)
    col: StrictInt = Field(ge=0)


class MoveOut(BaseModel):
    """A move in the game history."""

    ply: int
    player: int
    row: int
    col: int
    by: Literal["human", "agent"]
    iterations: int | None = None
    elapsed_ms: float | None = None


class GameState(BaseModel):
    """Full state of a persisted game."""

    id: str
    size: int
    human_player: int
    agent_player: int
    first_player: int
    agent_time_budget: float
    board: list[list[int]]
    moves: list[MoveOut]
    to_move: int | None = Field(description="colour to move, null once the game is over")
    winner: int = Field(description="0 while in progress, else the winning colour")
    status: Literal["in_progress", "human_won", "agent_won"]
