"""FastAPI application.

No ``from __future__ import annotations`` here: FastAPI must evaluate the dependency
aliases defined inside :func:`create_app`, which string annotations would hide.
"""

from collections.abc import AsyncIterator, Iterator
from concurrent.futures import ProcessPoolExecutor
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from sqlalchemy.orm import Session, sessionmaker

from api import service
from api.db import make_engine, run_migrations
from api.schemas import GameCreate, GameState, HumanMove, MoveRequest, MoveResponse
from api.settings import Settings
from bluehex import __version__
from bluehex.union_find import winner

STATIC_DIR = Path(__file__).resolve().parent / "static"

ERRORS = {
    400: {"description": "Move is off the board"},
    404: {"description": "Game not found"},
    409: {"description": "Game over, cell occupied or concurrent modification"},
}


def create_app(settings: Settings | None = None) -> FastAPI:
    """Application factory (tests pass their own settings)."""
    settings = settings or Settings.from_env()
    engine = make_engine(settings.database_url)
    session_factory = sessionmaker(engine, expire_on_commit=False)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        if settings.run_migrations:
            run_migrations(settings.database_url)
        pool = ProcessPoolExecutor() if settings.executor == "process" else None
        app.state.runner = service.AgentRunner(settings, pool)
        try:
            yield
        finally:
            if pool is not None:
                pool.shutdown(cancel_futures=True)
            engine.dispose()

    app = FastAPI(
        title="BlueHex",
        version=__version__,
        summary="Hex-playing agent (MCTS + RAVE) as a service.",
        description=(
            "Colours: `1` = red, connects LEFT-RIGHT; `-1` = blue, connects TOP-BOTTOM. "
            "Actions are `row * size + col`; rows and columns are 0-based."
        ),
        lifespan=lifespan,
    )
    if settings.cors_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=settings.cors_origins,
            allow_methods=["GET", "POST"],
            allow_headers=["*"],
        )

    def get_session() -> Iterator[Session]:
        with session_factory() as session:
            yield session

    def get_runner(request: Request) -> service.AgentRunner:
        return request.app.state.runner

    SessionDep = Annotated[Session, Depends(get_session)]  # noqa: N806
    RunnerDep = Annotated[service.AgentRunner, Depends(get_runner)]  # noqa: N806

    def _error(code: int, exc: Exception) -> JSONResponse:
        return JSONResponse(
            status_code=code, content={"detail": str(exc) or exc.__class__.__name__}
        )

    @app.exception_handler(service.NotFoundError)
    async def _not_found(_: Request, exc: service.NotFoundError) -> JSONResponse:
        return _error(404, Exception(f"game {exc} not found"))

    @app.exception_handler(service.ConflictError)
    async def _conflict(_: Request, exc: service.ConflictError) -> JSONResponse:
        return _error(409, exc)

    @app.exception_handler(service.BadMoveError)
    async def _bad_move(_: Request, exc: service.BadMoveError) -> JSONResponse:
        return _error(400, exc)

    @app.get("/health", tags=["meta"])
    def health() -> dict[str, str]:
        """Liveness probe."""
        return {"status": "ok", "version": __version__}

    @app.get("/", include_in_schema=False)
    def index() -> FileResponse:
        return FileResponse(STATIC_DIR / "index.html")

    @app.post(
        "/v1/move",
        response_model=MoveResponse,
        tags=["agent"],
        responses={409: {"description": "The board already has a winner"}},
    )
    async def move(body: MoveRequest, runner: RunnerDep) -> MoveResponse:
        """Stateless: return the agent's move for ``player`` on ``board``."""
        if winner(body.board) != 0:
            raise service.ConflictError("the board already has a winner")
        result = await runner.move(body.board, body.player, body.time_budget)
        return MoveResponse(
            action=result.action,
            row=result.row,
            col=result.col,
            iterations=result.iterations,
            elapsed_ms=round(result.elapsed * 1000, 2),
            source=result.source,
        )

    @app.post(
        "/v1/games",
        response_model=GameState,
        status_code=status.HTTP_201_CREATED,
        tags=["games"],
    )
    async def create_game(body: GameCreate, session: SessionDep, runner: RunnerDep) -> GameState:
        """Start a game. If the agent moves first, the response already includes its move."""
        return await service.create_game(session, body, runner)

    @app.get("/v1/games/{game_id}", response_model=GameState, tags=["games"], responses=ERRORS)
    def get_game(game_id: str, session: SessionDep) -> GameState:
        """Board, move history, side to move and winner."""
        return service.get_game(session, game_id)

    @app.post(
        "/v1/games/{game_id}/moves", response_model=GameState, tags=["games"], responses=ERRORS
    )
    async def play(
        game_id: str, body: HumanMove, session: SessionDep, runner: RunnerDep
    ) -> GameState:
        """Apply the human move and, unless it ended the game, the agent's reply."""
        return await service.play_human_move(session, game_id, body.row, body.col, runner)

    return app


app = create_app()
