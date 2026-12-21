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
| `ablation_seed_1000/`, `_2000/`, `_3000/` | main ablation repeated with other base seeds | 1,000 iterations/move | `... --only ablation --games 200 --iterations 1000 --seed 1000 --out results/ablation_seed_1000` (same for 2000, 3000) |
| `filter_10k/` | full without candidate filter vs. pure MCTS; pure MCTS with vs. without filter | 10,000 iterations/move | `... --only filter --iterations 10000 --games 200 --out results/filter_10k` |
| `swap/` | full vs. mirror / no RAVE / pure MCTS, swap off and on, 7×7 and 9×9 | 1,000 iterations/move | `... --only swap --swap-sizes 7 9 --iterations 1000 --games 200 --out results/swap` |
| `cexplore_1k/` | full at C ∈ {0.3, 0.5, 1.0, 1.4}, RAVE on/off, vs. pure MCTS (C = 1.0), 200 games | 1,000 iterations/move | `... --only cexplore --iterations 1000 --games 200 --out results/cexplore_1k` |
| `cexplore_10k/` | same sweep, **exploratory** (100 games per cell) | 10,000 iterations/move | `... --only cexplore --iterations 10000 --games 100 --out results/cexplore_10k` |
| `core_10k/` | BlueHexAgent with RAVE, tactics and ordering off vs. `PureMCTSAgent` (should be ~50%) | 10,000 iterations/move | `... --only core --iterations 10000 --games 200 --out results/core_10k` |
| `addone_10k/` | pure MCTS + RAVE / + tactics / + ordering (`fixed`), each vs. pure MCTS | 10,000 iterations/move | `... --only addone --iterations 10000 --games 200 --out results/addone_10k` |
| `tactics_split_10k/` | pure MCTS + `save_bridge` only / + win-block-in-1 only, each vs. pure MCTS (run because pure + tactics scored below 50%) | 10,000 iterations/move | `... --only tactics_split --iterations 10000 --games 200 --out results/tactics_split_10k` |
| `nobridge_10k/` | full agent with `tactic_save_bridge=False` vs. pure MCTS (ran on battery; meta records start and end) | 10,000 iterations/move | `... --only nobridge --iterations 10000 --games 200 --out results/nobridge_10k` |
| `analysis.md`, `game_length.png` | per-game analysis of every `*_games.csv`: win rates by colour × who opens, colour symmetry, opener vs. effective first with swap, game length | – | `python benchmarks/analyze.py` |
| `seeds.md` | per-seed win rates, SD, binomial SD and pooled CI for the main ablation | – | `python benchmarks/analyze.py` |

Machine: Windows 11 laptop, 16 logical CPUs, Python 3.11.2.

**Caveats**

- Iteration-bounded results (`ablation*`) are deterministic: the 1,000-iteration ablation
  was run three times with identical results.
- Time-bounded results (`scaling`, `perf`, `throughput`) were measured **on battery
  power** (Windows "Balanced" plan). Durations matched an earlier battery run within 2%,
  but absolute iterations/second on mains power may be higher. Relative comparisons hold
  because both sides ran under the same conditions. Later runs record the power state in
  `*_meta.json` (see below).
- The second-round runs (`ablation_seed_*`, `filter_10k`, `swap`, `cexplore_*`) ran on
  mains power (the queue only started each run on mains power), 14 workers. They are iteration-bounded, so their
  results do not depend on machine speed. The first `filter_10k` matchup took unusually
  long: summed search time 66,661 s vs. 9,409 s for the second (`a_time`/`b_time` in
  `filter.csv`). The same agent, pure MCTS with the filter, took 37,600 s in the first
  matchup and 4,800 s in the second for the same iteration budget, and single-process
  profiling showed similar per-search times for all variants. So this was machine state
  (the laptop had just been plugged in at a low battery level), not the algorithm, and
  the results are unaffected.
- `ablation_10k_tactics` and `core_10k` ran on battery power; like all iteration-bounded
  runs, their results do not depend on that.
- In `*_meta.json` files written before the fix (DEV_LOG #11), `on_ac_power` was read
  when the file was written, at the end of the run. Newer files record
  `on_ac_power_start` and `on_ac_power_end`.
  In `addone_10k` the first matchup (pure + RAVE, 8,022 s) ran mostly on battery and the
  laptop was plugged in near its end; the meta says `true`. Iteration-bounded, so the
  results are unaffected. `tactics_split_10k` ran entirely on mains power.
- In the main README, a result whose CI contains 50% is reported as "no significant
  difference".
- 95% confidence intervals are Wilson score intervals over games. Each matchup is
  balanced across colour × who-moves-first.
- The project and its main class were renamed (now BlueHex and `BlueHexAgent`) after
  these runs. Recorded files are not rewritten, so `core_10k` still uses the old class
  name in its agent label.
