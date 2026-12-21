"""Tournaments between agents with colour/first-move balancing and Wilson CIs."""

from __future__ import annotations

import math
import multiprocessing as mp
from collections.abc import Iterable
from dataclasses import asdict, dataclass, field
from typing import Any

from bluehex.agent import AgentConfig, BlueHexAgent
from bluehex.baselines import PureMCTSAgent, RandomAgent
from bluehex.game import GameRecord, Player, play_game

AGENT_KINDS = ("bluehex", "pure-mcts", "random")


@dataclass(frozen=True)
class AgentSpec:
    """Picklable recipe for an agent: ``kind`` plus :class:`AgentConfig` overrides."""

    label: str
    kind: str = "bluehex"
    config: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.kind not in AGENT_KINDS:
            raise ValueError(f"unknown agent kind {self.kind!r}")

    def build(self, seed: int | None) -> Player:
        """Instantiate the agent with ``seed``."""
        if self.kind == "random":
            return RandomAgent(seed)
        cfg = AgentConfig(**{**self.config, "seed": seed})
        return PureMCTSAgent(cfg) if self.kind == "pure-mcts" else BlueHexAgent(cfg)


@dataclass(frozen=True)
class MatchResult:
    """Aggregate of a match from agent ``a``'s point of view."""

    a: str
    b: str
    games: int
    a_wins: int
    winrate: float
    ci_low: float
    ci_high: float
    a_wins_moving_first: int
    games_a_first: int
    mean_moves: float
    a_time: float
    b_time: float
    records: list[GameRecord] = field(default_factory=list, repr=False)

    def summary(self) -> dict[str, Any]:
        """Flat dict without per-game records (for CSV)."""
        d = asdict(self)
        d.pop("records")
        return d


def wilson_interval(wins: int, n: int, z: float = 1.959964) -> tuple[float, float]:
    """Wilson score interval for a binomial proportion (95% by default)."""
    if n == 0:
        return 0.0, 1.0
    p = wins / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    # Clamp so the interval always contains p (floating point can leave it 1 ulp short).
    return max(0.0, min(p, centre - half)), min(1.0, max(p, centre + half))


def schedule(n_games: int) -> list[tuple[int, int]]:
    """``(a_player, first_player)`` per game, cycling through all four combinations."""
    combos = [(1, 1), (-1, -1), (1, -1), (-1, 1)]
    return [combos[i % 4] for i in range(n_games)]


def _play_one(args: tuple[AgentSpec, AgentSpec, int, int, int, int, bool]) -> GameRecord:
    spec_a, spec_b, size, a_player, first_player, seed, swap_rule = args
    agent_a = spec_a.build(2 * seed)
    agent_b = spec_b.build(2 * seed + 1)
    return play_game(
        agent_a, agent_b, size, a_player=a_player, first_player=first_player, swap_rule=swap_rule
    )


def _pool_map(func, items: list, workers: int) -> Iterable:
    if workers <= 1:
        return map(func, items)
    ctx = mp.get_context("spawn")  # same behaviour on Windows, macOS and Linux
    pool = ctx.Pool(workers)
    try:
        return pool.map(func, items, chunksize=1)
    finally:
        pool.close()
        pool.join()


def run_match(
    spec_a: AgentSpec,
    spec_b: AgentSpec,
    n_games: int,
    size: int = 7,
    seed: int = 0,
    workers: int = 1,
    swap_rule: bool = False,
) -> MatchResult:
    """Play ``n_games`` between ``a`` and ``b``, alternating colours and who moves first.

    Game ``i`` uses seeds ``2*(seed+i)`` for ``a`` and ``2*(seed+i)+1`` for ``b``, so
    iteration-bounded matches are reproducible regardless of ``workers``.
    """
    jobs = [
        (spec_a, spec_b, size, a_player, first, seed + i, swap_rule)
        for i, (a_player, first) in enumerate(schedule(n_games))
    ]
    records = list(_pool_map(_play_one, jobs, workers))
    a_wins = sum(r.a_won for r in records)
    first_games = [r for r in records if r.first_player == r.a_player]
    low, high = wilson_interval(a_wins, n_games)
    return MatchResult(
        a=spec_a.label,
        b=spec_b.label,
        games=n_games,
        a_wins=a_wins,
        winrate=a_wins / n_games if n_games else 0.0,
        ci_low=low,
        ci_high=high,
        a_wins_moving_first=sum(r.a_won for r in first_games),
        games_a_first=len(first_games),
        mean_moves=sum(len(r.moves) for r in records) / n_games if n_games else 0.0,
        a_time=sum(r.a_time for r in records),
        b_time=sum(r.b_time for r in records),
        records=records,
    )
