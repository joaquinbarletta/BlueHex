"""Post-hoc analysis of every per-game CSV in results/.

Writes:
    results/analysis.md     win rates by colour x who opens, the colour-symmetry check
                            (a canonicalisation bug would show up as a colour bias),
                            game-length distributions and the swap-aware first-mover rate.
    results/seeds.md        main ablation repeated with several seeds: spread and pooled CI.
    results/game_length.png game-length histograms.

Usage:
    python benchmarks/analyze.py [--results results]
"""

from __future__ import annotations

import argparse
import csv
import math
import statistics
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from run_all import BLUE, GRID, ORANGE, TEXT, TEXT_2, _plt, _style

from bluehex.arena import wilson_interval


def _pct(x: float) -> str:
    return f"{100 * x:.1f}%"


def _rate(wins: int, n: int) -> str:
    if n == 0:
        return "–"
    lo, hi = wilson_interval(wins, n)
    return f"{wins}/{n} = {_pct(wins / n)} [{_pct(lo)}–{_pct(hi)}]"


def two_proportion_p(w1: int, n1: int, w2: int, n2: int) -> float:
    """Two-sided p-value of the pooled two-proportion z-test (normal approximation)."""
    if min(n1, n2) == 0:
        return 1.0
    p = (w1 + w2) / (n1 + n2)
    se = math.sqrt(p * (1 - p) * (1 / n1 + 1 / n2))
    if se == 0:
        return 1.0
    z = abs(w1 / n1 - w2 / n2) / se
    return math.erfc(z / math.sqrt(2))


def _quantile(xs: list[int], q: float) -> float:
    xs = sorted(xs)
    pos = (len(xs) - 1) * q
    lo, hi = math.floor(pos), math.ceil(pos)
    return xs[lo] + (xs[hi] - xs[lo]) * (pos - lo)


def load_games(root: Path) -> list[dict]:
    """All per-game rows under ``root`` (skipping results/quick), tagged with their run."""
    rows = []
    for path in sorted(root.rglob("*_games.csv")):
        rel = path.relative_to(root)
        if rel.parts[0] == "quick":
            continue
        run = str(rel.parent / path.name.removesuffix("_games.csv")).replace("\\", "/")
        run = run.removeprefix("./")
        with path.open(encoding="utf-8") as f:
            for row in csv.DictReader(f):
                row["run"] = run
                for key in ("a_player", "first_player", "winner", "a_won", "moves"):
                    row[key] = int(row[key])
                row["size"] = int(row.get("size") or 7)
                row["swapped"] = int(row.get("swapped") or 0)
                row["swap_rule"] = int(row.get("swap_rule") or 0)
                rows.append(row)
    return rows


def effective_first(row: dict) -> int:
    """Colour holding the opening advantage: the opener, or the swapper after a swap."""
    return -row["first_player"] if row["swapped"] else row["first_player"]


# --------------------------------------------------------------------------- sections
def colour_tables(rows: list[dict]) -> list[str]:
    groups: dict[tuple, list[dict]] = defaultdict(list)
    for r in rows:
        groups[(r["run"], r["size"], r["swap_rule"], r["a"], r["b"])].append(r)
    out = [
        "## 1. Win rate of agent A by colour and by who opens",
        "",
        "`+1` = red (LEFT-RIGHT), `-1` = blue (TOP-BOTTOM). Each cell: A wins / games = rate "
        "[95% Wilson CI]. *p (colour)*: two-proportion z-test of A as +1 vs. A as -1, pooled "
        "over who opens (the schedule is balanced, so who opens is equally split).",
        "",
        "| Run | Board | Swap | A vs. B | A +1, opens | A +1, 2nd | A -1, opens | A -1, 2nd "
        "| A as +1 | A as -1 | p (colour) |",
        "|---|---|---|---|---|---|---|---|---|---|---:|",
    ]
    for (run, size, swap, a, b), g in groups.items():
        cells = []
        for colour in (1, -1):
            for opens in (True, False):
                sub = [r for r in g if r["a_player"] == colour and
                       (r["first_player"] == colour) == opens]  # fmt: skip
                cells.append(_rate(sum(r["a_won"] for r in sub), len(sub)))
        plus = [r for r in g if r["a_player"] == 1]
        minus = [r for r in g if r["a_player"] == -1]
        wp, wm = sum(r["a_won"] for r in plus), sum(r["a_won"] for r in minus)
        p = two_proportion_p(wp, len(plus), wm, len(minus))
        out.append(
            f"| {run} | {size}×{size} | {'yes' if swap else 'no'} | {a} vs. {b} | "
            + " | ".join(cells)
            + f" | {_pct(wp / max(1, len(plus)))} | {_pct(wm / max(1, len(minus)))} | {p:.3f} |"
        )
    return out


