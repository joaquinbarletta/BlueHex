"""REST API tests against a temporary SQLite database (migrated with Alembic)."""

from __future__ import annotations

import os

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect

from api.db import run_migrations
from api.main import create_app
from api.settings import Settings, normalize_db_url


@pytest.fixture
def client(tmp_path):
    # CI also runs this file against Postgres by setting TEST_DATABASE_URL.
    url = os.environ.get("TEST_DATABASE_URL") or f"sqlite:///{tmp_path / 'test.db'}"
    settings = Settings(database_url=normalize_db_url(url), max_iterations=50)
    with TestClient(create_app(settings)) as c:
        yield c


def _empty(n: int) -> list[list[int]]:
    return [[0] * n for _ in range(n)]


# --------------------------------------------------------------------------- meta
def test_health(client) -> None:
    r = client.get("/health")
    assert r.status_code == 200 and r.json()["status"] == "ok"


def test_openapi_docs_available(client) -> None:
    assert client.get("/docs").status_code == 200
    paths = client.get("/openapi.json").json()["paths"]
    assert {"/v1/move", "/v1/games", "/v1/games/{game_id}", "/v1/games/{game_id}/moves"} <= set(
        paths
    )


def test_index_page(client) -> None:
    r = client.get("/")
    assert r.status_code == 200 and "text/html" in r.headers["content-type"]


# --------------------------------------------------------------------------- /v1/move
def test_move_returns_legal_move(client) -> None:
    board = _empty(5)
    board[2][2] = 1
    r = client.post("/v1/move", json={"board": board, "player": -1})
    assert r.status_code == 200, r.text
    body = r.json()
    assert board[body["row"]][body["col"]] == 0
    assert body["action"] == body["row"] * 5 + body["col"]
    assert body["iterations"] == 50 and body["source"] == "mcts"
    assert body["elapsed_ms"] >= 0


def test_move_wins_immediately(client) -> None:
    board = _empty(3)
    board[1][0] = board[1][1] = 1
    board[0][0] = board[2][2] = -1
    r = client.post("/v1/move", json={"board": board, "player": 1, "time_budget": 0.1})
    assert r.status_code == 200
    body = r.json()
    # (1, 2) and (0, 2) both complete the chain ((0, 2) is a hex neighbour of (1, 1)).
    assert body["source"] == "win" and (body["row"], body["col"]) in {(0, 2), (1, 2)}


@pytest.mark.parametrize(
    ("payload", "fragment"),
    [
        ({"board": _empty(2), "player": 1}, "between 3 and 13"),
        ({"board": _empty(14), "player": 1}, "between 3 and 13"),
        ({"board": [[0, 0, 0], [0, 0], [0, 0, 0]], "player": 1}, "square"),
        ({"board": [[0, 0, 0], [0, 2, 0], [0, 0, 0]], "player": 1}, "-1, 0 or 1"),
        ({"board": [[0, 0, 0], [0, 0.5, 0], [0, 0, 0]], "player": 1}, "integer"),
        ({"board": [[0, 0, 0], [0, True, 0], [0, 0, 0]], "player": 1}, "integer"),
        ({"board": _empty(3), "player": 2}, "player"),
        ({"board": _empty(3), "player": 1, "time_budget": 6}, "time_budget"),
        ({"board": _empty(3), "player": 1, "time_budget": 0}, "time_budget"),
        ({"board": [[1, 1, 0], [0, 0, 0], [0, 0, 0]], "player": 1}, "inconsistent"),
        ({"board": [[1, 0, 0], [0, 0, 0], [0, 0, 0]], "player": 1}, "inconsistent"),
        ({"player": 1}, "board"),
    ],
)
def test_move_validation_422(client, payload, fragment: str) -> None:
    r = client.post("/v1/move", json=payload)
    assert r.status_code == 422, r.text
    assert fragment in r.text


def test_move_on_finished_board_409(client) -> None:
    board = [[1, 1, 1], [-1, -1, 0], [0, 0, 0]]
    r = client.post("/v1/move", json={"board": board, "player": -1})
    assert r.status_code == 409 and "winner" in r.json()["detail"]


# --------------------------------------------------------------------------- games
def test_create_game_human_first(client) -> None:
    r = client.post("/v1/games", json={"size": 5, "human_player": 1, "agent_time_budget": 0.5})
    assert r.status_code == 201, r.text
    s = r.json()
    assert s["moves"] == [] and s["to_move"] == 1 and s["status"] == "in_progress"
    assert s["agent_player"] == -1 and s["board"] == _empty(5)


