import json
import random
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "packages/gtk4-mancala-activity"
sys.path.insert(0, str(PACKAGE))
from mancala_model import STONES, THEM, YOU, Mancala, deal  # noqa: E402
from gtk4_activity_harness import needs_gtk4, run  # noqa: E402


def game_with(turn=YOU, **dishes):
    """A game with stones only in the named dishes; the rest of the 48 is shared out by hand."""
    game = Mancala()
    game.dishes = [dishes.get("d%d" % i, 0) for i in range(14)]
    game.turn = turn
    return game


def test_a_deal_has_24_stones_a_side():
    for seed in range(50):
        dishes = deal(random.Random(seed))
        assert dishes[0] == dishes[7] == 0
        assert sum(dishes[1:7]) == sum(dishes[8:]) == 24
        assert all(3 <= n <= 5 for n in dishes[1:7] + dishes[8:])


def test_ending_in_the_big_dish_gives_another_turn():
    game = game_with(d3=4, d8=5)
    path, taken, again = game.move(3)
    assert path == [4, 5, 6, 7] and again and not taken and game.turn == YOU


def test_sowing_skips_the_other_big_dish():
    yours = game_with(d6=8, d1=1, d8=1)
    assert yours.move(6)[0] == [7, 8, 9, 10, 11, 12, 13, 1]
    theirs = game_with(THEM, d13=8, d1=1, d8=1)
    assert theirs.move(13)[0] == [0, 1, 2, 3, 4, 5, 6, 8]


def test_the_last_stone_in_an_empty_dish_captures_the_one_opposite():
    game = game_with(d2=1, d11=6, d8=1, d1=1)
    _path, taken, again = game.move(2)
    assert taken == (3, 11) and not again
    assert game.dishes[7] == 7 and game.dishes[3] == game.dishes[11] == 0 and game.turn == THEM
    nothing_there = game_with(d2=1, d8=1)
    assert nothing_there.move(2)[1] == () and nothing_there.dishes[3] == 1


def test_only_filled_dishes_on_your_own_side_can_be_played():
    game = game_with(d1=1, d8=3)
    for dish in (0, 2, 7, 8):
        with pytest.raises(ValueError):
            game.move(dish)


def test_a_side_without_stones_waits():
    game = game_with(d1=1, d6=2)
    game.dishes[7] = 10
    game.move(1)
    assert game.turn == YOU


def test_more_than_half_the_stones_wins_and_24_each_is_a_draw():
    game = game_with(d6=1, d7=24, d8=23)
    game.move(6)
    assert game.over and game.winner == YOU and game.wins == [1, 0]
    draw = game_with(d6=1, d7=23, d0=24)
    draw.move(6)
    assert draw.over and draw.winner is None and draw.wins == [0, 0]


def test_the_wizard_prefers_another_turn_then_a_capture():
    assert game_with(THEM, d13=2, d12=2, d1=4).wizard_choice() == 12
    assert game_with(THEM, d8=1, d5=4, d11=9).wizard_choice() == 8


@pytest.mark.parametrize("seed", range(20))
def test_whole_games_end_and_keep_every_stone(seed):
    rng = random.Random(seed)
    game = Mancala(rng)
    for _ in range(500):
        if game.over:
            break
        game.move(game.wizard_choice(rng) if game.turn == THEM else rng.choice(game.choices()))
        assert sum(game.dishes) == STONES
    assert game.over


def test_saved_games_open_also_older_ones():
    game = Mancala()
    game.move(1)
    game.wins = [3, 2]
    again = Mancala.from_text(json.dumps(game.to_payload()))
    assert (again.dishes, again.turn, again.wins) == (game.dishes, game.turn, game.wins)
    assert Mancala.from_text("4\n7\n").wins == [4, 7]
    first = Mancala.from_text(json.dumps({"pits": [1, 2, 3, 4, 5, 6, 7, 8, 9, 0, 0, 0], "stores": [2, 1], "turn": 1}))
    assert first.dishes == [1, 1, 2, 3, 4, 5, 6, 2, 0, 0, 0, 9, 8, 7] and first.turn == THEM


@pytest.mark.parametrize("text", [
    "", "[]", "{}", "1\n", "1 2 3", json.dumps({"version": 3}),
    json.dumps({"version": 2, "dishes": [4] * 14, "turn": 0, "wins": [0, 0]}),
    json.dumps({"version": 2, "dishes": [24, -1, 1] + [0] * 4 + [24] + [0] * 6, "turn": 0, "wins": [0, 0]}),
    json.dumps({"version": 2, "dishes": [24] + [0] * 6 + [24] + [0] * 6, "turn": 2, "wins": [0, 0]}),
    json.dumps({"pits": [4] * 11, "stores": [0, 0]}), json.dumps({"pits": [9] * 12, "stores": [0, 0]}),
])
def test_malformed_games_raise(text):
    with pytest.raises(ValueError):
        Mancala.from_text(text)


@needs_gtk4
def test_activity_plays_saves_and_restores(tmp_path):
    out = run("gtk4-mancala-activity", f"""
        from gi.repository import Gdk
        from mancalaactivity4 import MancalaActivity
        a = MancalaActivity(None)
        a.game.dishes = [0, 4, 4, 4, 4, 4, 4, 0, 4, 4, 4, 4, 4, 4]
        a._show_game()
        a._key(None, Gdk.KEY_3, 0, 0)
        print("sowing", a._sowing, a.shown[3])
        a._key(None, Gdk.KEY_1, 0, 0)
        print("busy", a.status.get_text())
        while a._sow_step(): pass
        print("again", a.status.get_text(), a.shown == a.game.dishes)
        a._key(None, Gdk.KEY_1, 0, 0)
        while a._sow_step(): pass
        print("then", a.status.get_text(), bool(a._timer))
        a._stop(); a._wizard_move()
        while a._sow_step(): pass
        print("wizard", a.status.get_text().startswith("The wizard played dish"), sum(a.shown))
        a.game.wins = [2, 1]; a._stop()
        a.write_file({str(tmp_path / 'm.json')!r})
        b = MancalaActivity(None)
        b.read_file({str(tmp_path / 'm.json')!r})
        print("restored", b.game.dishes == a.game.dishes, b.score.get_text())
        b.opponent.set_selected(1)
        print("two", b.score.get_text(), b.status.get_text())
        open({str(tmp_path / 'old')!r}, "w").write("5\\n6\\n")
        b.read_file({str(tmp_path / 'old')!r})
        print("gtk3", b.score.get_text())
        open({str(tmp_path / 'bad')!r}, "wb").write(b"\\xff\\xfe not a game")
        try:
            b.read_file({str(tmp_path / 'bad')!r})
        except ValueError:
            print("refused")
    """)
    assert "sowing [4, 5, 6, 7] 0" in out
    assert "busy Wait for the stones." in out
    assert "again You played dish 3. The last stone fell in the big dish: another turn. Your turn: choose a dish. True" in out
    assert "then You played dish 1. The wizard is thinking. True" in out
    assert "wizard True 48" in out
    assert "restored True Games won: you 2, the wizard 1" in out
    assert "two Games won: player 1 2, player 2 1 Player" in out
    assert "gtk3 Games won: you 5, the wizard 6" in out
    assert "refused" in out


def test_bundle_is_registered():
    info = (PACKAGE / "activity/activity.info").read_text()
    assert "bundle_id = mulawa.Mancala" in info
    assert "mancalaactivity4.MancalaActivity" in info
    assert "mulawa.Mancala" in (ROOT / "scripts/sugar-gtk4-activity-matrix.sh").read_text()
