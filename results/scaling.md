### Scaling: full agent vs. pure MCTS (7×7)

_Generated 2026-12-17T16:47:41+00:00 in 1166.7 s with `size=7`, `games_per_budget=200`, `time_budgets_s=[0.1, 0.5, 1.0, 2.0]`, `seed=0`, `workers=8` on 16 logical CPUs, Python 3.11.2._

| Time / move | Games | Full agent wins | Win rate vs. pure MCTS | 95% CI (Wilson) | Wins moving 1st | Wins moving 2nd |
|---:|---:|---:|---:|---|---:|---:|
| 0.1 s | 200 | 164 | 82.0% | 76.1% – 86.7% | 89/100 | 75/100 |
| 0.5 s | 200 | 128 | 64.0% | 57.1% – 70.3% | 93/100 | 35/100 |
| 1.0 s | 200 | 105 | 52.5% | 45.6% – 59.3% | 93/100 | 12/100 |
| 2.0 s | 200 | 81 | 40.5% | 33.9% – 47.4% | 77/100 | 4/100 |
