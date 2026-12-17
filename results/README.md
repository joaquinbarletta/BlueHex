# Benchmark results

Every number in the main README comes from the files in this folder. Each benchmark
writes a CSV (summary), a Markdown table, a PNG (where useful), a per-game CSV
(`*_games.csv`) and `*_meta.json` with the exact command, parameters, duration and machine.

| Files | What | Budget | Command |
|---|---|---|---|
| `ablation.*` | full agent vs. each variant/baseline, 7×7, 200 games each | 1,000 iterations/move | `python benchmarks/run_all.py --only ablation --games 200 --iterations 1000` |
| `ablation_10k/` | full vs. pure MCTS and vs. no RAVE | 10,000 iterations/move | `... --only ablation --iterations 10000 --opponents "pure MCTS" "no RAVE" --out results/ablation_10k` |
| `ablation_10k_tactics/` | full vs. no tactics | 10,000 iterations/move | `... --only ablation --iterations 10000 --opponents "no tactics" --out results/ablation_10k_tactics` |
| `scaling.*` | full vs. pure MCTS, 200 games per budget | 0.1 / 0.5 / 1 / 2 s per move | `... --only scaling --scaling-games 200 --time-workers 8` |
| `perf.*` | MCTS iterations/s, incremental vs. rebuilt Union-Find | 2 s per search, 5 positions per size | `... --only perf --perf-time 2` |
| `throughput.*` | iterations/s of full agent vs. pure MCTS | 2 s per search | `... --only throughput --perf-time 2` |

Machine: Windows 11 laptop, 16 logical CPUs, Python 3.11.2.

**Caveats**

- Iteration-bounded results (`ablation*`) are deterministic: the 1,000-iteration ablation
  was run three times with identical results.
- Time-bounded results (`scaling`, `perf`, `throughput`) were measured **on battery
  power** (Windows "Balanced" plan). Durations matched an earlier battery run within 2%,
  but absolute iterations/second on mains power may be higher. Relative comparisons hold
  because both sides ran under the same conditions. Newer runs record `on_ac_power` in
  `*_meta.json`.
- 95% confidence intervals are Wilson score intervals over games. Each matchup is
  balanced across colour × who-moves-first.
