### Tactics split (10000 iterations/move)

_Generated 2026-12-21T03:24:14+00:00 in 1329.7 s with `games_per_matchup=200`, `iterations_per_move=10000`, `seed=0`, `workers=14`, `matchups=['pure + save_bridge only vs pure MCTS @7 swap=False', 'pure + win/block in 1 only vs pure MCTS @7 swap=False']` on 16 logical CPUs, Python 3.11.2, AC power: True._

| Board | Swap | Agent A | Agent B | Games | A win rate | 95% CI (Wilson) | A wins moving 1st | A wins moving 2nd | First-mover win rate | Swaps | Mean moves |
|---|---|---|---|---:|---:|---|---:|---:|---:|---:|---:|
| 7×7 | no | pure + save_bridge only | pure MCTS | 200 | 38.0% | 31.6% – 44.9% | 74/100 | 2/100 | 86.0% | 0 | 14.4 |
| 7×7 | no | pure + win/block in 1 only | pure MCTS | 200 | 49.0% | 42.2% – 55.9% | 70/100 | 28/100 | 71.0% | 0 | 14.9 |
