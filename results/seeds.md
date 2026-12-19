### Main ablation repeated with different seeds

7×7, 1,000 iterations/move, 200 games per matchup and seed. Seeds are far apart, so no game shares agent seeds across runs. *SD* = standard deviation of the per-seed win rates; *binomial SD* = what pure sampling noise predicts for 200 games.

| Full agent vs. | seed 0 | seed 1000 | seed 2000 | seed 3000 | Mean | SD | Range | Binomial SD | Pooled (95% CI) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| full (mirror) | 50.5% | 49.5% | 52.5% | 49.0% | 50.4% | 1.5 pp | 49.0%–52.5% | 3.5 pp | 50.4% [46.9%–53.8%] |
| no RAVE | 74.0% | 69.0% | 70.0% | 69.0% | 70.5% | 2.4 pp | 69.0%–74.0% | 3.2 pp | 70.5% [67.2%–73.6%] |
| no tactics | 48.0% | 47.5% | 51.0% | 50.5% | 49.2% | 1.8 pp | 47.5%–51.0% | 3.5 pp | 49.2% [45.8%–52.7%] |
| ordering: legacy | 46.5% | 49.0% | 48.5% | 52.5% | 49.1% | 2.5 pp | 46.5%–52.5% | 3.5 pp | 49.1% [45.7%–52.6%] |
| ordering: off | 53.0% | 50.5% | 53.5% | 52.0% | 52.2% | 1.3 pp | 50.5%–53.5% | 3.5 pp | 52.2% [48.8%–55.7%] |
| pure MCTS | 66.0% | 65.5% | 71.5% | 67.5% | 67.6% | 2.7 pp | 65.5%–71.5% | 3.3 pp | 67.6% [64.3%–70.8%] |
| random | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 0.0 pp | 100.0%–100.0% | 0.0 pp | 100.0% [99.5%–100.0%] |
