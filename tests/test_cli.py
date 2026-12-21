"""CLI helpers and a scripted terminal game."""

from __future__ import annotations

import pytest

from bluehex import cli
from bluehex.board import empty_board


def test_coord_roundtrip() -> None:
    for size in (3, 7, 13):
        for action in range(size * size):
            assert cli.parse_coord(cli.format_coord(action, size), size) == action
    assert cli.parse_coord(" C4 ", 7) == 3 * 7 + 2


@pytest.mark.parametrize("text", ["", "4c", "c0", "h1", "a8", "zz9"])
def test_parse_coord_rejects(text: str) -> None:
    with pytest.raises(ValueError):
        cli.parse_coord(text, 7)


def test_render_shifts_rows_and_marks_last_move() -> None:
    board = empty_board(3)
    board[1][1] = -1
    board[0][0] = 1
    out = cli.render(board, last=4).splitlines()
    assert out[0].strip() == "a b c"
    assert out[2] == " 1 R| R . . |R"
    assert out[3] == "  2 R| . b . |R"  # shifted one column right, last move lowercase
    assert out[4].startswith("   3 R|")


def _scripted(moves: list[str]):
    it = iter(moves)
    return lambda prompt: next(it)


def test_play_full_game_human_blue_wins_or_loses() -> None:
    lines: list[str] = []
    # Human (blue, moves first) plays straight down column b; agent answers in between.
    winner = cli.play(
        size=3,
        time_budget=0.05,
        human_color="blue",
        first="blue",
        seed=0,
        input_fn=_scripted(["zz", "b1", "b1", "b2", "b3", "a1", "a2", "a3", "c1", "c2", "c3"]),
        output=lines.append,
    )
    text = "\n".join(lines)
    assert winner in (1, -1)
    assert "expected a coordinate" in text  # 'zz'
    assert "occupied" in text  # second 'b1'
    assert "wins!" in text


def test_play_quit() -> None:
    lines: list[str] = []
    assert cli.play(3, 0.05, "red", input_fn=_scripted(["q"]), output=lines.append) == 0
    assert lines[-1] == "Bye."


def test_main_validates_args(capsys) -> None:
    with pytest.raises(SystemExit):
        cli.main(["play", "--size", "2"])
    with pytest.raises(SystemExit):
        cli.main(["play", "--time", "0"])
    with pytest.raises(SystemExit):
        cli.main([])


def test_main_play_handles_eof(monkeypatch) -> None:
    def eof(prompt: str) -> str:
        raise EOFError

    monkeypatch.setattr("builtins.input", eof)
    assert cli.main(["play", "--size", "3", "--time", "0.05"]) == 0


def test_bench_forwards_args(monkeypatch) -> None:
    calls = []
    monkeypatch.setattr(cli.subprocess, "call", lambda cmd: calls.append(cmd) or 0)
    assert cli.main(["bench", "--quick", "--only", "perf"]) == 0
    assert calls[0][1].endswith("run_all.py") and calls[0][2:] == ["--quick", "--only", "perf"]
