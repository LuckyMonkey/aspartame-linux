import json
import pickle
import random
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]
PACKAGE = ROOT / "packages/gtk4-playgo-activity"
sys.path.insert(0, str(PACKAGE))
from go_model import (BLACK, KOMI, PASS, SIZES, WHITE, GoGame, IllegalMove,  # noqa: E402
                      choose_move, load_gtk3_moves)
from gtk4_activity_harness import needs_gtk4, run  # noqa: E402


def game_from(rows, turn=BLACK):
    """A 9-line game from a drawing: X black, O white, anything else empty."""
    game = GoGame(9)
    game.clear({(x, y): BLACK if mark == "X" else WHITE
                for y, row in enumerate(rows) for x, mark in enumerate(row) if mark in "XO"}, turn)
    return game


def test_the_gtk3_board_sizes_are_available():
    assert SIZES == (19, 13, 9) and GoGame().size == 19
    with pytest.raises(ValueError):
        GoGame(5)


def test_a_surrounded_group_is_captured_and_undo_brings_it_back():
    game = game_from(["XOO.", ".XX."])
    before = dict(game.stones)
    assert game.play((3, 0)) == {(1, 0), (2, 0)}
    assert game.captured == {BLACK: 2, WHITE: 0} and (1, 0) not in game.stones
    assert game.undo() and game.stones == before
    assert game.captured == {BLACK: 0, WHITE: 0} and game.turn == BLACK
    assert not game.undo()


def test_one_move_can_capture_two_groups_and_fill_the_last_point():
    game = game_from([".OX", "OX.", "X.."])
    assert game.play((0, 0)) == {(1, 0), (0, 1)}


def test_occupied_points_and_suicide_are_refused():
    game = game_from([".O", "O."])
    with pytest.raises(IllegalMove, match="already"):
        game.play((1, 0))
    with pytest.raises(IllegalMove, match="free point"):
        game.play((0, 0))
    assert game.turn == BLACK and not game.moves


def test_ko_needs_a_move_elsewhere_first():
    game = game_from([".XO.", "X.XO", ".XO."], WHITE)
    assert game.play((1, 1)) == {(2, 1)}
    with pytest.raises(IllegalMove, match="Ko"):
        game.play((2, 1))
    game.play((8, 8)); game.play((8, 0))
    assert game.play((2, 1)) == {(1, 1)}


def test_two_passes_end_the_game_and_the_score_counts_land_prisoners_and_komi():
    game = GoGame(9)
    game.clear({(x, y): BLACK if x == 3 else WHITE for x in (3, 5) for y in range(9)})
    game.captured[BLACK] = 2
    game.pass_turn(); game.pass_turn()
    assert game.over
    assert game.score() == {BLACK: 27 + 2, WHITE: 27 + KOMI}      # the column between belongs to nobody
    with pytest.raises(IllegalMove):
        game.play((0, 0))
    assert game.undo() and not game.over


def test_saved_games_open_with_passes_and_starting_positions():
    game = GoGame(13)
    for move in ((3, 3), PASS, (9, 9), (2, 3)):
        game.pass_turn() if move is PASS else game.play(move)
    again = GoGame.from_payload(json.loads(json.dumps(game.to_payload())))
    assert (again.size, again.stones, again.moves, again.turn) == (13, game.stones, game.moves, game.turn)
    placed = game_from([".O", "X."], WHITE)
    placed.play((4, 4))
    again = GoGame.from_payload(json.loads(json.dumps(placed.to_payload())))
    assert again.stones == placed.stones and again.turn == BLACK
    assert again.undo() and not again.undo()


def test_the_first_gtk4_versions_games_still_open():
    board = [0] * 25
    board[0], board[6], board[12] = 1, 2, 1
    game = GoGame.from_payload({"board": board, "turn": 2})
    assert game.stones == {(2, 2): BLACK, (3, 3): WHITE, (4, 4): BLACK} and game.turn == WHITE


@pytest.mark.parametrize("payload", [
    [], {}, {"board": [0] * 24}, {"board": [3] * 25}, {"version": 3, "size": 9, "moves": []},
    {"version": 2, "size": 5, "moves": []}, {"version": 2, "size": 9, "moves": 4},
    {"version": 2, "size": 9, "moves": [[0, 0], [0, 0]]}, {"version": 2, "size": 9, "moves": [[9, 0]]},
    {"version": 2, "size": 9, "moves": [[1.0, 0]]}, {"version": 2, "size": 9, "moves": [[1]]},
    {"version": 2, "size": 9, "moves": [None, None, None]},
    {"version": 2, "size": 9, "moves": [], "setup": {"B": [[0, 0]], "W": [[0, 0]], "turn": "B"}},
    {"version": 2, "size": 9, "moves": [], "setup": {"B": [], "W": []}},
])
def test_malformed_payloads_raise(payload):
    with pytest.raises(ValueError):
        GoGame.from_payload(payload)


