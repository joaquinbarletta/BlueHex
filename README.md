# BlueHex

by Joaquín Barletta

[![CI](https://github.com/joaquinbarletta/bluehex/actions/workflows/ci.yml/badge.svg)](https://github.com/joaquinbarletta/bluehex/actions/workflows/ci.yml)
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
- 451 tests and 98% coverage. A move-by-move equivalence test against the original
  implementation, kept in [`legacy/agent.py`](legacy/agent.py), guards the refactor and
  runs in CI.
- Benchmarks with Wilson confidence intervals: ablation over four seeds, scaling with
  thinking time, candidate filtering, the swap rule, an exploration-constant sweep and
  Union-Find throughput. Every number below comes from a run saved in [`results/`](results/).
- REST API: SQLAlchemy 2.0 + Alembic, SQLite for development and Postgres in Docker or
  production. The search runs off the event loop.

---

## Quickstart

```bash
git clone https://github.com/joaquinbarletta/bluehex.git && cd bluehex
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -e ".[api,dev]"
```

**Play in the terminal**

```bash
bluehex play --size 7 --time 2 --human-color red
```

A real session, after typing `d4`:

```
Agent is thinking...
Agent plays e4 (mcts, 10435 iterations, 2.0s)
      a b c d e f g
      B B B B B B B
 1 R| . . . . . . . |R
  2 R| . . . . . . . |R
   3 R| . . . . . . . |R
    4 R| . . . R b . . |R
     5 R| . . . . . . . |R
      6 R| . . . . . . . |R
       7 R| . . . . . . . |R
            B B B B B B B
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
# {"action":13,"row":2,"col":3,"iterations":8186,"elapsed_ms":1000.94,"source":"mcts"}
```

**Tests and benchmarks**

```bash
pytest --cov=bluehex --cov=api          # 451 tests
ruff check . && ruff format --check .
bluehex bench --quick                   # about 30 s smoke run, written to results/quick/
bluehex bench                           # full suite (see results/*_meta.json for exact parameters)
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
answer intrusions immediately and to add bridge cells to the candidate set. The
immediate reply can be switched off on its own with `tactic_save_bridge=False`, and
win/block-in-1 with `tactic_win_block=False` (see Results, section 3).

### Candidate filter

The tree does not expand every empty cell. Candidates are the empty cells next to any
stone, plus the player's own bridge cells; on an empty board, only the centre. This
applies to every MCTS variant here, pure MCTS included, and can be switched off with
`AgentConfig(use_candidate_filtering=False)`. Results section 4 measures its effect.

### Playing either colour: canonicalisation

The search is written once, for player `+1` (LEFT↔RIGHT). To play as `-1`, the agent
searches on `board' = -boardᵀ`. Transposing swaps the axes, so the TOP↕BOTTOM goal
becomes LEFT↔RIGHT, and negating swaps stone ownership. The answer is mapped back with
`(r, c) → (c, r)`. This works because the hex neighbourhood is closed under transposition:
`(dr, dc) → (dc, dr)` maps the six directions `{(0,±1), (±1,0), (1,−1), (−1,1)}` onto
themselves. Tests check this property, check that winners swap correctly, and check that
`select_move(b, −1) == T(select_move(canon(b), +1))`.

### Swap rule (optional)

`HexGame(size, swap_rule=True)` lets the second player, on their first turn, take over
the opening stone instead of placing one. The stone is mirrored to `(col, row)` so that
it serves the swapper's direction, and the opener moves again. `BlueHexAgent.decide_swap`
searches the position as it is and the swapped position, and swaps when the swapped one
looks better. `play_game(..., swap_rule=True)` and `run_match(..., swap_rule=True)` use
it. The API and the terminal client do not offer it.

---

## Results

All numbers below come from benchmark runs saved in [`results/`](results/). Each run
records its exact command, parameters and machine in `*_meta.json`, and
[`results/README.md`](results/README.md) lists the commands. Setup: 7×7 board unless
noted, matches balanced across colour × who moves first, 95% Wilson confidence intervals.
**A result whose interval contains 50% is reported as "no significant difference"**, even
when the point estimate is not 50%. Machine: a 16-thread Windows laptop, Python 3.11. The
time-bounded runs (scaling, throughput) were measured on battery power; the
iteration-bounded runs do not depend on machine speed. See the caveats in
`results/README.md`.

### 1. Ablation at a fixed budget (1,000 iterations per move, 4 seeds × 200 games)

The main ablation was run with four base seeds (0, 1000, 2000, 3000), 200 games per
matchup and seed. Per-seed tables: [`results/seeds.md`](results/seeds.md).

| Full agent vs. | Seed 0 | Range over 4 seeds | Pooled (800 games) | 95% CI | Verdict |
|---|---:|---|---:|---|---|
| itself (mirror) | 50.5% | 49.0–52.5% | 50.4% | 46.9–53.8% | no significant difference (expected) |
| no RAVE | 74.0% | 69.0–74.0% | **70.5%** | 67.2–73.6% | full agent stronger |
| no tactics | 48.0% | 47.5–51.0% | 49.2% | 45.8–52.7% | no significant difference |
| Dijkstra ordering: `legacy` | 46.5% | 46.5–52.5% | 49.1% | 45.7–52.6% | no significant difference |
| Dijkstra ordering: `off` | 53.0% | 50.5–53.5% | 52.2% | 48.8–55.7% | no significant difference |
| pure MCTS (no RAVE, tactics or ordering) | 66.0% | 65.5–71.5% | **67.6%** | 64.3–70.8% | full agent stronger |
| random | 100% | 100% | 100% | 99.5–100% | full agent stronger |

![Ablation, seed 0](results/ablation.png)

*(Chart: seed 0 only.)*

- **The seeds agree.** Every verdict is the same for each of the four seeds. The
  standard deviation of the per-seed win rates is 1.3–2.7 percentage points, no larger
  than the 3.2–3.5 points that sampling noise alone predicts for 200 games.
- **RAVE is the component that matters at this budget**: about 70% against the same
  agent without RAVE.
- **Tactics and Dijkstra ordering: no significant difference.** The ordering result is
  expected: the search stops at the root until *every* root candidate has been expanded
  once, so the order only changes *when* a child is created, not *whether* it is. The bug
  fix (`fixed` vs. `legacy`) is correct but does not change playing strength here.
- **Moving first dominates 7×7 Hex.** In the seed-0 mirror match the first player wins
  85.5% of games. The median game in the ablation lasts 13–14 plies, and 13 is the
  shortest possible win on 7×7 ([`game_length.png`](results/game_length.png),
  [`analysis.md`](results/analysis.md) §4). Most of the signal therefore comes from the
  games where the stronger agent has to win *as the second player*.
- Runs are deterministic: the seed-0 ablation was run three times with identical results.

### 2. Does the agent play equally well as either colour?

The search is written for player `+1`, and player `-1` goes through canonicalisation
(see above). A bug there would make the agent weaker as `-1`. This is checked with a
deterministic test, not with win-rate statistics:
[`tests/test_colour_symmetry.py`](tests/test_colour_symmetry.py) plays a game, then plays
the mirrored game (colours and opener swapped, same seeds), and checks that every move is
the transpose of the original move and that the winner is the other colour. It passes for
the full agent (with and without the candidate filter), a
no-RAVE variant and pure MCTS, on 5×5 and 7×7. A deliberately broken
canonicalisation (transposing without negating) makes it fail. Since the agent's play as
`-1` is the exact mirror of its play as `+1`, any gap between colour-split win rates
(tabulated in [`analysis.md`](results/analysis.md) §1–2) is sampling noise, not colour
bias.

### 3. Scaling with thinking time (full agent vs. pure MCTS, 200 games per budget)

![Scaling](results/scaling.png)

| Time / move | Win rate vs. pure MCTS | 95% CI | Verdict |
|---:|---:|---|---|
| 0.1 s | **82.0%** | 76.1–86.7% | full agent stronger |
| 0.5 s | 64.0% | 57.1–70.3% | full agent stronger |
| 1.0 s | 52.5% | 45.6–59.3% | no significant difference |
| 2.0 s | **40.5%** | 33.9–47.4% | pure MCTS stronger |

The full agent's advantage **shrinks as the budget grows, and at 2 s it is significantly
worse than plain MCTS**. Follow-up runs to locate the cause:

| Check | Result | Source |
|---|---|---|
| Is the full agent just slower per iteration? | Partly: 5,050 vs. 5,818 iterations/s (0.87×). Too small to explain the drop on its own | [`throughput.md`](results/throughput.md) |
| Same gap at an equal *iteration* budget (10,000/move)? | Yes: **39.0%** (32.5–45.9%) vs. pure MCTS. So it is algorithmic, not speed | [`ablation_10k`](results/ablation_10k/ablation.md) |
| Is it RAVE? (full vs. no RAVE at 10,000) | 51.5% (44.6–58.3%): no significant difference. RAVE's 1,000-iteration advantage disappears | same |
| Is it the tactics? (full vs. no tactics at 10,000) | 49.0% (42.2–55.9%): no significant difference | [`ablation_10k_tactics`](results/ablation_10k_tactics/ablation.md) |
| Is it the candidate filter? | No. Removing it makes the full agent much weaker (section 4) | [`filter_10k`](results/filter_10k/filter.md) |
| Is it the bridge-saving tactic? (full without `save_bridge` at 10,000) | 41.0% (34.4–47.9%): still significantly worse than pure MCTS. It hurts pure MCTS (below), but does not explain this gap | [`nobridge_10k`](results/nobridge_10k/nobridge.md) |
| Is `PureMCTSAgent` a different MCTS? | No. It is `BlueHexAgent` with RAVE, tactics and ordering off: a test checks identical moves and statistics, and the two score 47.5% (40.7–54.4%) against each other at 10,000 iterations, no significant difference | [`core_10k`](results/core_10k/core.md), [`test_pure_core_equivalence.py`](tests/test_pure_core_equivalence.py) |

So **RAVE helps a lot when simulations are scarce (the classic RAVE result) and makes no
significant difference with many simulations.** Removing one component at a time from
the full agent did not explain the gap, so the components were also tested the other
way round: pure MCTS **plus one** component, against pure MCTS (10,000 iterations per
move, 200 games each, [`addone_10k`](results/addone_10k/addone.md),
[`tactics_split_10k`](results/tactics_split_10k/tactics_split.md)):

| Pure MCTS plus | Win rate vs. pure MCTS | 95% CI | Wins moving 1st | Wins moving 2nd | Verdict |
|---|---:|---|---:|---:|---|
| RAVE | 46.5% | 39.7–53.4% | 84/100 | 9/100 | no significant difference |
| Dijkstra ordering (`fixed`) | 56.5% | 49.6–63.2% | 79/100 | 34/100 | no significant difference |
| tactics (all) | **39.5%** | 33.0–46.4% | 73/100 | 6/100 | **worse** |
| tactics: `save_bridge` only | **38.0%** | 31.6–44.9% | 74/100 | 2/100 | **worse** |
| tactics: win or block in 1 only | 49.0% | 42.2–55.9% | 70/100 | 28/100 | no significant difference |

**Finding: at 10,000 iterations the bridge-saving tactic hurts pure MCTS.** It is the only
component whose addition makes pure MCTS significantly weaker (38.0%), and the
tactics' effect comes from it: win/block-in-1 on its own makes no significant
difference. `save_bridge` answers any intrusion into any of our bridges immediately,
without searching, so the opponent's intrusion forces a reply even when that bridge
does not matter or a better move exists. That mechanism is a hypothesis; the runs only
show the effect.

What this does **not** explain is the full agent's loss. Removing all tactics from the
full agent made no significant difference (49.0%, 42.2–55.9%, table above), and a
direct check, the full agent with only `save_bridge` switched off against pure MCTS,
still loses: **41.0%** (34.4–47.9%,
[`nobridge_10k`](results/nobridge_10k/nobridge.md)), against 39.0% with it. So
`save_bridge` hurts pure MCTS, but it is not what makes the full agent lose at 10,000
iterations. No single component, added or removed, accounts for that, which points to
interactions between components, untested here. No fix has been implemented. With
first-move win rates above 70% in every matchup here, results rest on second-player
wins.

### 4. Candidate filter at a high budget (10,000 iterations per move, 200 games)

Every MCTS variant in this project, pure MCTS included, expands only *candidate* cells:
empty cells next to any stone, plus the player's own bridge cells (on an empty board,
only the centre). `use_candidate_filtering=False` lets the tree expand every empty cell.
The hypothesis was that this hard pruning explains the loss to pure MCTS at high budgets.

| Matchup | A win rate | 95% CI | A wins moving 1st | A wins moving 2nd |
|---|---:|---|---:|---:|
| full agent **without** filter vs. pure MCTS | **17.5%** | 12.9–23.4% | 31/100 | 4/100 |
| pure MCTS **with** filter vs. pure MCTS without | **80.5%** | 74.5–85.4% | 96/100 | 65/100 |
| *reference:* full agent (with filter) vs. pure MCTS | 39.0% | 32.5–45.9% | | |

**The hypothesis is not supported.** Without the filter the full agent does worse
against pure MCTS (17.5% vs. 39.0%, non-overlapping intervals), and the filter is worth
80.5% to pure MCTS itself. At 10,000 iterations on 7×7 the filter clearly helps, so the
data does not show a trade-off between small and large budgets. Larger boards or budgets
were not tested.

### 5. Swap rule (1,000 iterations per move, 200 games per matchup)

`HexGame(swap_rule=True)` and `play_game(..., swap_rule=True)` enable the swap rule:
after the first move, the second player may take over the opening stone, which is
mirrored to `(col, row)` so that it serves the swapper's own direction; the opener then
moves again. The agent decides by searching both options (`decide_swap`).

| Board | Full agent vs. | No swap | 95% CI | With swap | 95% CI | Swaps taken |
|---|---|---:|---|---:|---|---:|
| 7×7 | itself (mirror) | 49.0% | 42.2–55.9% | 50.0% | 43.1–56.9% | 172/200 |
| 7×7 | no RAVE | 73.0% | 66.5–78.7% | 71.5% | 64.9–77.3% | 179/200 |
| 7×7 | pure MCTS | 71.5% | 64.9–77.3% | 65.5% | 58.7–71.7% | 173/200 |
| 9×9 | itself (mirror) | 45.0% | 38.3–51.9% | 52.5% | 45.6–59.3% | 122/200 |
| 9×9 | no RAVE | 84.5% | 78.8–88.9% | 84.5% | 78.8–88.9% | 120/200 |
| 9×9 | pure MCTS | 82.5% | 76.6–87.1% | 82.0% | 76.1–86.7% | 121/200 |

Mirror matches are "no significant difference" by construction. Opening advantage in the
mirror match ([`analysis.md`](results/analysis.md) §3; *effective first* = whoever ends up
owning the first stone, i.e. the swapper if a swap happened):

| Board | Opener wins, no swap | Opener wins, swap on | Effective first wins, swap on |
|---|---|---|---|
| 7×7 | 89.0% (83.9–92.6%) | 26.0% (20.4–32.5%) | 80.0% (73.9–85.0%) |
| 9×9 | 65.0% (58.2–71.3%) | 44.5% (37.8–51.4%) | 64.5% (57.7–70.8%) |

- **Swap does not significantly change the full agent's results** against any opponent:
  the no-swap and swap intervals overlap in every row, on both boards.
- **Swap moves the first-stone advantage to the swapper; it does not remove it.** In the
  mirror match the agent swaps 86% of the time on 7×7 and 61% on 9×9, and whoever owns the first stone
  still wins 80.0% (7×7) and 64.5% (9×9) of mirror games. One reason: the opener always
  plays the centre on an empty board (the filter allows nothing else), so it never offers
  a weaker opening that would not be worth swapping. A swap-aware opening is not
  implemented.
- With swap on, games are slightly longer (7×7 median 14–15 plies instead of 13–14; 9×9
  19–21 instead of 19).

### 6. Exploration constant C, with and without RAVE

Full agent at each C, with RAVE on or off, against pure MCTS at the default C = 1.0.

| C | RAVE on, 1,000 it. (200 games) | RAVE off, 1,000 it. (200 games) | RAVE on, 10,000 it. (100 games) | RAVE off, 10,000 it. (100 games) |
|---:|---|---|---|---|
| 0.3 | 71.0% (64.4–76.8%) | 48.0% (41.2–54.9%) n.s. | 51.0% (41.3–60.6%) n.s. | 43.0% (33.7–52.8%) n.s. |
| 0.5 | 69.5% (62.8–75.5%) | 48.0% (41.2–54.9%) n.s. | 51.0% (41.3–60.6%) n.s. | 44.0% (34.7–53.8%) n.s. |
| 1.0 | 71.5% (64.9–77.3%) | 46.5% (39.7–53.4%) n.s. | 43.0% (33.7–52.8%) n.s. | 31.0% (22.8–40.6%) |
| 1.4 | 62.0% (55.1–68.4%) | 38.5% (32.0–45.4%) | 39.0% (30.0–48.8%) | 35.0% (26.4–44.7%) |

*n.s. = no significant difference from 50%.*

- **Within each column the intervals overlap, so neither run identifies a best C.** The
  10,000-iteration run, with 100 games per cell, is exploratory: its point estimates are
  higher for C ≤ 0.5, but the intervals overlap and no value is picked from it.
- What holds at 1,000 iterations: with RAVE, every C tested beats pure MCTS; without
  RAVE, no C does, and C = 1.4 is significantly worse.
- The C = 1.0, RAVE-on cell at 10,000 iterations (43.0%, 100 games) is the same matchup
  as the 39.0% in section 3 with different games, and the two intervals overlap.

![C sweep at 1,000 iterations](results/cexplore_1k/cexplore.png)

### 7. Incremental vs. rebuilt Union-Find (iterations per second, 2 s searches, 5 positions per size)

![Union-Find throughput](results/perf.png)

| Board | Incremental UF | Rebuilt UF | Speed-up |
|---|---:|---:|---:|
| 5×5 | 8,068 | 3,130 | 2.6× |
| 7×7 | 4,880 | 924 | 5.3× |
| 9×9 | 3,301 | 376 | 8.8× |
| 11×11 | 2,363 | 165 | **14.3×** |

The slow variant runs the same search and picks exactly the same moves (a test checks
this), but recomputes connectivity from scratch at every state. The gap grows with board
size, as expected: O(α(n)) per move against O(n²) per state.

### Limitations

- **The candidate filter forces the opening into the centre, which defeats the swap
  rule.** On an empty board the filter admits only the centre cell, so the agent cannot
  choose any other first move. The swap rule exists to stop exactly that: an opener who
  knows the second player may take over the first stone should play a move that is
  roughly balanced, neither too strong (it gets swapped) nor too weak (it is kept and
  loses). An agent that can only open in the centre always offers the strongest opening,
  so the second player swaps almost every time (86% of mirror games on 7×7, 61% on
  9×9) and the first-stone advantage simply changes hands (section 5). A swap-aware
  agent would need to consider other first moves when the swap rule is on.
- Results are for 7×7 (and 9×9 for the swap rule) and at most 10,000 iterations per
  move.

### Open questions and future work

- **Why the full agent loses to pure MCTS at high budgets** (section 3). Still open.
  The cores are identical, and no single component explains it: adding RAVE, ordering
  or win/block-in-1 to pure MCTS makes no significant difference, adding `save_bridge`
  hurts, but removing `save_bridge` (or all tactics, or RAVE) from the full agent does
  not close the gap. Next: pairs of components (for example pure + RAVE + ordering),
  and tuning RAVE's `K`.
- **A conditional bridge-saving tactic** (not implemented), for example replying only
  when the bridge lies on the shortest Dijkstra path, since the unconditional reply
  hurts pure MCTS at 10,000 iterations.
- **Progressive widening** (not implemented): admit candidate moves gradually, ordered by
  the Dijkstra score, instead of the current hard filter. The filter helps at every
  budget tested here, so this is aimed at larger boards, where a fixed neighbourhood
  could exclude good moves.
- **A swap-aware opening**, so that the opener does not always hand over the centre (see
  Limitations).
- More games for the 10,000-iteration C sweep, and boards larger
  than 9×9.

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
`DATABASE_URL` (default `sqlite:///./bluehex.db`; `postgres://…` URLs are accepted),
`BLUEHEX_MAX_TIME_BUDGET` (5), `BLUEHEX_DEFAULT_TIME_BUDGET` (1),
`BLUEHEX_MAX_ITERATIONS` (fixed iteration budget, used by the tests),
`BLUEHEX_EXECUTOR` (`thread` | `process`), `BLUEHEX_RUN_MIGRATIONS` (true),
`BLUEHEX_CORS_ORIGINS`.

Deployment to Google Cloud Run (Artifact Registry + Neon or Cloud SQL):
[`docs/DEPLOY.md`](docs/DEPLOY.md).

---

## Repository layout and design decisions

```
src/bluehex/
  board.py        hex geometry, bridge patterns, candidates, canonicalisation, validation
  union_find.py   Union-Find, incremental apply_move, winner detection, win-in-1
  heuristics.py   Dijkstra distance and move score
  mcts.py         Node and MCTS (UCB1 + RAVE), overridable expand/simulate
  agent.py        BlueHexAgent, AgentConfig, MoveResult
  baselines.py    RandomAgent, PureMCTSAgent
  game.py         HexGame engine (optional swap rule), play_game
  arena.py        balanced, parallel matches with Wilson confidence intervals
  cli.py          `bluehex play` / `bluehex bench`
api/              FastAPI app, Pydantic schemas, SQLAlchemy models, game service, web board
migrations/       Alembic
benchmarks/       run_all.py (suite), analyze.py (per-game analysis), uf_rebuild.py (slow variant)
results/          CSV / Markdown / PNG and *_meta.json for every benchmark run
legacy/agent.py   the original course-assignment agent, unchanged except its class name
tests/            pytest suite (unit, property-style, equivalence, API)
docs/             DEPLOY.md, DEV_LOG.md
```

- **The original code is kept as a reference.** [`legacy/agent.py`](legacy/agent.py) is
  the agent as written for the *Fundamentos de IA* assignment, byte for byte, with one
  change: the class is renamed to `LegacyBlueHexAgent`. It is not part of the package and
  is excluded from linting. `tests/test_equivalence.py` plays it against `BlueHexAgent`
  (seeded RNG, fake clock, all features on, `dijkstra_ordering="legacy"`) and requires
  the same move in every position.
- **Seeded and budgeted.** Each agent owns a `random.Random(seed)`, and
  `max_iterations` replaces wall-clock time when set. With both set, games are exactly
  reproducible. The ablation was run three times and produced identical numbers.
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
  `run_in_threadpool`. `BLUEHEX_EXECUTOR=process` switches to a process pool, which gives
  real parallelism (threads are limited by the GIL).
- **Benchmark-only code stays out of the package.** The slow "rebuild Union-Find every
  state" variant lives in `benchmarks/`, and a test checks that it picks exactly the same
  moves as the real search.

---

## Development & use of AI tools

**What I wrote.** The original agent (`legacy/agent.py`) was my course project
for Fundamentos de IA at UdeSA: MCTS with RAVE, incremental Union-Find,
Dijkstra-based move ordering and bridge tactics. It is kept in the repo exactly
as submitted, except that the class was renamed to `LegacyBlueHexAgent`.

**What I delegated.** I used Claude Code to turn that file into this repo:
refactoring into modules, tests, the benchmark suite, the CLI, the FastAPI
service, Docker and CI. I gave it a phased spec, drafted with help from Claude
in chat, with explicit rules: commit after each phase, never report a number
that wasn't produced by an actual run, log its own mistakes in
`docs/DEV_LOG.md`, and ask before pushing or deploying. I used Claude in chat
as a second reviewer to question Claude Code's results and conclusions.

**How I validated it.**
- Equivalence tests (run in CI): with the same seed and iteration budget, the
  refactored agent plays exactly the same moves as my original code.
- A deterministic mirror test proves the player canonicalization is correct:
  a game played as −1 is the exact transpose of the same game played as +1.
- Every benchmark reports 95% confidence intervals, and any result whose
  interval includes 50% is labeled as not significant. The main ablation was
  repeated across four seeds; the other experiments used a single seed.

**What went wrong and how it was caught.**
- Code review found a bug in my original code: the Dijkstra move ordering was
  computed but never used, because expansion picked a random index. Fixed and
  measured; the effect on playing strength turned out to be negligible.
- Claude Code reported "three identical runs" as evidence of robustness. With
  fixed seeds that only shows determinism, so I had it rerun with new seeds.
- My hypothesis that candidate filtering explained the loss to pure MCTS at
  high budgets was tested and rejected: the filter actually helps.
- A suspected implementation mismatch between the agent and the pure MCTS
  baseline turned out to be my misreading of the result tables; a
  deterministic equivalence test settled it.
- I hypothesized that the forced bridge-saving tactic explained why the full
  agent loses to pure MCTS at high budgets. An add-one ablation confirmed it
  hurts on its own (pure MCTS drops to 38% at 10,000 iterations), but removing
  it from the full agent doesn't close the gap (41%), so the loss most likely
  comes from how the components interact. Left as an open question.
- While removing personal data from the git history, Claude Code reintroduced
  it in a log file; the verification I required (`git grep` over all commits)
  caught it. The full list of tool errors is in `docs/DEV_LOG.md`.

---

## License

[MIT](LICENSE)