def symmetry_check(rows: list[dict]) -> list[str]:
    """Self-play: whichever colour holds the opening should win equally often."""
    mirror = [r for r in rows if "mirror" in r["b"]]
    out = [
        "",
        "## 2. Colour-symmetry check (canonicalisation)",
        "",
        "In self-play (A and B are the same agent) the board is symmetric under `-board.T`, so "
        "the colour holding the opening must win equally often as `+1` and as `-1`. A "
        "canonicalisation bug (the agent playing worse as `-1`) would show up here as a gap.",
        "",
        "| Board | Swap | Games | +1 wins when +1 holds the opening "
        "| -1 wins when -1 holds the opening | p |",
        "|---|---|---:|---|---|---:|",
    ]
    by: dict[tuple, list[dict]] = defaultdict(list)
    for r in mirror:
        by[(r["size"], r["swap_rule"])].append(r)
    for (size, swap), g in sorted(by.items()):
        p_open = [r for r in g if effective_first(r) == 1]
        m_open = [r for r in g if effective_first(r) == -1]
        wp = sum(r["winner"] == 1 for r in p_open)
        wm = sum(r["winner"] == -1 for r in m_open)
        p = two_proportion_p(wp, len(p_open), wm, len(m_open))
        out.append(
            f"| {size}×{size} | {'yes' if swap else 'no'} | {len(g)} | "
            f"{_rate(wp, len(p_open))} | {_rate(wm, len(m_open))} | {p:.3f} |"
        )
    # All games, every matchup: does +1 (whoever plays it) win more often than -1?
    plus_open = [r for r in rows if effective_first(r) == 1 and r["b"] != "random"]
    minus_open = [r for r in rows if effective_first(r) == -1 and r["b"] != "random"]
    wp = sum(r["winner"] == 1 for r in plus_open)
    wm = sum(r["winner"] == -1 for r in minus_open)
    out += [
        "",
        f"All matchups except vs. random: the colour holding the opening wins "
        f"{_rate(wp, len(plus_open))} as +1 and {_rate(wm, len(minus_open))} as -1 "
        f"(p = {two_proportion_p(wp, len(plus_open), wm, len(minus_open)):.3f}).",
    ]
    return out


def first_mover(rows: list[dict]) -> list[str]:
    out = [
        "",
        "## 3. Opening advantage with and without swap",
        "",
        "*Opener* = colour that placed the first stone. *Effective first* = the opener, or the "
        "swapper if the second player swapped (the swapper inherits the opening stone).",
        "",
        "| Run | Board | Swap | A vs. B | Games | Swaps | Opener wins | Effective first wins |",
        "|---|---|---|---|---:|---:|---|---|",
    ]
    groups: dict[tuple, list[dict]] = defaultdict(list)
    for r in rows:
        if r["swap_rule"] or r["run"].startswith("swap"):
            groups[(r["run"], r["size"], r["swap_rule"], r["a"], r["b"])].append(r)
    for (run, size, swap, a, b), g in groups.items():
        opener = sum(r["winner"] == r["first_player"] for r in g)
        eff = sum(r["winner"] == effective_first(r) for r in g)
        out.append(
            f"| {run} | {size}×{size} | {'yes' if swap else 'no'} | {a} vs. {b} | {len(g)} | "
            f"{sum(r['swapped'] for r in g)} | {_rate(opener, len(g))} | {_rate(eff, len(g))} |"
        )
    return out


