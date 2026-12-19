### Swap rule (1000 iterations/move)

_Generated 2026-12-19T16:17:13+00:00 in 1414.3 s with `games_per_matchup=200`, `iterations_per_move=1000`, `seed=0`, `workers=14`, `matchups=['full vs full (mirror) @7 swap=False', 'full vs no RAVE @7 swap=False', 'full vs pure MCTS @7 swap=False', 'full vs full (mirror) @7 swap=True', 'full vs no RAVE @7 swap=True', 'full vs pure MCTS @7 swap=True', 'full vs full (mirror) @9 swap=False', 'full vs no RAVE @9 swap=False', 'full vs pure MCTS @9 swap=False', 'full vs full (mirror) @9 swap=True', 'full vs no RAVE @9 swap=True', 'full vs pure MCTS @9 swap=True']` on 16 logical CPUs, Python 3.11.2, AC power: True._

| Board | Swap | Agent A | Agent B | Games | A win rate | 95% CI (Wilson) | A wins moving 1st | A wins moving 2nd | First-mover win rate | Swaps | Mean moves |
|---|---|---|---|---:|---:|---|---:|---:|---:|---:|---:|
| 7×7 | no | full | full (mirror) | 200 | 49.0% | 42.2% – 55.9% | 88/100 | 10/100 | 89.0% | 0 | 13.7 |
| 7×7 | no | full | no RAVE | 200 | 73.0% | 66.5% – 78.7% | 88/100 | 58/100 | 65.0% | 0 | 14.6 |
| 7×7 | no | full | pure MCTS | 200 | 71.5% | 64.9% – 77.3% | 84/100 | 59/100 | 62.5% | 0 | 14.6 |
| 7×7 | yes | full | full (mirror) | 200 | 50.0% | 43.1% – 56.9% | 26/100 | 74/100 | 26.0% | 172 | 14.8 |
| 7×7 | yes | full | no RAVE | 200 | 71.5% | 64.9% – 77.3% | 57/100 | 86/100 | 35.5% | 179 | 15.5 |
| 7×7 | yes | full | pure MCTS | 200 | 65.5% | 58.7% – 71.7% | 54/100 | 77/100 | 38.5% | 173 | 16.1 |
| 9×9 | no | full | full (mirror) | 200 | 45.0% | 38.3% – 51.9% | 60/100 | 30/100 | 65.0% | 0 | 19.9 |
| 9×9 | no | full | no RAVE | 200 | 84.5% | 78.8% – 88.9% | 91/100 | 78/100 | 56.5% | 0 | 20.6 |
| 9×9 | no | full | pure MCTS | 200 | 82.5% | 76.6% – 87.1% | 85/100 | 80/100 | 52.5% | 0 | 20.9 |
| 9×9 | yes | full | full (mirror) | 200 | 52.5% | 45.6% – 59.3% | 47/100 | 58/100 | 44.5% | 122 | 20.6 |
| 9×9 | yes | full | no RAVE | 200 | 84.5% | 78.8% – 88.9% | 87/100 | 82/100 | 52.5% | 120 | 21.7 |
| 9×9 | yes | full | pure MCTS | 200 | 82.0% | 76.1% – 86.7% | 82/100 | 82/100 | 50.0% | 121 | 22.4 |
