### Ablation (7×7, 1000 iterations/move)

_Generated 2026-12-17T13:54:47+00:00 in 479.6 s with `size=7`, `games_per_matchup=200`, `iterations_per_move=1000`, `seed=0`, `workers=14` on 16 logical CPUs, Python 3.11.2._

| Opponent | Games | Full agent wins | Win rate | 95% CI (Wilson) | Wins moving 1st | Wins moving 2nd | First-mover win rate | Mean moves |
|---|---:|---:|---:|---|---:|---:|---:|---:|
| full (mirror) | 200 | 101 | 50.5% | 43.6% – 57.4% | 86/100 | 15/100 | 85.5% | 13.7 |
| no RAVE | 200 | 148 | 74.0% | 67.5% – 79.6% | 95/100 | 53/100 | 71.0% | 14.5 |
| no tactics | 200 | 96 | 48.0% | 41.2% – 54.9% | 83/100 | 13/100 | 85.0% | 13.6 |
| ordering: legacy | 200 | 93 | 46.5% | 39.7% – 53.4% | 81/100 | 12/100 | 84.5% | 13.6 |
| ordering: off | 200 | 106 | 53.0% | 46.1% – 59.8% | 90/100 | 16/100 | 87.0% | 13.6 |
| pure MCTS | 200 | 132 | 66.0% | 59.2% – 72.2% | 86/100 | 46/100 | 70.0% | 14.9 |
| random | 200 | 200 | 100.0% | 98.1% – 100.0% | 100/100 | 100/100 | 50.0% | 14.3 |