def lengths(rows: list[dict], root: Path) -> list[str]:
    out = [
        "",
        "## 4. Game length (plies, including a swap)",
        "",
        "| Run | Board | Swap | A vs. B | Games | Min | P10 | Median | P90 | Max | Mean "
        "| Share ≤ minimum + 2 |",
        "|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    groups: dict[tuple, list[int]] = defaultdict(list)
    for r in rows:
        groups[(r["run"], r["size"], r["swap_rule"], r["a"], r["b"])].append(r["moves"])
    for (run, size, swap, a, b), xs in groups.items():
        minimum = 2 * size - 1  # fastest possible win: size stones vs. size - 1 replies
        short = sum(x <= minimum + 2 for x in xs) / len(xs)
        out.append(
            f"| {run} | {size}×{size} | {'yes' if swap else 'no'} | {a} vs. {b} | {len(xs)} "
            f"| {min(xs)} | {_quantile(xs, 0.1):.0f} | {statistics.median(xs):.0f} "
            f"| {_quantile(xs, 0.9):.0f} | {max(xs)} | {statistics.mean(xs):.1f} | {_pct(short)} |"
        )

    plt = _plt()
    panels = sorted({(r["size"], r["swap_rule"]) for r in rows if r["b"] != "random"})
    if panels:
        fig, axes = plt.subplots(1, len(panels), figsize=(3.4 * len(panels), 3.2), dpi=150,
                                 squeeze=False)  # fmt: skip
        for ax, (size, swap) in zip(axes[0], panels, strict=True):
            panel = [r for r in rows if r["size"] == size and r["swap_rule"] == swap]
            xs = [r["moves"] for r in panel if r["b"] != "random"]
            lo, hi = min(xs), max(xs)
            ax.hist(xs, bins=range(lo, hi + 2), color=ORANGE if swap else BLUE,
                    edgecolor="white", linewidth=1)  # fmt: skip
            ax.axvline(2 * size - 1, color=TEXT_2, lw=1, ls="--")
            ax.set_title(f"{size}×{size}, swap {'on' if swap else 'off'} (n={len(xs)})",
                         fontsize=9, loc="left")  # fmt: skip
            ax.set_xlabel("Plies · dashed: fastest possible win", fontsize=8)
            ax.grid(axis="y", color=GRID, lw=0.8)
            _style(ax)
        axes[0][0].set_ylabel("Games")
        fig.suptitle("Game length distribution (all matchups except vs. random)", fontsize=10,
                     color=TEXT, x=0.01, ha="left")  # fmt: skip
        fig.tight_layout()
        fig.savefig(root / "game_length.png")
        plt.close(fig)
        out += ["", "![Game length](game_length.png)"]
    return out


def seeds_report(root: Path) -> str | None:
    """Spread of the main ablation across seeds (results/ablation.csv + ablation_seed_*)."""
    runs = {}
    main = root / "ablation.csv"
    if main.exists():
        runs[0] = main
    for d in sorted(root.glob("ablation_seed_*")):
        runs[int(d.name.rsplit("_", 1)[1])] = d / "ablation.csv"
    if len(runs) < 2:
        return None
    table: dict[str, dict[int, tuple[int, int]]] = defaultdict(dict)
    for seed, path in runs.items():
        with path.open(encoding="utf-8") as f:
            for row in csv.DictReader(f):
                table[row["b"]][seed] = (int(row["a_wins"]), int(row["games"]))
    seeds = sorted(runs)
    head = " | ".join(f"seed {s}" for s in seeds)
    lines = [
        "### Main ablation repeated with different seeds",
        "",
        "7×7, 1,000 iterations/move, 200 games per matchup and seed. Seeds are far apart, so "
        "no game shares agent seeds across runs. *SD* = standard deviation of the per-seed "
        "win rates; *binomial SD* = what pure sampling noise predicts for 200 games.",
        "",
        f"| Full agent vs. | {head} | Mean | SD | Range | Binomial SD | Pooled (95% CI) |",
        "|---|" + "---:|" * len(seeds) + "---:|---:|---:|---:|---|",
    ]
    for opp, per in table.items():
        rates = [per[s][0] / per[s][1] for s in seeds if s in per]
        wins = sum(per[s][0] for s in per)
        n = sum(per[s][1] for s in per)
        mean = statistics.mean(rates)
        sd = statistics.stdev(rates) if len(rates) > 1 else 0.0
        binom = math.sqrt(mean * (1 - mean) / (n / len(per)))
        lo, hi = wilson_interval(wins, n)
        cells = " | ".join(_pct(per[s][0] / per[s][1]) if s in per else "–" for s in seeds)
        lines.append(
            f"| {opp} | {cells} | {_pct(mean)} | {100 * sd:.1f} pp | "
            f"{_pct(min(rates))}–{_pct(max(rates))} | {100 * binom:.1f} pp | "
            f"{_pct(wins / n)} [{_pct(lo)}–{_pct(hi)}] |"
        )
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", type=Path, default=Path("results"))
    args = parser.parse_args(argv)
    root = args.results
    rows = load_games(root)
    if not rows:
        raise SystemExit(f"no *_games.csv under {root}")
    sections = [
        "# Per-game analysis",
        "",
        f"_Generated by `python benchmarks/analyze.py` from {len(rows)} games in "
        f"{len({r['run'] for r in rows})} runs._",
        "",
        *colour_tables(rows),
        *symmetry_check(rows),
        *first_mover(rows),
        *lengths(rows, root),
    ]
    (root / "analysis.md").write_text("\n".join(sections) + "\n", encoding="utf-8")
    report = seeds_report(root)
    if report:
        (root / "seeds.md").write_text(report, encoding="utf-8")
    print(f"analysed {len(rows)} games -> {root / 'analysis.md'}")


if __name__ == "__main__":
    main()
