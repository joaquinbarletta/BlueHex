"""benchmarks/analyze.py runs on a tiny synthetic results folder."""

from __future__ import annotations

import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "benchmarks"))
import analyze

FIELDS = ["a", "b", "game", "a_player", "first_player", "winner", "a_won", "moves", "size",
          "swapped", "swap_rule"]  # fmt: skip


def _write(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)


def _games(b: str, swap: int) -> list[dict]:
    rows = []
    for i in range(8):
        a_player = 1 if i % 2 == 0 else -1
        first = 1 if i % 4 < 2 else -1
        swapped = swap and i % 3 == 0
        eff = -first if swapped else first
        rows.append({"a": "full", "b": b, "game": i, "a_player": a_player, "first_player": first,
                     "winner": eff, "a_won": int(eff == a_player), "moves": 13 + i, "size": 7,
                     "swapped": int(swapped), "swap_rule": swap})  # fmt: skip
    return rows


def test_analyze_writes_reports(tmp_path: Path) -> None:
    _write(tmp_path / "ablation_games.csv", _games("full (mirror)", 0))
    _write(tmp_path / "swap_games.csv", _games("pure MCTS", 1))
    for seed, wins in ((0, 120), (1000, 130)):
        d = tmp_path if seed == 0 else tmp_path / f"ablation_seed_{seed}"
        d.mkdir(exist_ok=True)
        (d / "ablation.csv").write_text(f"b,a_wins,games\nno RAVE,{wins},200\n", encoding="utf-8")
    analyze.main(["--results", str(tmp_path)])
    text = (tmp_path / "analysis.md").read_text(encoding="utf-8")
    assert "Colour-symmetry check" in text and "Effective first" in text
    assert (tmp_path / "game_length.png").stat().st_size > 1000
    seeds = (tmp_path / "seeds.md").read_text(encoding="utf-8")
    assert "seed 1000" in seeds and "62.5%" in seeds  # pooled 250/400


def test_effective_first_and_p_value() -> None:
    assert analyze.effective_first({"first_player": 1, "swapped": 1}) == -1
    assert analyze.effective_first({"first_player": 1, "swapped": 0}) == 1
    assert analyze.two_proportion_p(50, 100, 50, 100) == 1.0
    assert analyze.two_proportion_p(90, 100, 50, 100) < 1e-6
    assert analyze.two_proportion_p(0, 0, 1, 2) == 1.0
