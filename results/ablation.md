### Ablation (7×7, 1000 iterations/move)

_Generated 2026-12-17T13:44:46+00:00 in 527.7 s with `size=7`, `games_per_matchup=200`, `iterations_per_move=1000`, `seed=0`, `workers=14` on 16 logical CPUs, Python 3.11.2._

| Opponent | Games | Full agent wins | Win rate | 95% CI (Wilson) | Mean moves |
|---|---:|---:|---:|---|---:|
| full (mirror) | 200 | 101 | 50.5% | 43.6% – 57.4% | 13.7 |
| no RAVE | 200 | 148 | 74.0% | 67.5% – 79.6% | 14.5 |
| no tactics | 200 | 96 | 48.0% | 41.2% – 54.9% | 13.6 |
| ordering: legacy | 200 | 93 | 46.5% | 39.7% – 53.4% | 13.6 |
| ordering: off | 200 | 106 | 53.0% | 46.1% – 59.8% | 13.6 |
| pure MCTS | 200 | 132 | 66.0% | 59.2% – 72.2% | 14.9 |
| random | 200 | 200 | 100.0% | 98.1% – 100.0% | 14.3 |
