### Full agent without save_bridge (10000 iterations/move)

_Generated 2026-12-21T14:51:23+00:00 in 665.6 s with `games_per_matchup=200`, `iterations_per_move=10000`, `seed=0`, `workers=14`, `matchups=['full, no save_bridge vs pure MCTS @7 swap=False']` on 16 logical CPUs, Python 3.11.2, AC power at start / end: False / False._

| Board | Swap | Agent A | Agent B | Games | A win rate | 95% CI (Wilson) | A wins moving 1st | A wins moving 2nd | First-mover win rate | Swaps | Mean moves |
|---|---|---|---|---:|---:|---|---:|---:|---:|---:|---:|
| 7×7 | no | full, no save_bridge | pure MCTS | 200 | 41.0% | 34.4% – 47.9% | 73/100 | 9/100 | 82.0% | 0 | 14.0 |
