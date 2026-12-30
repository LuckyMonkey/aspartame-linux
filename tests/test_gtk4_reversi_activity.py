import json
import random
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "packages/gtk4-reversi-activity"
sys.path.insert(0, str(PACKAGE))
from reversi_model import SIZE, Reversi, choose_move, count, moves  # noqa: E402
from gtk4_activity_harness import needs_gtk4, run  # noqa: E402


def board(*rows):
    """A board from strings of . 1 2; missing rows are empty."""
    rows = list(rows) + ["." * SIZE] * (SIZE - len(rows))
    return [[0 if c == "." else int(c) for c in row] for row in rows]


def game_with(rows, player=1):
    game = Reversi()
    game.board, game.player = rows, player
    return game


def test_the_opening_is_the_gtk3_one():
    game = Reversi()
    assert game.player == 1 and game.count(1) == game.count(2) == 2
    assert game.board[3][3] == game.board[4][4] == 2 and game.board[3][4] == game.board[4][3] == 1
    assert set(game.moves()) == {(3, 2), (2, 3), (5, 4), (4, 5)}


def test_a_move_turns_lines_in_every_direction():
    rows = ["." * 8, ".1.1.1..", "..222...", ".12.21..", "..222...", ".1.1.1.."]
    game = game_with(board(*rows))
    assert len(game.play(3, 3)) == 8
    assert game.count(2) == 0 and game.over and game.winner == 1


def test_a_line_needs_a_piece_at_the_far_end():
    assert moves(board("22222222"), 1) == {}
    assert moves(board(".222222."), 1) == {}
    assert set(moves(board(".2222221"), 1)) == {(0, 0)}


def test_moves_without_a_capture_are_refused():
    game = Reversi()
    for square in ((0, 0), (3, 3), (2, 2)):
        with pytest.raises(ValueError):
            game.play(*square)
    assert game.player == 1


def test_a_player_without_a_move_waits():
    blocked = game_with(board("12......", "........", "12......"))
    blocked.play(2, 0)
    assert blocked.player == 1 and not blocked.over and set(blocked.moves()) == {(2, 2)}


def test_the_computer_takes_a_corner_and_counts_the_ending():
    corner = game_with(board(".1222...", "..1.....", "...2....", "...12...", "...21..."), 2)
    assert (0, 0) in corner.moves() and choose_move(corner) == (0, 0)
    # With four squares left or fewer it plays as well as counting every ending by hand.
    for seed in range(5):
        game = Reversi()
        rng = random.Random(seed)
        while count(game.board, 0) > 4 and not game.over:
            game.play(*rng.choice(sorted(game.moves())))
        if game.over:
            continue
        me = game.player

        def best(at):
            if at.over:
                return at.count(me) - at.count(3 - me)
            results = []
            for move in at.moves():
                after = game_with([list(row) for row in at.board], at.player)
                after.play(*move)
                results.append(best(after))
            return max(results) if at.player == me else min(results)

        reached = game_with([list(row) for row in game.board], me)
        reached.play(*choose_move(reached))
        assert best(reached) == best(game)


def test_the_computer_beats_a_random_player():
    won = 0
    for seed in range(10):
        rng, game = random.Random(seed), Reversi()
        while not game.over:
            game.play(*(choose_move(game, rng) if game.player == 2 else rng.choice(sorted(game.moves()))))
        assert not moves(game.board, 1) and not moves(game.board, 2)
        won += game.winner == 2
    assert won >= 8


def test_saved_games_open_also_older_ones():
    game = Reversi()
    game.play(3, 2)
    again = Reversi.from_payload(json.loads(json.dumps(game.to_payload())))
    assert (again.board, again.player, again.over) == (game.board, game.player, False)
    first = Reversi.from_payload({"board": game.board, "player": 2})
    assert first.board == game.board and first.player == 2