def test_gtk3_games_open_without_running_code():
    moves = [(3, 3), (15, 15), (3, 15)]
    assert load_gtk3_moves(pickle.dumps(moves, pickle.HIGHEST_PROTOCOL)) == moves

    class Bad:
        def __reduce__(self):
            return print, ("ran",)

    for data in (pickle.dumps([Bad()]), pickle.dumps({"a": 1}), pickle.dumps([(1, 2, 3)]), b"\x80junk"):
        with pytest.raises(ValueError):
            load_gtk3_moves(data)


def test_the_computer_captures_and_rescues():
    rng = random.Random(1)
    capture = game_from([".....", ".XOX.", "..X.."], BLACK)
    assert choose_move(capture, rng) == (2, 0)
    rescue = game_from([".....", ".XOX.", "..X.."], WHITE)
    assert choose_move(rescue, rng) == (2, 0)


@pytest.mark.parametrize("seed", range(3))
def test_the_computer_plays_whole_legal_games(seed):
    rng = random.Random(seed)
    game = GoGame(9)
    for _ in range(400):
        if game.over:
            break
        move = choose_move(game, rng)
        game.pass_turn() if move is PASS else game.play(move)
    assert game.over and len(game.stones) > 20


@needs_gtk4
def test_activity_plays_saves_and_restores(tmp_path):
    out = run("gtk4-playgo-activity", f"""
        import pickle
        import random
        from gi.repository import Gdk
        from playgoactivity4 import PlayGoActivity
        random.seed(3)
        a = PlayGoActivity(None)
        a.size_menu.set_selected(2)
        print("size", a.game.size, a.size_menu.get_sensitive())
        for key in (Gdk.KEY_Left, Gdk.KEY_Up, Gdk.KEY_Return):
            assert a._key(None, key, 0, 0)
        print("stone", a.game.stones, a.status.get_text(), a.size_menu.get_sensitive())
        a._place((3, 3))
        print("again", a.status.get_text())
        a.opponent.set_selected(1)
        print("waiting", bool(a._thinking))
        a._place((0, 0))
        print("wait", a.status.get_text())
        a._stop_thinking(); a._computer_move()
        print("answered", len(a.game.moves), a.game.turn)
        a.write_file({str(tmp_path / 'go.json')!r})
        b = PlayGoActivity(None)
        b.read_file({str(tmp_path / 'go.json')!r})
        print("restored", b.game.stones == a.game.stones, b.game.size, b.opponent.get_selected(), b.size_menu.get_selected())
        button(b, "Undo").emit("clicked")
        print("undone", len(b.game.moves), b.game.turn)
        b.opponent.set_selected(0)
        button(b, "Pass").emit("clicked"); button(b, "Pass").emit("clicked")
        print("end", b.status.get_text(), b.score.get_text(), b.buttons["pass"].get_sensitive())
        open({str(tmp_path / 'old')!r}, "wb").write(pickle.dumps([(3, 3), (5, 5)], pickle.HIGHEST_PROTOCOL))
        b.metadata["size"] = "13"; b.metadata["ai"] = "False"
        b.read_file({str(tmp_path / 'old')!r})
        print("gtk3", b.game.size, b.status.get_text())
        open({str(tmp_path / 'bad')!r}, "wb").write(b"\\xff\\xfe not json")
        try:
            b.read_file({str(tmp_path / 'bad')!r})
        except ValueError:
            print("refused", b.game.size)
    """)
    assert "size 9 True" in out
    assert "stone {(3, 3): 'B'} Black played D6. White to play. False" in out
    assert "again There already is a stone there!" in out
    assert "waiting True" in out and "wait The computer is choosing a move." in out
    assert "answered 2 B" in out
    assert "restored True 9 1 2" in out
    assert "undone 0 B" in out
    assert "end White wins!" in out and "Final score: Black 0, White 5.5 False" in out
    assert "gtk3 13 Black to play." in out
    assert "refused 13" in out


def test_bundle_is_registered():
    info = (PACKAGE / "activity/activity.info").read_text()
    assert "bundle_id = org.laptop.PlayGo" in info
    assert "exec = sugar-activity4 playgoactivity4.PlayGoActivity" in info
    assert "org.laptop.PlayGo" in (ROOT / "scripts/sugar-gtk4-activity-matrix.sh").read_text()
    assert "gtk4-playgo-activity" in (ROOT / "scripts/sugar-gtk4-dev-sync.sh").read_text()
    assert "gtk4-playgo-activity" in (ROOT / "scripts/sugar-gtk4-build.sh").read_text()
