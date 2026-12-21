"""The benchmark script runs end to end with tiny parameters and writes every artifact."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "benchmarks"))
import run_all


def test_run_all_tiny(tmp_path: Path) -> None:
    run_all.main(
        [
            "--out", str(tmp_path), "--size", "4", "--games", "4", "--iterations", "20",
            "--times", "0.01", "--scaling-games", "4", "--perf-sizes", "3",
            "--perf-positions", "1", "--perf-time", "0.05", "--workers", "1",
            "--time-workers", "1",
        ]
    )  # fmt: skip
    for name in ("ablation", "scaling", "perf", "throughput"):
        assert (tmp_path / f"{name}.csv").exists()
        assert (tmp_path / f"{name}.md").read_text(encoding="utf-8").startswith("###")
        meta = json.loads((tmp_path / f"{name}_meta.json").read_text(encoding="utf-8"))
        assert meta["benchmark"] == name and "params" in meta
        assert {"on_ac_power_start", "on_ac_power_end"} <= meta["machine"].keys()
        assert "on_ac_power" not in meta["machine"]
    for name in ("ablation", "scaling", "perf"):
        assert (tmp_path / f"{name}.png").stat().st_size > 1000


def test_unknown_opponent_is_rejected(tmp_path: Path) -> None:
    with pytest.raises(SystemExit):
        run_all.main(["--only", "ablation", "--opponents", "nobody", "--out", str(tmp_path)])
