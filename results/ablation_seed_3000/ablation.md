### Ablation (7×7, 1000 iterations/move)

_Generated 2026-12-19T15:53:37+00:00 in 440.2 s with `size=7`, `games_per_matchup=200`, `iterations_per_move=1000`, `seed=3000`, `workers=14`, `opponents=all` on 16 logical CPUs, Python 3.11.2, AC power: True._

| Opponent | Games | Full agent wins | Win rate | 95% CI (Wilson) | Wins moving 1st | Wins moving 2nd | First-mover win rate | Mean moves |
|---|---:|---:|---:|---|---:|---:|---:|---:|
| full (mirror) | 200 | 98 | 49.0% | 42.2% – 55.9% | 87/100 | 11/100 | 88.0% | 13.6 |
| no RAVE | 200 | 138 | 69.0% | 62.3% – 75.0% | 95/100 | 43/100 | 76.0% | 14.3 |
| no tactics | 200 | 101 | 50.5% | 43.6% – 57.4% | 82/100 | 19/100 | 81.5% | 13.8 |
| ordering: legacy | 200 | 105 | 52.5% | 45.6% – 59.3% | 89/100 | 16/100 | 86.5% | 13.5 |
| ordering: off | 200 | 104 | 52.0% | 45.1% – 58.8% | 88/100 | 16/100 | 86.0% | 13.7 |
| pure MCTS | 200 | 135 | 67.5% | 60.7% – 73.6% | 80/100 | 55/100 | 62.5% | 14.8 |
| random | 200 | 200 | 100.0% | 98.1% – 100.0% | 100/100 | 100/100 | 50.0% | 14.4 |
