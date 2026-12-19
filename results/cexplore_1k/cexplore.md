### Exploration constant sweep (1000 iterations/move)

_Generated 2026-12-19T16:27:03+00:00 in 589.9 s with `games_per_matchup=200`, `iterations_per_move=1000`, `seed=0`, `workers=14`, `matchups=['full, C=0.3, RAVE on vs pure MCTS (C=1.0) @7 swap=False', 'full, C=0.5, RAVE on vs pure MCTS (C=1.0) @7 swap=False', 'full, C=1.0, RAVE on vs pure MCTS (C=1.0) @7 swap=False', 'full, C=1.4, RAVE on vs pure MCTS (C=1.0) @7 swap=False', 'full, C=0.3, RAVE off vs pure MCTS (C=1.0) @7 swap=False', 'full, C=0.5, RAVE off vs pure MCTS (C=1.0) @7 swap=False', 'full, C=1.0, RAVE off vs pure MCTS (C=1.0) @7 swap=False', 'full, C=1.4, RAVE off vs pure MCTS (C=1.0) @7 swap=False']` on 16 logical CPUs, Python 3.11.2, AC power: True._

| Board | Swap | Agent A | Agent B | Games | A win rate | 95% CI (Wilson) | A wins moving 1st | A wins moving 2nd | First-mover win rate | Swaps | Mean moves |
|---|---|---|---|---:|---:|---|---:|---:|---:|---:|---:|
| 7×7 | no | full, C=0.3, RAVE on | pure MCTS (C=1.0) | 200 | 71.0% | 64.4% – 76.8% | 93/100 | 49/100 | 72.0% | 0 | 14.3 |
| 7×7 | no | full, C=0.5, RAVE on | pure MCTS (C=1.0) | 200 | 69.5% | 62.8% – 75.5% | 88/100 | 51/100 | 68.5% | 0 | 14.7 |
| 7×7 | no | full, C=1.0, RAVE on | pure MCTS (C=1.0) | 200 | 71.5% | 64.9% – 77.3% | 84/100 | 59/100 | 62.5% | 0 | 14.6 |
| 7×7 | no | full, C=1.4, RAVE on | pure MCTS (C=1.0) | 200 | 62.0% | 55.1% – 68.4% | 83/100 | 41/100 | 71.0% | 0 | 14.9 |
| 7×7 | no | full, C=0.3, RAVE off | pure MCTS (C=1.0) | 200 | 48.0% | 41.2% – 54.9% | 57/100 | 39/100 | 59.0% | 0 | 17.0 |
| 7×7 | no | full, C=0.5, RAVE off | pure MCTS (C=1.0) | 200 | 48.0% | 41.2% – 54.9% | 69/100 | 27/100 | 71.0% | 0 | 16.3 |
| 7×7 | no | full, C=1.0, RAVE off | pure MCTS (C=1.0) | 200 | 46.5% | 39.7% – 53.4% | 57/100 | 36/100 | 60.5% | 0 | 17.0 |
| 7×7 | no | full, C=1.4, RAVE off | pure MCTS (C=1.0) | 200 | 38.5% | 32.0% – 45.4% | 50/100 | 27/100 | 61.5% | 0 | 16.4 |
