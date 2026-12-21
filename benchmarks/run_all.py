"""Run the BlueHex benchmark suite and write CSV, Markdown and PNG files.

Examples:
    python benchmarks/run_all.py --quick
    python benchmarks/run_all.py --games 200 --iterations 1000 --workers 14
    python benchmarks/run_all.py --only perf --perf-time 2

Benchmarks:
    ablation  fixed iteration budget; full agent vs. each variant/baseline.
    scaling   full agent vs. PureMCTSAgent at several per-move time budgets.
    perf      iterations/second with incremental vs. rebuilt Union-Find.
    throughput  iterations/second of the full agent vs. pure MCTS (explains scaling).

Opt-in (only with --only):
    filter    candidate filtering on/off (full w/o filter vs. pure; pure vs. pure w/o filter).
    swap      key matchups with/without the swap rule on --swap-sizes.
    cexplore  sweep of the exploration constant (--c-values) with RAVE on/off vs. pure MCTS.
    core      BlueHexAgent with RAVE, tactics and ordering off vs. PureMCTSAgent (expected ~50%).
    addone    pure MCTS + RAVE / + tactics / + ordering, each vs. pure MCTS.
    tactics_split  pure MCTS + save_bridge only / + win-block only, each vs. pure MCTS.
    nobridge  full agent with tactic_save_bridge=False vs. pure MCTS.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import platform
import random
import statistics
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from uf_rebuild import RebuildUFAgent

from bluehex.agent import AgentConfig, BlueHexAgent
from bluehex.arena import AgentSpec, MatchResult, run_match
from bluehex.board import empty_board
from bluehex.union_find import winner

OPT_IN = ("filter", "swap", "cexplore", "core", "addone", "tactics_split", "nobridge")
TEXT = "#191919"
TEXT_2 = "#666666"
GRID = "#e5e5e5"
BLUE = "#257de0"
ORANGE = "#f47230"


# --------------------------------------------------------------------------- helpers
def _on_ac_power() -> bool | None:
    """True on mains power, False on battery, None if unknown (timings differ on battery)."""
    try:
        if sys.platform == "win32":
            import ctypes

            class _Status(ctypes.Structure):
                _fields_ = [
                    ("ACLineStatus", ctypes.c_ubyte),
                    ("BatteryFlag", ctypes.c_ubyte),
                    ("BatteryLifePercent", ctypes.c_ubyte),
                    ("SystemStatusFlag", ctypes.c_ubyte),
                    ("BatteryLifeTime", ctypes.c_ulong),
                    ("BatteryFullLifeTime", ctypes.c_ulong),
                ]

            status = _Status()
            if ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(status)):
                return {0: False, 1: True}.get(status.ACLineStatus)
            return None
        supplies = Path("/sys/class/power_supply")
        mains = [p for p in supplies.glob("*") if (p / "type").read_text().strip() == "Mains"]
        if mains:
            return any((p / "online").read_text().strip() == "1" for p in mains)
        return None if not supplies.exists() else True  # desktop/server: no battery
    except Exception:  # pragma: no cover - best effort only
        return None


# Power state when the current suite started; set by main() before each suite.
_AC_AT_START: dict[str, bool | None] = {"value": None}


def _machine() -> dict[str, object]:
    return {
        "python": platform.python_version(),
        "platform": platform.platform(),
        "processor": platform.processor(),
        "cpu_count": os.cpu_count(),
        "on_ac_power_start": _AC_AT_START["value"],
        "on_ac_power_end": _on_ac_power(),
    }


def _write_csv(path: Path, rows: list[dict]) -> None:
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def _write_meta(out: Path, name: str, params: dict, seconds: float) -> dict:
    meta = {
        "benchmark": name,
        "generated_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "duration_s": round(seconds, 1),
        "params": params,
        "machine": _machine(),
        "command": " ".join([Path(sys.executable).name, *sys.argv]),
    }
    (out / f"{name}_meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return meta


def _pct(x: float) -> str:
    return f"{100 * x:.1f}%"


def _md_params(meta: dict) -> str:
    params = ", ".join(f"`{k}={v}`" for k, v in meta["params"].items())
    m = meta["machine"]
    return (
        f"_Generated {meta['generated_at']} in {meta['duration_s']} s with {params} "
        f"on {m['cpu_count']} logical CPUs, Python {m['python']}, "
        f"AC power at start / end: {m.get('on_ac_power_start')} / "
        f"{m.get('on_ac_power_end')}._\n"
    )


def _split(r: MatchResult) -> str:
    """'wins/games moving first | wins/games moving second' for agent a."""
    second_games = r.games - r.games_a_first
    second_wins = r.a_wins - r.a_wins_moving_first
    return f"{r.a_wins_moving_first}/{r.games_a_first} | {second_wins}/{second_games}"


def _first_mover_rate(r: MatchResult) -> float:
    return sum(rec.winner == rec.first_player for rec in r.records) / max(1, r.games)


def _game_rows(result: MatchResult) -> list[dict]:
    return [
        {
            "a": result.a,
            "b": result.b,
            "game": i,
            "a_player": r.a_player,
            "first_player": r.first_player,
            "winner": r.winner,
            "a_won": int(r.a_won),
            "moves": len(r.moves),
            "size": r.size,
            "swapped": int(r.swapped),
            "a_time_s": round(r.a_time, 4),
            "b_time_s": round(r.b_time, 4),
        }
        for i, r in enumerate(result.records)
    ]


def _style(ax) -> None:
    ax.set_axisbelow(True)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(GRID)
    ax.tick_params(colors=TEXT_2, labelsize=9)
    ax.xaxis.label.set_color(TEXT_2)
    ax.yaxis.label.set_color(TEXT_2)
    ax.title.set_color(TEXT)


def _plt():
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    return plt


# --------------------------------------------------------------------------- ablation
def ablation(args: argparse.Namespace, out: Path) -> None:
    budget = {"max_iterations": args.iterations, "time_budget": None}
    full = AgentSpec("full", "bluehex", budget)
    opponents = [
        AgentSpec("full (mirror)", "bluehex", budget),
        AgentSpec("no RAVE", "bluehex", {**budget, "use_rave": False}),
        AgentSpec("no tactics", "bluehex", {**budget, "use_tactics": False}),
        AgentSpec("ordering: legacy", "bluehex", {**budget, "dijkstra_ordering": "legacy"}),
        AgentSpec("ordering: off", "bluehex", {**budget, "dijkstra_ordering": "off"}),
        AgentSpec("pure MCTS", "pure-mcts", budget),
        AgentSpec("random", "random"),
    ]
    if args.opponents:
        unknown = set(args.opponents) - {o.label for o in opponents}
        if unknown:
            raise SystemExit(f"unknown opponents: {sorted(unknown)}")
    t0 = time.perf_counter()
    results, games = [], []
    for i, opp in enumerate(opponents):
        if args.opponents and opp.label not in args.opponents:
            continue
        t = time.perf_counter()
        res = run_match(full, opp, args.games, args.size, args.seed + 100_000 * i, args.workers)
        print(
            f"  full vs {opp.label:<18} {_pct(res.winrate):>6} "
            f"[{_pct(res.ci_low)}, {_pct(res.ci_high)}]  ({time.perf_counter() - t:.0f}s)",
            flush=True,
        )
        results.append(res)
        games += _game_rows(res)
    params = {
        "size": args.size,
        "games_per_matchup": args.games,
        "iterations_per_move": args.iterations,
        "seed": args.seed,
        "workers": args.workers,
        "opponents": args.opponents or "all",
    }
    meta = _write_meta(out, "ablation", params, time.perf_counter() - t0)
    _write_csv(out / "ablation.csv", [r.summary() for r in results])
    _write_csv(out / "ablation_games.csv", games)

    lines = [
        "| Opponent | Games | Full agent wins | Win rate | 95% CI (Wilson) "
        "| Wins moving 1st | Wins moving 2nd | First-mover win rate | Mean moves |",
        "|---|---:|---:|---:|---|---:|---:|---:|---:|",
    ]
    for r in results:
        lines.append(
            f"| {r.b} | {r.games} | {r.a_wins} | {_pct(r.winrate)} | "
            f"{_pct(r.ci_low)} – {_pct(r.ci_high)} | {_split(r)} | "
            f"{_pct(_first_mover_rate(r))} | {r.mean_moves:.1f} |"
        )
    (out / "ablation.md").write_text(
        f"### Ablation ({args.size}×{args.size}, {args.iterations} iterations/move)\n\n"
        + _md_params(meta)
        + "\n"
        + "\n".join(lines)
        + "\n",
        encoding="utf-8",
    )

    plt = _plt()
    fig, ax = plt.subplots(figsize=(7.5, 3.8), dpi=150)
    labels = [r.b for r in results][::-1]
    rates = [100 * r.winrate for r in results][::-1]
    err = [
        [100 * (r.winrate - r.ci_low) for r in results][::-1],
        [100 * (r.ci_high - r.winrate) for r in results][::-1],
    ]
    ax.barh(labels, rates, color=BLUE, height=0.55, xerr=err, ecolor=TEXT_2, capsize=3)
    ax.axvline(50, color=TEXT_2, lw=1, ls="--")
    for y, v in enumerate(rates):
        ax.text(108, y, f"{v:.0f}%", va="center", ha="right", fontsize=8, color=TEXT)
    ax.set_xlim(0, 109)
    ax.set_xticks([0, 25, 50, 75, 100])
    ax.set_xlabel("Win rate of the full agent (%) · error bars: 95% Wilson CI")
    ax.set_title(
        f"Ablation: full agent vs. variants ({args.size}×{args.size}, "
        f"{args.iterations} it/move, {args.games} games each)",
        fontsize=10,
        loc="left",
    )
    _style(ax)
    fig.tight_layout()
    fig.savefig(out / "ablation.png")
    plt.close(fig)


# --------------------------------------------------------------------------- scaling
def scaling(args: argparse.Namespace, out: Path) -> None:
    t0 = time.perf_counter()
    results, games = [], []
    for i, budget in enumerate(args.times):
        cfg = {"time_budget": budget}
        t = time.perf_counter()
        res = run_match(
            AgentSpec(f"full@{budget}s", "bluehex", cfg),
            AgentSpec(f"pure@{budget}s", "pure-mcts", cfg),
            args.scaling_games,
            args.size,
            args.seed + 200_000 + 10_000 * i,
            args.time_workers,
        )
        print(
            f"  {budget:>4}s/move  {_pct(res.winrate):>6} "
            f"[{_pct(res.ci_low)}, {_pct(res.ci_high)}]  ({time.perf_counter() - t:.0f}s)",
            flush=True,
        )
        results.append((budget, res))
        games += _game_rows(res)
    params = {
        "size": args.size,
        "games_per_budget": args.scaling_games,
        "time_budgets_s": args.times,
        "seed": args.seed,
        "workers": args.time_workers,
    }
    meta = _write_meta(out, "scaling", params, time.perf_counter() - t0)
    _write_csv(out / "scaling.csv", [{"time_budget_s": b, **r.summary()} for b, r in results])
    _write_csv(out / "scaling_games.csv", games)
    lines = [
        "| Time / move | Games | Full agent wins | Win rate vs. pure MCTS | 95% CI (Wilson) "
        "| Wins moving 1st | Wins moving 2nd |",
        "|---:|---:|---:|---:|---|---:|---:|",
    ]
    for b, r in results:
        lines.append(
            f"| {b} s | {r.games} | {r.a_wins} | {_pct(r.winrate)} | "
            f"{_pct(r.ci_low)} – {_pct(r.ci_high)} | {_split(r)} |"
        )
    (out / "scaling.md").write_text(
        f"### Scaling: full agent vs. pure MCTS ({args.size}×{args.size})\n\n"
        + _md_params(meta)
        + "\n"
        + "\n".join(lines)
        + "\n",
        encoding="utf-8",
    )

    plt = _plt()
    fig, ax = plt.subplots(figsize=(7, 3.8), dpi=150)
    xs = [b for b, _ in results]
    ys = [100 * r.winrate for _, r in results]
    lo = [100 * r.ci_low for _, r in results]
    hi = [100 * r.ci_high for _, r in results]
    ax.fill_between(xs, lo, hi, color=BLUE, alpha=0.15, lw=0)
    ax.plot(xs, ys, color=BLUE, lw=2, marker="o", ms=8, mec="white", mew=2)
    for x, y in zip(xs, ys, strict=True):
        ax.annotate(
            f"{y:.0f}%",
            (x, y),
            xytext=(0, 9),
            textcoords="offset points",
            ha="center",
            fontsize=8,
            color=TEXT,
        )
    ax.axhline(50, color=TEXT_2, lw=1, ls="--")
    ax.set_xscale("log")
    ax.set_xticks(xs)
    ax.set_xticklabels([f"{x:g}s" for x in xs])
    ax.minorticks_off()
    ax.set_ylim(0, 105)
    ax.set_xlabel("Time budget per move (log scale) · band: 95% Wilson CI")
    ax.set_ylabel("Win rate vs. pure MCTS (%)")
    ax.set_title(
        f"Scaling with thinking time ({args.size}×{args.size}, "
        f"{args.scaling_games} games per budget)",
        fontsize=10,
        loc="left",
    )
    ax.grid(axis="y", color=GRID, lw=0.8)
    _style(ax)
    fig.tight_layout()
    fig.savefig(out / "scaling.png")
    plt.close(fig)


# --------------------------------------------------------------------------- perf
def _perf_positions(size: int, n: int, seed: int) -> list[list[list[int]]]:
    rng = random.Random(seed)
    positions = [empty_board(size)]
    while len(positions) < n:
        board = empty_board(size)
        stones = rng.randrange(size, size * size // 3 + 1)
        cells = rng.sample(range(size * size), stones)
        for i, a in enumerate(cells):
            board[a // size][a % size] = 1 if i % 2 == 0 else -1
        if winner(board) == 0:
            positions.append(board)
    return positions


def perf(args: argparse.Namespace, out: Path) -> None:
    t0 = time.perf_counter()
    rows = []
    for size in args.perf_sizes:
        positions = _perf_positions(size, args.perf_positions, args.seed + size)
        for variant, cls in (("incremental", BlueHexAgent), ("rebuild", RebuildUFAgent)):
            rates = []
            for k, board in enumerate(positions):
                cfg = AgentConfig(time_budget=args.perf_time, use_tactics=False, seed=k)
                res = cls(cfg).search(board, 1)
                rates.append(res.iterations / res.elapsed)
            rows.append(
                {
                    "size": size,
                    "uf": variant,
                    "positions": len(positions),
                    "mean_it_per_s": round(statistics.mean(rates), 1),
                    "min_it_per_s": round(min(rates), 1),
                    "max_it_per_s": round(max(rates), 1),
                }
            )
            print(f"  {size}x{size} {variant:<11} {statistics.mean(rates):>9.0f} it/s", flush=True)
    params = {
        "sizes": args.perf_sizes,
        "positions_per_size": args.perf_positions,
        "time_per_search_s": args.perf_time,
        "seed": args.seed,
    }
    meta = _write_meta(out, "perf", params, time.perf_counter() - t0)
    _write_csv(out / "perf.csv", rows)

    by = {(r["size"], r["uf"]): r["mean_it_per_s"] for r in rows}
    lines = [
        "| Board | Incremental UF (it/s) | Rebuilt UF (it/s) | Speed-up |",
        "|---|---:|---:|---:|",
    ]
    for s in args.perf_sizes:
        inc, reb = by[(s, "incremental")], by[(s, "rebuild")]
        lines.append(f"| {s}×{s} | {inc:,.0f} | {reb:,.0f} | {inc / reb:.1f}× |")
    (out / "perf.md").write_text(
        "### MCTS throughput: incremental vs. rebuilt Union-Find\n\n"
        + _md_params(meta)
        + "\n"
        + "\n".join(lines)
        + "\n",
        encoding="utf-8",
    )

    plt = _plt()
    fig, ax = plt.subplots(figsize=(7, 3.8), dpi=150)
    n = len(args.perf_sizes)
    width = 0.38
    xs = list(range(n))
    inc = [by[(s, "incremental")] for s in args.perf_sizes]
    reb = [by[(s, "rebuild")] for s in args.perf_sizes]
    ax.bar([x - width / 2 - 0.01 for x in xs], inc, width, color=BLUE, label="Incremental UF")
    ax.bar([x + width / 2 + 0.01 for x in xs], reb, width, color=ORANGE, label="Rebuilt UF")
    for x, a, b in zip(xs, inc, reb, strict=True):
        ax.text(x - width / 2, a * 1.08, f"{a:,.0f}", ha="center", fontsize=8, color=TEXT)
        ax.text(x + width / 2, b * 1.08, f"{b:,.0f}", ha="center", fontsize=8, color=TEXT)
        ax.text(
            x, max(a, b) * 2.0, f"{a / b:.1f}×", ha="center", fontsize=9, color=TEXT, weight="bold"
        )
    ax.set_yscale("log")
    ax.set_ylim(min(reb) / 3, max(inc) * 5)
    ax.set_xticks(xs)
    ax.set_xticklabels([f"{s}×{s}" for s in args.perf_sizes])
    ax.set_ylabel("MCTS iterations / second (log)")
    ax.set_title("Incremental vs. rebuilt Union-Find (higher is better)", fontsize=10, loc="left")
    ax.legend(frameon=False, fontsize=8, loc="upper right", labelcolor=TEXT)
    ax.grid(axis="y", color=GRID, lw=0.8)
    _style(ax)
    fig.tight_layout()
    fig.savefig(out / "perf.png")
    plt.close(fig)


def throughput(args: argparse.Namespace, out: Path) -> None:
    """Search speed of the full agent vs. pure MCTS under the same time budget.

    Explains the scaling benchmark: at equal *time*, a slower agent gets fewer
    iterations per move.
    """
    from bluehex.baselines import PureMCTSAgent

    t0 = time.perf_counter()
    rows = []
    positions = _perf_positions(args.size, args.perf_positions, args.seed + 7)
    variants = (
        (
            "full agent",
            lambda k: BlueHexAgent(
                AgentConfig(time_budget=args.perf_time, seed=k, use_tactics=False)
            ),
        ),
        (
            "full agent without RAVE",
            lambda k: BlueHexAgent(
                AgentConfig(time_budget=args.perf_time, seed=k, use_tactics=False, use_rave=False)
            ),
        ),
        ("pure MCTS", lambda k: PureMCTSAgent(AgentConfig(time_budget=args.perf_time, seed=k))),
    )
    for name, make in variants:
        rates = []
        for k, board in enumerate(positions):
            res = make(k).search(board, 1)
            rates.append(res.iterations / res.elapsed)
        rows.append(
            {
                "agent": name,
                "size": args.size,
                "positions": len(positions),
                "mean_it_per_s": round(statistics.mean(rates), 1),
            }
        )
        print(f"  {name:<24} {statistics.mean(rates):>8.0f} it/s", flush=True)
    params = {
        "size": args.size,
        "positions": args.perf_positions,
        "time_per_search_s": args.perf_time,
        "seed": args.seed,
    }
    meta = _write_meta(out, "throughput", params, time.perf_counter() - t0)
    _write_csv(out / "throughput.csv", rows)
    base = rows[-1]["mean_it_per_s"]
    lines = ["| Agent | Iterations / s | Relative to pure MCTS |", "|---|---:|---:|"]
    for r in rows:
        lines.append(
            f"| {r['agent']} | {r['mean_it_per_s']:,.0f} | {r['mean_it_per_s'] / base:.2f}× |"
        )
    (out / "throughput.md").write_text(
        f"### Search throughput at equal time ({args.size}×{args.size}, tactics off)\n\n"
        + _md_params(meta)
        + "\n"
        + "\n".join(lines)
        + "\n",
        encoding="utf-8",
    )


# --------------------------------------------------------------------------- generic matchups
def _matchups(
    name: str,
    title: str,
    jobs: list[dict],
    args: argparse.Namespace,
    out: Path,
    seed_base: int = 300_000,
) -> list[tuple[dict, MatchResult]]:
    """Run ``jobs`` (dicts with a, b, size, swap) and write ``<name>.{csv,md}`` etc."""
    t0 = time.perf_counter()
    done, games = [], []
    for i, job in enumerate(jobs):
        t = time.perf_counter()
        res = run_match(
            job["a"], job["b"], args.games, job["size"],
            args.seed + seed_base + 10_000 * i, args.workers, swap_rule=job["swap"],
        )  # fmt: skip
        swaps = sum(r.swapped for r in res.records)
        print(
            f"  {job['size']}x{job['size']} swap={int(job['swap'])} {res.a} vs {res.b:<24} "
            f"{_pct(res.winrate):>6} [{_pct(res.ci_low)}, {_pct(res.ci_high)}] "
            f"swaps={swaps} ({time.perf_counter() - t:.0f}s)",
            flush=True,
        )
        done.append((job, res))
        games += [{**row, "swap_rule": int(job["swap"])} for row in _game_rows(res)]
    params = {
        "games_per_matchup": args.games,
        "iterations_per_move": args.iterations,
        "seed": args.seed,
        "workers": args.workers,
        "matchups": [f"{j['a'].label} vs {j['b'].label} @{j['size']} swap={j['swap']}"
                     for j in jobs],
    }  # fmt: skip
    meta = _write_meta(out, name, params, time.perf_counter() - t0)
    _write_csv(
        out / f"{name}.csv",
        [{"size": j["size"], "swap_rule": int(j["swap"]), **r.summary(),
          "swaps": sum(x.swapped for x in r.records)} for j, r in done],
    )  # fmt: skip
    _write_csv(out / f"{name}_games.csv", games)
    lines = [
        "| Board | Swap | Agent A | Agent B | Games | A win rate | 95% CI (Wilson) "
        "| A wins moving 1st | A wins moving 2nd | First-mover win rate | Swaps | Mean moves |",
        "|---|---|---|---|---:|---:|---|---:|---:|---:|---:|---:|",
    ]
    for job, r in done:
        lines.append(
            f"| {job['size']}×{job['size']} | {'yes' if job['swap'] else 'no'} | {r.a} | {r.b} "
            f"| {r.games} | {_pct(r.winrate)} | {_pct(r.ci_low)} – {_pct(r.ci_high)} "
            f"| {_split(r)} | {_pct(_first_mover_rate(r))} "
            f"| {sum(x.swapped for x in r.records)} | {r.mean_moves:.1f} |"
        )
    (out / f"{name}.md").write_text(
        f"### {title}\n\n" + _md_params(meta) + "\n" + "\n".join(lines) + "\n",
        encoding="utf-8",
    )
    return done


def _budget(args: argparse.Namespace) -> dict:
    return {"max_iterations": args.iterations, "time_budget": None}


def filter_suite(args: argparse.Namespace, out: Path) -> None:
    """Does the candidate filter explain the loss against pure MCTS at high budgets?"""
    b = _budget(args)
    nofilter = {"use_candidate_filtering": False}
    jobs = [
        {"a": AgentSpec("full, no filter", "bluehex", {**b, **nofilter}),
         "b": AgentSpec("pure MCTS", "pure-mcts", b)},
        {"a": AgentSpec("pure MCTS (filter)", "pure-mcts", b),
         "b": AgentSpec("pure MCTS, no filter", "pure-mcts", {**b, **nofilter})},
    ]  # fmt: skip
    for job in jobs:
        job.update(size=args.size, swap=False)
    _matchups("filter", f"Candidate filtering ({args.iterations} iterations/move)", jobs,
              args, out)  # fmt: skip


def core_suite(args: argparse.Namespace, out: Path) -> None:
    """BlueHexAgent with RAVE, tactics and ordering off vs. PureMCTSAgent (expected: ~50%)."""
    b = _budget(args)
    stripped = {**b, "use_rave": False, "use_tactics": False, "dijkstra_ordering": "off"}
    jobs = [
        {
            "a": AgentSpec("BlueHexAgent, RAVE/tactics/ordering off", "bluehex", stripped),
            "b": AgentSpec("pure MCTS", "pure-mcts", b),
            "size": args.size,
            "swap": False,
        }
    ]
    _matchups("core", f"Core equivalence ({args.iterations} iterations/move)", jobs, args, out)


# Pure MCTS settings in BlueHexAgent form: RAVE, tactics and ordering off.
_PURE = {"use_rave": False, "use_tactics": False, "dijkstra_ordering": "off"}


def addone_suite(args: argparse.Namespace, out: Path) -> None:
    """Add-one design: pure MCTS plus a single component, each vs. pure MCTS."""
    b = _budget(args)
    adds = [
        ("pure + RAVE", {"use_rave": True}),
        ("pure + tactics", {"use_tactics": True}),
        ("pure + ordering", {"dijkstra_ordering": "fixed"}),
    ]
    ref = AgentSpec("pure MCTS", "pure-mcts", b)
    jobs = [
        {"a": AgentSpec(label, "bluehex", {**b, **_PURE, **extra}), "b": ref,
         "size": args.size, "swap": False}
        for label, extra in adds
    ]  # fmt: skip
    _matchups("addone", f"Add-one ({args.iterations} iterations/move)", jobs, args, out,
              seed_base=400_000)  # fmt: skip


def tactics_split_suite(args: argparse.Namespace, out: Path) -> None:
    """Pure MCTS plus one kind of tactic, each vs. pure MCTS."""
    b = _budget(args)
    on = {**_PURE, "use_tactics": True}
    adds = [
        ("pure + save_bridge only", {**on, "tactic_win_block": False}),
        ("pure + win/block in 1 only", {**on, "tactic_save_bridge": False}),
    ]
    ref = AgentSpec("pure MCTS", "pure-mcts", b)
    jobs = [
        {"a": AgentSpec(label, "bluehex", {**b, **extra}), "b": ref,
         "size": args.size, "swap": False}
        for label, extra in adds
    ]  # fmt: skip
    _matchups("tactics_split", f"Tactics split ({args.iterations} iterations/move)", jobs,
              args, out, seed_base=500_000)  # fmt: skip


def nobridge_suite(args: argparse.Namespace, out: Path) -> None:
    """Full agent without the bridge-saving tactic vs. pure MCTS."""
    b = _budget(args)
    jobs = [
        {
            "a": AgentSpec("full, no save_bridge", "bluehex", {**b, "tactic_save_bridge": False}),
            "b": AgentSpec("pure MCTS", "pure-mcts", b),
            "size": args.size,
            "swap": False,
        }
    ]
    _matchups("nobridge", f"Full agent without save_bridge ({args.iterations} iterations/move)",
              jobs, args, out, seed_base=600_000)  # fmt: skip


def swap_suite(args: argparse.Namespace, out: Path) -> None:
    """Key matchups with and without the swap rule, on several board sizes."""
    b = _budget(args)
    full = AgentSpec("full", "bluehex", b)
    opponents = [
        AgentSpec("full (mirror)", "bluehex", b),
        AgentSpec("no RAVE", "bluehex", {**b, "use_rave": False}),
        AgentSpec("pure MCTS", "pure-mcts", b),
    ]
    jobs = [
        {"a": full, "b": opp, "size": size, "swap": swap}
        for size in args.swap_sizes
        for swap in (False, True)
        for opp in opponents
    ]
    _matchups("swap", f"Swap rule ({args.iterations} iterations/move)", jobs, args, out)


def cexplore_suite(args: argparse.Namespace, out: Path) -> None:
    """Sweep the UCB1 exploration constant with and without RAVE, against pure MCTS (C=1)."""
    b = _budget(args)
    ref = AgentSpec("pure MCTS (C=1.0)", "pure-mcts", b)
    jobs = [
        {"a": AgentSpec(f"full, C={c}, RAVE {'on' if rave else 'off'}", "bluehex",
                        {**b, "c_explore": c, "use_rave": rave}),
         "b": ref, "size": args.size, "swap": False, "c": c, "rave": rave}
        for rave in (True, False)
        for c in args.c_values
    ]  # fmt: skip
    done = _matchups(
        "cexplore", f"Exploration constant sweep ({args.iterations} iterations/move)",
        jobs, args, out,
    )  # fmt: skip

    plt = _plt()
    fig, ax = plt.subplots(figsize=(7, 3.8), dpi=150)
    for rave, color, label in ((True, BLUE, "RAVE on"), (False, ORANGE, "RAVE off")):
        pts = [(j["c"], r) for j, r in done if j["rave"] is rave]
        xs = [c for c, _ in pts]
        ax.fill_between(xs, [100 * r.ci_low for _, r in pts], [100 * r.ci_high for _, r in pts],
                        color=color, alpha=0.12, lw=0)  # fmt: skip
        ax.plot(xs, [100 * r.winrate for _, r in pts], color=color, lw=2, marker="o", ms=8,
                mec="white", mew=2, label=label)  # fmt: skip
        last_c, last_r = pts[-1]
        ax.annotate(label, (last_c, 100 * last_r.winrate), xytext=(8, 0),
                    textcoords="offset points", va="center", fontsize=8, color=TEXT)  # fmt: skip
    ax.axhline(50, color=TEXT_2, lw=1, ls="--")
    ax.set_xticks(args.c_values)
    ax.set_xlim(min(args.c_values) - 0.1, max(args.c_values) + 0.35)
    ax.set_ylim(0, 105)
    ax.set_xlabel("Exploration constant C · bands: 95% Wilson CI")
    ax.set_ylabel("Win rate vs. pure MCTS, C=1 (%)")
    ax.set_title(
        f"C sweep ({args.size}×{args.size}, {args.iterations} it/move, {args.games} games each)",
        fontsize=10, loc="left",
    )  # fmt: skip
    ax.legend(frameon=False, fontsize=8, loc="lower left", labelcolor=TEXT)
    ax.grid(axis="y", color=GRID, lw=0.8)
    _style(ax)
    fig.tight_layout()
    fig.savefig(out / "cexplore.png")
    plt.close(fig)


# --------------------------------------------------------------------------- CLI
def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    p.add_argument("--quick", action="store_true", help="tiny run (a few minutes)")
    p.add_argument(
        "--only",
        nargs="+",
        choices=["ablation", "scaling", "perf", "throughput", *OPT_IN],
        help="suites to run (default: the four standard ones; filter/swap/cexplore are opt-in)",
    )
    p.add_argument("--swap-sizes", type=int, nargs="+", default=[7, 9])
    p.add_argument("--c-values", type=float, nargs="+", default=[0.3, 0.5, 1.0, 1.4])
    p.add_argument("--out", type=Path, help="output dir (default results/ or results/quick/)")
    p.add_argument("--size", type=int, default=7)
    p.add_argument("--games", type=int, default=100, help="games per ablation matchup")
    p.add_argument("--iterations", type=int, default=1000, help="MCTS iterations per move")
    p.add_argument("--opponents", nargs="+", help="ablation: only these opponent labels")
    p.add_argument("--times", type=float, nargs="+", default=[0.1, 0.5, 1.0, 2.0])
    p.add_argument("--scaling-games", type=int, default=100)
    p.add_argument("--perf-sizes", type=int, nargs="+", default=[5, 7, 9, 11])
    p.add_argument("--perf-positions", type=int, default=5)
    p.add_argument("--perf-time", type=float, default=2.0, help="seconds per perf search")
    p.add_argument("--seed", type=int, default=0)
    cpus = os.cpu_count() or 2
    p.add_argument(
        "--workers",
        type=int,
        default=max(1, cpus - 2),
        help="processes for iteration-bounded matches",
    )
    p.add_argument(
        "--time-workers",
        type=int,
        default=max(1, cpus // 2),
        help="processes for time-bounded matches (keep <= physical cores)",
    )
    return p


def main(argv: list[str] | None = None) -> None:
    args = build_parser().parse_args(argv)
    if args.quick:
        args.games = 12
        args.iterations = 200
        args.times = [0.05, 0.1, 0.2]
        args.scaling_games = 8
        args.perf_sizes = [5, 7]
        args.perf_positions = 2
        args.perf_time = 0.3
    out = args.out or Path("results") / ("quick" if args.quick else "")
    out.mkdir(parents=True, exist_ok=True)
    suites = (
        ("ablation", ablation),
        ("scaling", scaling),
        ("perf", perf),
        ("throughput", throughput),
        ("filter", filter_suite),
        ("swap", swap_suite),
        ("cexplore", cexplore_suite),
        ("core", core_suite),
        ("addone", addone_suite),
        ("tactics_split", tactics_split_suite),
        ("nobridge", nobridge_suite),
    )
    for name, fn in suites:
        if (args.only and name not in args.only) or (not args.only and name in OPT_IN):
            continue
        _AC_AT_START["value"] = _on_ac_power()
        print(f"[{name}]", flush=True)
        fn(args, out)
    print(f"done -> {out}")


if __name__ == "__main__":
    main()
