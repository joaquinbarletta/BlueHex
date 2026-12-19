### Ablation (7×7, 1000 iterations/move)

_Generated 2026-12-19T15:38:55+00:00 in 441.6 s with `size=7`, `games_per_matchup=200`, `iterations_per_move=1000`, `seed=1000`, `workers=14`, `opponents=all` on 16 logical CPUs, Python 3.11.2, AC power: True._

| Opponent | Games | Full agent wins | Win rate | 95% CI (Wilson) | Wins moving 1st | Wins moving 2nd | First-mover win rate | Mean moves |
|---|---:|---:|---:|---|---:|---:|---:|---:|
| full (mirror) | 200 | 99 | 49.5% | 42.6% – 56.4% | 87/100 | 12/100 | 87.5% | 13.7 |
| no RAVE | 200 | 138 | 69.0% | 62.3% – 75.0% | 96/100 | 42/100 | 77.0% | 14.8 |
| no tactics | 200 | 95 | 47.5% | 40.7% – 54.4% | 81/100 | 14/100 | 83.5% | 13.7 |
| ordering: legacy | 200 | 98 | 49.0% | 42.2% – 55.9% | 87/100 | 11/100 | 88.0% | 13.6 |
| ordering: off | 200 | 101 | 50.5% | 43.6% – 57.4% | 87/100 | 14/100 | 86.5% | 13.7 |
| pure MCTS | 200 | 131 | 65.5% | 58.7% – 71.7% | 86/100 | 45/100 | 70.5% | 14.6 |
| random | 200 | 200 | 100.0% | 98.1% – 100.0% | 100/100 | 100/100 | 50.0% | 14.4 |
