### MCTS throughput: incremental vs. rebuilt Union-Find

_Generated 2026-12-17T16:49:04+00:00 in 80.4 s with `sizes=[5, 7, 9, 11]`, `positions_per_size=5`, `time_per_search_s=2.0`, `seed=0` on 16 logical CPUs, Python 3.11.2._

| Board | Incremental UF (it/s) | Rebuilt UF (it/s) | Speed-up |
|---|---:|---:|---:|
| 5×5 | 8,068 | 3,130 | 2.6× |
| 7×7 | 4,880 | 924 | 5.3× |
| 9×9 | 3,301 | 376 | 8.8× |
| 11×11 | 2,363 | 165 | 14.3× |
