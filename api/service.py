"""Game logic on top of the database: create games, apply moves, ask the agent."""

from __future__ import annotations

import asyncio
import uuid
from concurrent.futures import Executor
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload
from starlette.concurrency import run_in_threadpool

from api.models import Game, Move
from api.schemas import GameCreate, GameState, MoveOut
from api.settings import Settings
from bluehex.agent import AgentConfig, BlueHexAgent, MoveResult
from bluehex.board import Board
from bluehex.game import HexGame


class NotFoundError(Exception):
    """Game id does not exist (404)."""


class ConflictError(Exception):
    """Request conflicts with the game state (409)."""


class BadMoveError(Exception):
    """Move is malformed for this game (400)."""


def compute_move(board: Board, player: int, config: AgentConfig) -> MoveResult:
    """Pure function (picklable) so it can run in a thread or a process pool."""
    return BlueHexAgent(config).search(board, player)


@dataclass
class AgentRunner:
    """Runs the CPU-bound search outside the event loop."""

    settings: Settings
    process_pool: Executor | None = None

    def config(self, time_budget: float | None) -> AgentConfig:
        budget = min(
            time_budget or self.settings.default_time_budget, self.settings.max_time_budget
        )
        return AgentConfig(time_budget=budget, max_iterations=self.settings.max_iterations)

    async def move(self, board: Board, player: int, time_budget: float | None) -> MoveResult:
        cfg = self.config(time_budget)
        if self.process_pool is not None:
            loop = asyncio.get_running_loop()
            return await loop.run_in_executor(self.process_pool, compute_move, board, player, cfg)
        return await run_in_threadpool(compute_move, board, player, cfg)


# --------------------------------------------------------------------------- helpers
def replay(game: Game) -> HexGame:
    """Rebuild the engine state from the stored moves."""
    engine = HexGame(game.size, game.first_player)
    for move in game.moves:
        engine.play(move.row * game.size + move.col)
    return engine


def to_state(game: Game, engine: HexGame | None = None) -> GameState:
    """Serialise a game."""
    engine = engine or replay(game)
    status = "in_progress"
    if engine.winner:
        status = "human_won" if engine.winner == game.human_player else "agent_won"
    return GameState(
        id=game.id,
        size=game.size,
        human_player=game.human_player,
        agent_player=-game.human_player,
        first_player=game.first_player,
        agent_time_budget=game.agent_time_budget,
        board=engine.board,
        moves=[
            MoveOut(
                ply=m.ply,
                player=m.player,
                row=m.row,
                col=m.col,
                by="agent" if m.by_agent else "human",
                iterations=m.iterations,
                elapsed_ms=m.elapsed_ms,
            )
            for m in game.moves
        ],
        to_move=None if engine.is_over else engine.to_move,
        winner=engine.winner,
        status=status,
    )


def _record(game: Game, engine: HexGame, row: int, col: int, result: MoveResult | None) -> None:
    player = engine.to_move
    engine.play(row * game.size + col)
    game.moves.append(
        Move(
            ply=len(engine.moves) - 1,
            player=player,
            row=row,
            col=col,
            by_agent=result is not None,
            iterations=result.iterations if result else None,
            elapsed_ms=round(result.elapsed * 1000, 2) if result else None,
        )
    )
    game.to_move = engine.to_move
    game.winner = engine.winner


async def _agent_reply(game: Game, engine: HexGame, runner: AgentRunner) -> None:
    result = await runner.move(
        [row[:] for row in engine.board], engine.to_move, game.agent_time_budget
    )
    _record(game, engine, result.row, result.col, result)


def _load(session: Session, game_id: str) -> Game:
    game = session.scalars(
        select(Game).where(Game.id == game_id).options(selectinload(Game.moves))
    ).first()
    if game is None:
        raise NotFoundError(game_id)
    return game


def _commit(session: Session) -> None:
    try:
        session.commit()
    except IntegrityError as exc:  # concurrent move on the same game
        session.rollback()
        raise ConflictError("the game was modified concurrently; reload it") from exc


# --------------------------------------------------------------------------- use cases
async def create_game(session: Session, data: GameCreate, runner: AgentRunner) -> GameState:
    """Create a game; if the agent moves first, its move is included."""
    game = Game(
        id=str(uuid.uuid4()),
        size=data.size,
        human_player=data.human_player,
        first_player=data.first_player,
        agent_time_budget=data.agent_time_budget,
        to_move=data.first_player,
        winner=0,
    )
    engine = HexGame(data.size, data.first_player)
    if data.first_player != data.human_player:
        await _agent_reply(game, engine, runner)
    session.add(game)
    _commit(session)
    return to_state(game, engine)


def get_game(session: Session, game_id: str) -> GameState:
    """Current state of a game."""
    return to_state(_load(session, game_id))


async def play_human_move(
    session: Session, game_id: str, row: int, col: int, runner: AgentRunner
) -> GameState:
    """Validate and apply a human move, then the agent's reply (unless the game ended)."""
    game = _load(session, game_id)
    engine = replay(game)
    if engine.is_over:
        raise ConflictError("the game is already over")
    if engine.to_move != game.human_player:  # pragma: no cover - defensive
        raise ConflictError("it is not the human's turn")
    if not (row < game.size and col < game.size):
        raise BadMoveError(f"({row}, {col}) is off the {game.size}x{game.size} board")
    if engine.board[row][col] != 0:
        raise ConflictError(f"cell ({row}, {col}) is occupied")

    _record(game, engine, row, col, None)
    if not engine.is_over:
        await _agent_reply(game, engine, runner)
    _commit(session)
    return to_state(game, engine)
