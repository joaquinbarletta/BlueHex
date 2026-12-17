### Ablation (7×7, 10000 iterations/move)

_Generated 2026-12-17T17:12:59+00:00 in 1365.9 s with `size=7`, `games_per_matchup=200`, `iterations_per_move=10000`, `seed=0`, `workers=14`, `opponents=['pure MCTS', 'no RAVE']` on 16 logical CPUs, Python 3.11.2._

| Opponent | Games | Full agent wins | Win rate | 95% CI (Wilson) | Wins moving 1st | Wins moving 2nd | First-mover win rate | Mean moves |
|---|---:|---:|---:|---|---:|---:|---:|---:|
| no RAVE | 200 | 103 | 51.5% | 44.6% – 58.3% | 100/100 | 3/100 | 98.5% | 13.4 |
| pure MCTS | 200 | 78 | 39.0% | 32.5% – 45.9% | 78/100 | 0/100 | 89.0% | 13.9 |
