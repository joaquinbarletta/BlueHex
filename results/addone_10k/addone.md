### Add-one (10000 iterations/move)

_Generated 2026-12-21T03:02:04+00:00 in 9353.9 s with `games_per_matchup=200`, `iterations_per_move=10000`, `seed=0`, `workers=14`, `matchups=['pure + RAVE vs pure MCTS @7 swap=False', 'pure + tactics vs pure MCTS @7 swap=False', 'pure + ordering vs pure MCTS @7 swap=False']` on 16 logical CPUs, Python 3.11.2, AC power: True._

| Board | Swap | Agent A | Agent B | Games | A win rate | 95% CI (Wilson) | A wins moving 1st | A wins moving 2nd | First-mover win rate | Swaps | Mean moves |
|---|---|---|---|---:|---:|---|---:|---:|---:|---:|---:|
| 7×7 | no | pure + RAVE | pure MCTS | 200 | 46.5% | 39.7% – 53.4% | 84/100 | 9/100 | 87.5% | 0 | 13.7 |
| 7×7 | no | pure + tactics | pure MCTS | 200 | 39.5% | 33.0% – 46.4% | 73/100 | 6/100 | 83.5% | 0 | 14.3 |
| 7×7 | no | pure + ordering | pure MCTS | 200 | 56.5% | 49.6% – 63.2% | 79/100 | 34/100 | 72.5% | 0 | 14.8 |
