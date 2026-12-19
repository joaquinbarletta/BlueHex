### Candidate filtering (10000 iterations/move)

_Generated 2026-12-19T15:31:33+00:00 in 6197.8 s with `games_per_matchup=200`, `iterations_per_move=10000`, `seed=0`, `workers=14`, `matchups=['full, no filter vs pure MCTS @7 swap=False', 'pure MCTS (filter) vs pure MCTS, no filter @7 swap=False']` on 16 logical CPUs, Python 3.11.2, AC power: True._

| Board | Swap | Agent A | Agent B | Games | A win rate | 95% CI (Wilson) | A wins moving 1st | A wins moving 2nd | First-mover win rate | Swaps | Mean moves |
|---|---|---|---|---:|---:|---|---:|---:|---:|---:|---:|
| 7×7 | no | full, no filter | pure MCTS | 200 | 17.5% | 12.9% – 23.4% | 31/100 | 4/100 | 63.5% | 0 | 15.1 |
| 7×7 | no | pure MCTS (filter) | pure MCTS, no filter | 200 | 80.5% | 74.5% – 85.4% | 96/100 | 65/100 | 65.5% | 0 | 15.4 |
