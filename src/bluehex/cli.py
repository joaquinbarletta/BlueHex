"""Command-line interface: ``bluehex play`` and ``bluehex bench``."""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

from bluehex.agent import AgentConfig, BlueHexAgent
from bluehex.board import Board
from bluehex.game import HexGame, IllegalMoveError

COLORS = {"red": 1, "blue": -1}
GLYPHS = {1: "R", -1: "B", 0: "."}
_COORD = re.compile(r"^\s*([a-zA-Z])\s*(\d{1,2})\s*$")


def format_coord(action: int, size: int) -> str:
    """``row * size + col`` -> ``'c4'`` (column letter, 1-based row)."""
    row, col = divmod(action, size)
    return f"{chr(ord('a') + col)}{row + 1}"


def parse_coord(text: str, size: int) -> int:
    """``'c4'`` -> action. Raises ``ValueError`` on malformed or off-board input."""
    match = _COORD.match(text)
    if not match:
        raise ValueError(f"expected a coordinate like 'c4', got {text!r}")
    col = ord(match.group(1).lower()) - ord("a")
    row = int(match.group(2)) - 1
    if not (0 <= row < size and 0 <= col < size):
        raise ValueError(f"{text.strip()} is off the {size}x{size} board")
    return row * size + col


def render(board: Board, last: int | None = None) -> str:
    """ASCII hex board: each row shifted right; R connects left-right, B top-bottom."""
    size = len(board)
    letters = " ".join(chr(ord("a") + c) for c in range(size))
    lines = [f"      {letters}", f"      {'B ' * size}".rstrip()]
    for r in range(size):
        cells = []
        for c in range(size):
            glyph = GLYPHS[board[r][c]]
            if last is not None and r * size + c == last:
                glyph = glyph.lower()
            cells.append(glyph)
        lines.append(f"{' ' * r}{r + 1:>2} R| {' '.join(cells)} |R")
    lines.append(f"{' ' * (size + 5)}{'B ' * size}".rstrip())
    return "\n".join(lines)


def play(
    size: int,
    time_budget: float,
    human_color: str,
    first: str = "red",
    seed: int | None = None,
    input_fn: Callable[[str], str] | None = None,
    output: Callable[[str], None] = print,
) -> int:
    """Interactive game in the terminal. Returns the winner (``1`` red, ``-1`` blue)."""
    input_fn = input_fn or input
    human = COLORS[human_color]
    agent = BlueHexAgent(AgentConfig(time_budget=time_budget, seed=seed))
    game = HexGame(size, first_player=COLORS[first])
    output("Red (R) connects LEFT-RIGHT, Blue (B) connects TOP-BOTTOM.")
    output(f"You are {human_color}. Enter moves like 'c4'; 'q' quits. Last move in lowercase.\n")
    last = None
    while not game.is_over:
        output(render(game.board, last))
        if game.to_move == human:
            text = input_fn(f"{human_color} > ").strip()
            if text.lower() in {"q", "quit", "exit"}:
                output("Bye.")
                return 0
            try:
                action = parse_coord(text, size)
                game.play(action)
            except (ValueError, IllegalMoveError) as exc:
                output(f"  ! {exc}")
                continue
        else:
            output("Agent is thinking...")
            result = agent.search(game.board, game.to_move)
            game.play(result.action)
            action = result.action
            output(
                f"Agent plays {format_coord(action, size)} "
                f"({result.source}, {result.iterations} iterations, {result.elapsed:.1f}s)"
            )
        last = action
    output(render(game.board, last))
    name = "Red" if game.winner == 1 else "Blue"
    output(f"\n*** {name} wins! {'You win!' if game.winner == human else 'The agent wins.'} ***")
    return game.winner


def _bench_script() -> Path:
    candidates = [
        Path(__file__).resolve().parents[2] / "benchmarks" / "run_all.py",
        Path.cwd() / "benchmarks" / "run_all.py",
    ]
    for path in candidates:
        if path.exists():
            return path
    raise SystemExit("benchmarks/run_all.py not found: run `bluehex bench` from the repo root")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="bluehex", description="Hex agent (MCTS + RAVE)")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("play", help="play against the agent in the terminal")
    p.add_argument("--size", type=int, default=7, help="board size (3-13)")
    p.add_argument("--time", type=float, default=2.0, help="agent seconds per move")
    p.add_argument("--human-color", choices=sorted(COLORS), default="red")
    p.add_argument("--first", choices=sorted(COLORS), default="red", help="who moves first")
    p.add_argument("--seed", type=int, default=None)

    sub.add_parser(
        "bench",
        help="run benchmarks/run_all.py (all extra args are forwarded)",
        add_help=False,
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    parser = build_parser()
    if argv and argv[0] == "bench":
        cmd = [sys.executable, str(_bench_script()), *argv[1:]]
        return subprocess.call(cmd)
    args = parser.parse_args(argv)
    if not 3 <= args.size <= 13:
        parser.error("--size must be between 3 and 13")
    if args.time <= 0:
        parser.error("--time must be positive")
    try:
        play(args.size, args.time, args.human_color, args.first, args.seed)
    except (KeyboardInterrupt, EOFError):
        print("\nBye.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
