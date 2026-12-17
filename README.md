# HexAI

[![CI](https://github.com/OWNER/hexai/actions/workflows/ci.yml/badge.svg)](https://github.com/OWNER/hexai/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.11%2B-blue)
![License: MIT](https://img.shields.io/badge/license-MIT-green)

A [Hex](https://en.wikipedia.org/wiki/Hex_(board_game)) agent built on **Monte Carlo Tree
Search with RAVE**, served through a **FastAPI** REST API with persisted games. It ships
with a terminal client, a browser board, reproducible benchmarks and a Docker/Cloud Run
setup.

![Playing against the agent in the browser](docs/screenshot.png)

**Highlights**

- MCTS (UCB1 + RAVE/AMAF), short-term tactics (win, block, bridge defence), Union-Find
  rollouts that check for a win in O(α(n)) per move, and a Dijkstra heuristic.
- Plays either colour, by mapping the board to a canonical form.
- 415 tests and 98% coverage. A move-by-move equivalence test against the original
  implementation guards the refactor.
- Benchmarks with Wilson confidence intervals: ablation, scaling with thinking time, and
  Union-Find throughput. Every number below comes from a run saved in [`results/`](results/).
- REST API: SQLAlchemy 2.0 + Alembic, SQLite for development and Postgres in Docker or
  production. The search runs off the event loop.

---

## Quickstart

```bash
git clone https://github.com/OWNER/hexai.git && cd hexai
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -e ".[api,dev]"
```

**Play in the terminal**

```bash
hexai play --size 7 --time 2 --human-color red
```

```
      a b c d e f g
      B B B B B B B
 1 R| . . . . . . . |R
  2 R| . . . . . . . |R
   3 R| . . . R . . . |R
    4 R| . . . b . . . |R
     5 R| . . . . . . . |R
      6 R| . . . . . . . |R
       7 R| . . . . . . . |R
            B B B B B B B
Agent plays d4 (mcts, 9312 iterations, 2.0s)
red >
```

Red (`R`, player `+1`) connects **left ↔ right**; Blue (`B`, player `-1`) connects
**top ↕ bottom**. Moves are typed as `c4` (column letter, row number); the last move is
shown in lowercase.

**Run the API with Docker** (API + Postgres):

```bash
docker compose up --build
# Board in the browser: http://localhost:8000   ·   OpenAPI docs: http://localhost:8000/docs
```

Or without Docker (SQLite): `uvicorn api.main:app --reload`, served on port 8000.

**Ask for a move**

```bash
curl -s -X POST localhost:8000/v1/move -H 'Content-Type: application/json' \
  -d '{"board": [[0,0,0,0,0],[0,0,0,0,0],[0,0,1,0,0],[0,0,0,0,0],[0,0,0,0,0]],
       "player": -1, "time_budget": 1.0}'
# {"action":13,"row":2,"col":3,"iterations":3954,"elapsed_ms":1000.4,"source":"mcts"}
```

**Tests and benchmarks**

```bash
pytest --cov=hexai --cov=api          # 415 tests
ruff check . && ruff format --check .
hexai bench --quick                   # about 30 s smoke run, written to results/quick/
hexai bench                           # full suite (see results/*_meta.json for exact parameters)
```

---

## How it works

### `select_move` at a glance

```mermaid
flowchart TD
    A["select_move(board, player)"] --> V{"valid board?<br/>square, values in {-1,0,1},<br/>no winner yet"}
    V -- no --> E[ValueError]
    V -- yes --> C{"player == -1?"}
    C -- yes --> T["canonicalise: board' = -boardᵀ<br/>(now we are +1, LEFT↔RIGHT)"]
    C -- no --> U
    T --> U["build Union-Find for both players"]
    U --> W{"win in 1?"}
    W -- yes --> R
    W -- no --> B{"opponent wins in 1?"}
    B -- yes, block --> R
    B -- no --> BR{"opponent intruded<br/>into one of our bridges?"}
    BR -- yes, reconnect --> R
    BR -- no --> RT["root candidates: empty cells next to any stone<br/>+ our bridge cells, sorted by Dijkstra score"]
    RT --> M["MCTS loop (time or iteration budget)<br/>select (UCB1+RAVE) → expand → random rollout with UF → backprop"]
    M --> BEST["most visited root child"]
    BEST --> R["action"]
    R --> X{"was canonicalised?"}
    X -- yes --> TT["map back: (r, c) → (c, r)"]
    X -- no --> OUT
    TT --> OUT["MoveResult(action, row, col, iterations, elapsed, source)"]
```

### MCTS + RAVE

Each iteration **selects** a path with UCB1, **expands** one untried move, plays a
**uniformly random rollout** to the end, and **backpropagates** the result. Plain UCB1
needs many visits per child before its estimates mean anything. **RAVE** (Rapid Action
Value Estimation, also called "all moves as first") also credits a move whenever it
appeared *anywhere later* in a rollout by the same player. In Hex a stone's value depends
little on when it was placed, so this extra signal is cheap and informative. The two
estimates are blended, and the RAVE weight fades as real visits accumulate:

$$
Q = (1-\beta)\,Q_{\text{UCB}} + \beta\,Q_{\text{RAVE}} + C\sqrt{\frac{\ln N}{n}}, \qquad
\beta = \sqrt{\frac{K}{3N + K}}
$$

with $K = 1000$ and $C = 1.0$ ($N$: parent visits, $n$: child visits).

### Incremental Union-Find

A rollout ends as soon as one player connects their two edges. Each player has a
Union-Find over the cells plus two virtual "edge" nodes, using path compression and union
by rank. Placing a stone unions it with its same-colour neighbours (and with an edge node
if it touches one). The game is won when the two edge nodes share a root. Each move costs
**O(α(n))**, instead of a BFS/DFS over the board. Tree nodes copy their parent's
structure and apply a single move, so no state rebuilds connectivity from scratch. The
benchmark below measures what this buys.

### Dijkstra heuristic

`dijkstra(board, player)` computes the fewest empty cells a player still needs to connect
their edges: own stones cost 0, empty cells cost 1, and opponent stones are walls. A
candidate move is scored as `opponent_distance − own_distance` after playing it. At the
root, the candidates are sorted by this score.

> **A bug fixed during the refactor.** The original code sorted the root candidates but
> then expanded a *random* index, so the ordering had no effect. In `fixed` mode the root
> now always expands its best remaining candidate first. The old behaviour is still
> available as `dijkstra_ordering="legacy"` so its effect can be measured (see Results).

### Bridges

A *bridge* is two stones that share exactly two empty neighbours (the *carrier*). If the
opponent takes one carrier cell, playing the other keeps the stones connected. The six
bridge patterns are generated from the hex directions, not hand-written. They are used to
answer intrusions immediately and to add bridge cells to the candidate set.

### Playing either colour: canonicalisation

The search is written once, for player `+1` (LEFT↔RIGHT). To play as `-1`, the agent
searches on `board' = -boardᵀ`. Transposing swaps the axes, so the TOP↕BOTTOM goal
becomes LEFT↔RIGHT, and negating swaps stone ownership. The answer is mapped back with
`(r, c) → (c, r)`. This works because the hex neighbourhood is closed under transposition:
`(dr, dc) → (dc, dr)` maps the six directions `{(0,±1), (±1,0), (1,−1), (−1,1)}` onto
themselves. Tests check this property, check that winners swap correctly, and check that
`select_move(b, −1) == T(select_move(canon(b), +1))`.

---

## Results

RESULTS_PLACEHOLDER

---

## API reference

Interactive docs at **`/docs`** (Swagger UI) and **`/redoc`**. Colours: `1` = red
(LEFT↔RIGHT), `-1` = blue (TOP↕BOTTOM). Rows and columns are 0-based, and
`action = row * size + col`.

| Method | Path | Body | Returns |
|---|---|---|---|
| `GET` | `/health` | – | `{status, version}` |
| `POST` | `/v1/move` | `{board, player, time_budget?}` | `{action, row, col, iterations, elapsed_ms, source}` |
| `POST` | `/v1/games` | `{size=7, human_player=1, first_player=1, agent_time_budget=1.0}` | game state (201). If the agent moves first, its move is already included |
| `POST` | `/v1/games/{id}/moves` | `{row, col}` | game state after the human move and the agent's reply |
| `GET` | `/v1/games/{id}` | – | game state |
| `GET` | `/` | – | browser board (SVG); `/?game={id}` resumes a game |

Game state: `{id, size, human_player, agent_player, first_player, agent_time_budget, board,
moves: [{ply, player, row, col, by, iterations, elapsed_ms}], to_move, winner, status}`,
where `status` is `in_progress`, `human_won` or `agent_won`.

**Validation and errors**

| Code | When |
|---|---|
| 422 | Schema errors: size outside 3–13, non-square board, values outside `{-1,0,1}` (non-integers and booleans are rejected), stone counts inconsistent with whose turn it is, `time_budget` outside (0, 5] |
| 400 | Move off the board of *that* game |
| 404 | Unknown game id |
| 409 | Game already over, occupied cell, board that already has a winner, or a concurrent move on the same game |

**Configuration** (environment variables, see [`.env.example`](.env.example)):
`DATABASE_URL` (default `sqlite:///./hexai.db`; `postgres://…` URLs are accepted),
`HEXAI_MAX_TIME_BUDGET` (5), `HEXAI_DEFAULT_TIME_BUDGET` (1),
`HEXAI_MAX_ITERATIONS` (fixed iteration budget, used by the tests),
`HEXAI_EXECUTOR` (`thread` | `process`), `HEXAI_RUN_MIGRATIONS` (true),
`HEXAI_CORS_ORIGINS`.

Deployment to Google Cloud Run (Artifact Registry + Neon or Cloud SQL):
[`docs/DEPLOY.md`](docs/DEPLOY.md).

---

## Repository layout and design decisions

```
src/hexai/
  board.py        hex geometry, bridge patterns, candidates, canonicalisation, validation
  union_find.py   Union-Find, incremental apply_move, winner detection, win-in-1
  heuristics.py   Dijkstra distance and move score
  mcts.py         Node and MCTS (UCB1 + RAVE), overridable expand/simulate
  agent.py        HexAgent, AgentConfig, MoveResult
  baselines.py    RandomAgent, PureMCTSAgent
  game.py         HexGame engine, play_game
  arena.py        balanced, parallel matches with Wilson confidence intervals
  cli.py          `hexai play` / `hexai bench`
api/              FastAPI app, Pydantic schemas, SQLAlchemy models, game service, web board
migrations/       Alembic
benchmarks/       run_all.py (suite) and uf_rebuild.py (slow variant, benchmark-only)
results/          CSV / Markdown / PNG and *_meta.json for every benchmark run
tests/            pytest suite (unit, property-style, equivalence, API)
docs/             DEPLOY.md, DEV_LOG.md
```

- **Seeded and budgeted.** Each agent owns a `random.Random(seed)`, and
  `max_iterations` replaces wall-clock time when set. With both set, games are exactly
  reproducible. The ablation was run twice and produced identical numbers.
- **Plain lists in the hot path.** Indexing a numpy array cell by cell is far slower than
  indexing `list[list[int]]`, so numpy arrays are accepted at the boundary and converted
  once.
- **Fair comparisons.** Matches cycle through all four combinations of
  {A plays red/blue} × {red/blue moves first}, because moving first is a large advantage
  in Hex. Each game has its own seeds, so results do not depend on the number of worker
  processes.
- **The board is derived, not stored.** The API keeps only the move list and rebuilds the
  board by replaying it, so there is one source of truth. A `UNIQUE(game_id, ply)`
  constraint turns two concurrent moves on the same game into a 409, so they cannot
  corrupt the state.
- **CPU-bound work stays off the event loop.** The search runs through
  `run_in_threadpool`. `HEXAI_EXECUTOR=process` switches to a process pool, which gives
  real parallelism (threads are limited by the GIL).
- **Benchmark-only code stays out of the package.** The slow "rebuild Union-Find every
  state" variant lives in `benchmarks/`, and a test checks that it picks exactly the same
  moves as the real search.

---

## Development & use of AI tools

> TODO(Joaco): write this section in your own words. Suggested structure:

### What I wrote

TODO(Joaco): the original algorithm, written for the *Fundamentos de IA* course
assignment: MCTS + RAVE, incremental Union-Find, Dijkstra ordering, bridge tactics. Why
those choices.

### What I delegated to Claude Code

TODO(Joaco): the refactor into modules, tests, baselines/arena/benchmarks, CLI, REST API,
persistence, Docker/CI and the deploy guide. How you scoped and reviewed the work
(phases, `PROGRESS.md`).

### How I validated it

TODO(Joaco): the move-by-move equivalence test against the original code (seeded RNG and
a fake clock), the property tests (Hex has no draws; incremental UF == UF rebuilt from
scratch), the 98% coverage, the reproducible benchmarks with confidence intervals, and the
end-to-end `docker compose` check.

### Mistakes I caught

TODO(Joaco): pick from [`docs/DEV_LOG.md`](docs/DEV_LOG.md), for example the Wilson
interval float edge case that crashed the full benchmark run, or the
`from __future__ import annotations` + FastAPI dependency issue.

---

## License

[MIT](LICENSE)