def test_create_game_agent_first_includes_its_move(client) -> None:
    r = client.post("/v1/games", json={"size": 5, "human_player": -1, "first_player": 1})
    s = r.json()
    assert r.status_code == 201
    assert len(s["moves"]) == 1 and s["moves"][0]["by"] == "agent"
    m = s["moves"][0]
    assert s["board"][m["row"]][m["col"]] == 1 and s["to_move"] == -1
    assert m["iterations"] == 50


def test_play_move_applies_human_and_agent(client) -> None:
    gid = client.post("/v1/games", json={"size": 5}).json()["id"]
    r = client.post(f"/v1/games/{gid}/moves", json={"row": 2, "col": 2})
    assert r.status_code == 200, r.text
    s = r.json()
    assert [m["by"] for m in s["moves"]] == ["human", "agent"]
    assert s["board"][2][2] == 1 and sum(v == -1 for row in s["board"] for v in row) == 1
    assert client.get(f"/v1/games/{gid}").json() == s


def test_full_game_until_someone_wins(client) -> None:
    gid = client.post("/v1/games", json={"size": 3, "human_player": -1, "first_player": -1}).json()[
        "id"
    ]
    state = client.get(f"/v1/games/{gid}").json()
    while state["status"] == "in_progress":
        empty = [(r, c) for r in range(3) for c in range(3) if state["board"][r][c] == 0]
        r = client.post(f"/v1/games/{gid}/moves", json={"row": empty[0][0], "col": empty[0][1]})
        assert r.status_code == 200
        state = r.json()
    assert state["winner"] in (1, -1) and state["to_move"] is None
    assert state["status"] == ("human_won" if state["winner"] == -1 else "agent_won")
    assert [m["ply"] for m in state["moves"]] == list(range(len(state["moves"])))
    r = client.post(f"/v1/games/{gid}/moves", json={"row": 0, "col": 0})
    assert r.status_code == 409 and "over" in r.json()["detail"]


def test_game_errors(client) -> None:
    assert client.get("/v1/games/nope").status_code == 404
    assert client.post("/v1/games/nope/moves", json={"row": 0, "col": 0}).status_code == 404
    gid = client.post("/v1/games", json={"size": 4}).json()["id"]
    assert client.post(f"/v1/games/{gid}/moves", json={"row": 4, "col": 0}).status_code == 400
    assert client.post(f"/v1/games/{gid}/moves", json={"row": -1, "col": 0}).status_code == 422
    assert client.post(f"/v1/games/{gid}/moves", json={"row": "a", "col": 0}).status_code == 422
    state = client.post(f"/v1/games/{gid}/moves", json={"row": 0, "col": 0}).json()
    agent = state["moves"][1]
    r = client.post(f"/v1/games/{gid}/moves", json={"row": agent["row"], "col": agent["col"]})
    assert r.status_code == 409 and "occupied" in r.json()["detail"]


@pytest.mark.parametrize(
    "payload",
    [{"size": 2}, {"size": 14}, {"human_player": 0}, {"agent_time_budget": 5.5}, {"size": "x"}],
)
def test_create_game_validation(client, payload) -> None:
    assert client.post("/v1/games", json=payload).status_code == 422


# --------------------------------------------------------------------------- infra
def test_process_pool_executor(tmp_path) -> None:
    settings = Settings(
        database_url=f"sqlite:///{tmp_path / 'p.db'}", max_iterations=30, executor="process"
    )
    with TestClient(create_app(settings)) as c:
        r = c.post("/v1/move", json={"board": _empty(4), "player": 1})
        assert r.status_code == 200 and r.json()["iterations"] == 30


def test_migrations_create_schema(tmp_path) -> None:
    url = f"sqlite:///{tmp_path / 'm.db'}"
    run_migrations(url)
    run_migrations(url)  # idempotent
    insp = inspect(create_engine(url))
    assert {"games", "moves", "alembic_version"} <= set(insp.get_table_names())
    uniques = insp.get_unique_constraints("moves")
    assert any(u["column_names"] == ["game_id", "ply"] for u in uniques)


def test_settings_from_env(monkeypatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgres://u:p@h:5432/db")
    monkeypatch.setenv("BLUEHEX_MAX_ITERATIONS", "77")
    monkeypatch.setenv("BLUEHEX_RUN_MIGRATIONS", "false")
    monkeypatch.setenv("BLUEHEX_CORS_ORIGINS", "https://a.dev, https://b.dev")
    s = Settings.from_env()
    assert s.database_url == "postgresql+psycopg://u:p@h:5432/db"
    assert s.max_iterations == 77 and s.run_migrations is False
    assert s.cors_origins == ["https://a.dev", "https://b.dev"]
    assert normalize_db_url("sqlite:///x.db") == "sqlite:///x.db"
