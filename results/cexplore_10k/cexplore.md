### Exploration constant sweep (10000 iterations/move)

_Generated 2026-12-19T17:11:30+00:00 in 2664.7 s with `games_per_matchup=100`, `iterations_per_move=10000`, `seed=0`, `workers=14`, `matchups=['full, C=0.3, RAVE on vs pure MCTS (C=1.0) @7 swap=False', 'full, C=0.5, RAVE on vs pure MCTS (C=1.0) @7 swap=False', 'full, C=1.0, RAVE on vs pure MCTS (C=1.0) @7 swap=False', 'full, C=1.4, RAVE on vs pure MCTS (C=1.0) @7 swap=False', 'full, C=0.3, RAVE off vs pure MCTS (C=1.0) @7 swap=False', 'full, C=0.5, RAVE off vs pure MCTS (C=1.0) @7 swap=False', 'full, C=1.0, RAVE off vs pure MCTS (C=1.0) @7 swap=False', 'full, C=1.4, RAVE off vs pure MCTS (C=1.0) @7 swap=False']` on 16 logical CPUs, Python 3.11.2, AC power: True._

| Board | Swap | Agent A | Agent B | Games | A win rate | 95% CI (Wilson) | A wins moving 1st | A wins moving 2nd | First-mover win rate | Swaps | Mean moves |
|---|---|---|---|---:|---:|---|---:|---:|---:|---:|---:|
| 7×7 | no | full, C=0.3, RAVE on | pure MCTS (C=1.0) | 100 | 51.0% | 41.3% – 60.6% | 49/50 | 2/50 | 97.0% | 0 | 13.3 |
| 7×7 | no | full, C=0.5, RAVE on | pure MCTS (C=1.0) | 100 | 51.0% | 41.3% – 60.6% | 50/50 | 1/50 | 99.0% | 0 | 13.4 |
| 7×7 | no | full, C=1.0, RAVE on | pure MCTS (C=1.0) | 100 | 43.0% | 33.7% – 52.8% | 43/50 | 0/50 | 93.0% | 0 | 13.5 |
| 7×7 | no | full, C=1.4, RAVE on | pure MCTS (C=1.0) | 100 | 39.0% | 30.0% – 48.8% | 37/50 | 2/50 | 85.0% | 0 | 13.8 |
| 7×7 | no | full, C=0.3, RAVE off | pure MCTS (C=1.0) | 100 | 43.0% | 33.7% – 52.8% | 41/50 | 2/50 | 89.0% | 0 | 15.4 |
| 7×7 | no | full, C=0.5, RAVE off | pure MCTS (C=1.0) | 100 | 44.0% | 34.7% – 53.8% | 41/50 | 3/50 | 88.0% | 0 | 14.4 |
| 7×7 | no | full, C=1.0, RAVE off | pure MCTS (C=1.0) | 100 | 31.0% | 22.8% – 40.6% | 30/50 | 1/50 | 79.0% | 0 | 14.5 |
| 7×7 | no | full, C=1.4, RAVE off | pure MCTS (C=1.0) | 100 | 35.0% | 26.4% – 44.7% | 33/50 | 2/50 | 81.0% | 0 | 14.2 |
