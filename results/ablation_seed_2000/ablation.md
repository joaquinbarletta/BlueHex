### Ablation (7×7, 1000 iterations/move)

_Generated 2026-12-19T15:46:15+00:00 in 437.2 s with `size=7`, `games_per_matchup=200`, `iterations_per_move=1000`, `seed=2000`, `workers=14`, `opponents=all` on 16 logical CPUs, Python 3.11.2, AC power: True._

| Opponent | Games | Full agent wins | Win rate | 95% CI (Wilson) | Wins moving 1st | Wins moving 2nd | First-mover win rate | Mean moves |
|---|---:|---:|---:|---|---:|---:|---:|---:|
| full (mirror) | 200 | 105 | 52.5% | 45.6% – 59.3% | 87/100 | 18/100 | 84.5% | 13.6 |
| no RAVE | 200 | 140 | 70.0% | 63.3% – 75.9% | 91/100 | 49/100 | 71.0% | 14.6 |
| no tactics | 200 | 102 | 51.0% | 44.1% – 57.8% | 87/100 | 15/100 | 86.0% | 13.6 |
| ordering: legacy | 200 | 97 | 48.5% | 41.7% – 55.4% | 81/100 | 16/100 | 82.5% | 13.7 |
| ordering: off | 200 | 107 | 53.5% | 46.6% – 60.3% | 90/100 | 17/100 | 86.5% | 13.6 |
| pure MCTS | 200 | 143 | 71.5% | 64.9% – 77.3% | 90/100 | 53/100 | 68.5% | 14.7 |
| random | 200 | 200 | 100.0% | 98.1% – 100.0% | 100/100 | 100/100 | 50.0% | 14.4 |