@pytest.mark.parametrize("change", [
    {"version": 3}, {"player": 0}, {"player": True}, {"player": "1"}, {"board": []},
    {"board": [[0] * 8] * 8}, {"board": [[3] * 8] * 8}, {"board": [[1.0] * 8] * 8}, {"board": [[1] * 7] * 8},
])
def test_malformed_games_raise(change):
    with pytest.raises(ValueError):
        Reversi.from_payload(dict(Reversi().to_payload(), **change))


@needs_gtk4
def test_activity_plays_saves_and_restores(tmp_path):
    out = run("gtk4-reversi-activity", f"""
        import json
        from gi.repository import Gdk
        from reversiactivity4 import ReversiActivity
        a = ReversiActivity(None)
        print("start", a.status.get_text(), a.score.get_text())
        a._choose((0, 0)); print("no", a.status.get_text())
        a._key(None, Gdk.KEY_Return, 0, 0)
        print("moved", a.status.get_text(), a.score.get_text(), bool(a._timer))
        a.opponent.set_selected(1)
        print("computer", a.status.get_text(), bool(a._timer))
        a._choose((2, 2)); print("wait", a.status.get_text())
        a._stop(); a._computer_move()
        print("answered", a.status.get_text(), a.game.player)
        red = Gdk.RGBA(); red.parse("#cc0000"); a.color_buttons["player1"].set_rgba(red)
        blue = Gdk.RGBA(); blue.parse("#0000ff"); a.color_buttons["player2"].set_rgba(blue)
        print("colours", a.colors["player1"], a.colors["player2"], a.status.get_text())
        a.sound.set_active(False)
        a.write_file({str(tmp_path / 'r.json')!r})
        b = ReversiActivity(None)
        b.read_file({str(tmp_path / 'r.json')!r})
        print("restored", b.game.board == a.game.board, b.opponent.get_selected(), b.colors == a.colors, b.sound.get_active())
        button(b, "New game").emit("clicked")
        print("new", b.score.get_text())
        json.dump({{"board": a.game.board, "player": 2}}, open({str(tmp_path / 'old')!r}, "w"))
        b.read_file({str(tmp_path / 'old')!r})
        print("first", b.colors["player1"], b.game.player, b.opponent.get_selected(), b.game.board == a.game.board)
        open({str(tmp_path / 'bad')!r}, "wb").write(b"\\xff\\xfe not a game")
        try:
            b.read_file({str(tmp_path / 'bad')!r})
        except ValueError:
            print("refused")
        b.game.board = [[1] * 8 for _ in range(8)]; b.game.over = True; b._refresh()
        print("end", b.status.get_text())
        b._key(None, Gdk.KEY_space, 0, 0); print("again", b.game.over)
    """)
    assert "start Player 1: put a piece on a square with a dot. Pieces: player 1 2, player 2 2" in out
    assert "no Choose a square with a dot" in out
    assert "moved Player 1 turned over 1. Player 2: put a piece on a square with a dot. Pieces: player 1 4, player 2 1 False" in out
    assert "computer The computer is thinking. True" in out and "wait Wait for the computer." in out
    assert "answered The computer turned over 1. Player 1:" in out
    assert "colours #cc0000 #000000 The players and the board need different colours." in out
    assert "restored True 1 True False" in out
    assert "new Pieces: player 1 2, the computer 2" in out
    assert "first #000000 2 0 True" in out
    assert "refused" in out
    assert "end Game over. Player 1 wins with 64 pieces to 0." in out and "again False" in out


def test_bundle_is_registered_and_brings_its_sounds():
    info = (PACKAGE / "activity/activity.info").read_text()
    assert "bundle_id = net.coderanger.olpc.reversi" in info
    assert "reversiactivity4.ReversiActivity" in info
    assert "net.coderanger.olpc.reversi" in (ROOT / "scripts/sugar-gtk4-activity-matrix.sh").read_text()
    for name in ("clapping", "putdownflip", "putdownflip2", "putdownflip3"):
        assert (PACKAGE / "data" / (name + ".ogg")).read_bytes().startswith(b"OggS")
