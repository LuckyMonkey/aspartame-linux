import json
import random
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "packages/gtk4-last-one-loses-activity"
sys.path.insert(0, str(PACKAGE))
from lol_model import COMPUTER, EASY, HARD, MEDIUM, YOU, LastOneLoses  # noqa: E402
from gtk4_activity_harness import needs_gtk4, run  # noqa: E402


def game_with(count, level=EASY, turn=YOU):
    game = LastOneLoses(level=level)
    game.count, game.turn = count, turn
    return game


def test_the_side_that_takes_the_last_stick_loses():
    game = LastOneLoses()
    assert game.count == 13 and game.turn == YOU and game.winner is None
    game.take(3)
    assert game.count == 10 and game.turn == COMPUTER
    last = game_with(2)
    last.take(2)
    assert last.over and last.winner == COMPUTER
    other = game_with(1, turn=COMPUTER)
    other.take(1)
    assert other.winner == YOU


def test_one_to_three_sticks_and_no_more_than_there_are():
    for count, number in ((13, 0), (13, 4), (2, 3), (0, 1)):
        with pytest.raises(ValueError):
            game_with(count).take(number)


def test_the_other_side_can_begin_only_before_the_first_move():
    game = LastOneLoses()
    game.switch()
    assert game.turn == COMPUTER
    game.take(1)
    with pytest.raises(ValueError):
        game.switch()


def web_think(length, level):
    """The moves lolgame.js can make."""
    if 2 <= length <= 4:
        return {length - 1}
    if level >= 2 and 6 <= length <= 8:
        return {length - 5}
    if level >= 3:
        for left in ((length // 4) * 4 + 1, (length // 4 - 1) * 4 + 1):
            if 1 <= length - left <= 3:
                return {length - left}
    return set(range(1, max(2, min(3, length - 1) + 1)))


@pytest.mark.parametrize("level", (EASY, MEDIUM, HARD))
def test_the_computer_thinks_like_the_web_version(level):
    rng = random.Random(level)
    for count in range(1, 31):
        assert {game_with(count, level).think(rng) for _ in range(200)} == web_think(count, level)


def test_a_hard_computer_wins_from_every_won_position():
    for seed in range(100):
        rng, game = random.Random(seed), LastOneLoses(level=HARD)
        game.take(rng.randint(1, 3))        # 13 is lost for whoever begins
        while not game.over:
            game.take(game.think(rng) if game.turn == COMPUTER else rng.randint(1, game.most()))
        assert game.winner == COMPUTER


def test_saved_games_open_also_older_ones():
    web = {"size": 13, "count": 6, "level": 2, "player": 1}     # what app.js saves
    game = LastOneLoses.from_payload(web)
    assert (game.count, game.level, game.turn) == (6, MEDIUM, COMPUTER) and game.to_payload() == web
    first = LastOneLoses.from_payload({"pile": 7})
    assert (first.size, first.count, first.turn, first.fresh) == (15, 7, YOU, False)


@pytest.mark.parametrize("payload", [
    [], None, {}, {"pile": -1}, {"pile": 16}, {"pile": "7"}, {"size": 13, "count": 14, "level": 1, "player": 0},
    {"size": 13, "count": 3, "level": 0, "player": 0}, {"size": 13, "count": 3, "level": 1, "player": 2},
    {"size": 10 ** 9, "count": 3, "level": 1, "player": 0}, {"size": 13, "count": 3.0, "level": 1, "player": 0},
])
def test_malformed_games_raise(payload):
    with pytest.raises(ValueError):
        LastOneLoses.from_payload(payload)


@needs_gtk4
def test_activity_plays_saves_and_restores(tmp_path):
    out = run("gtk4-last-one-loses-activity", f"""
        import json
        from gi.repository import Gdk
        from lolactivity4 import LastOneLosesActivity
        a = LastOneLosesActivity(None)
        def key(*names):
            for name in names: a._key(None, getattr(Gdk, "KEY_" + name), 0, 0)
        print("start", a.status.get_text()[:10], a.remaining.get_text(), a.take.get_sensitive(), a.switch.get_sensitive())
        key("space", "Right", "space", "Right", "space"); print("chosen", sorted(a.chosen), a.take.get_label())
        key("Right", "space"); print("most", a.status.get_text(), len(a.chosen))
        key("Left", "space"); print("back", sorted(a.chosen))
        button(a, "Take 2").emit("clicked")
        print("took", a.status.get_text(), a.remaining.get_text(), bool(a._timer), a.switch.get_sensitive())
        key("3", "Return"); print("wait", a.game.count, len(a.chosen))
        a.write_file({str(tmp_path / 'l.json')!r})
        a._stop(); a._computer_step(); n = len(a.chosen); a._computer_step()
        print("answer", a.status.get_text().startswith("The computer took %d. Your turn" % n), a.game.count == 11 - n)
        b = LastOneLosesActivity(None)
        b.read_file({str(tmp_path / 'l.json')!r}); print("restored", b.game.count, b.game.turn, bool(b._timer)); b._stop()
        b._new(); b.levels.set_selected(2)
        button(b, "Computer begins").emit("clicked"); print("begins", b.game.turn, b.game.level, bool(b._timer)); b._stop()
        json.dump({{"pile": 1}}, open({str(tmp_path / 'old')!r}, "w"))
        b.read_file({str(tmp_path / 'old')!r}); b._select(3); b._take()
        print("lost", b.status.get_text(), b.remaining.get_text(), bool(b._timer))
        b.game.count, b.game.turn = 1, 1; b._computer_step(); b._computer_step(); print("won", b.status.get_text())
        open({str(tmp_path / 'bad')!r}, "wb").write(b"\\xff\\xfe not a game")
        try:
            b.read_file({str(tmp_path / 'bad')!r})
        except ValueError:
            print("refused")
    """)
    assert "start Your turn: 13 sticks left False True" in out
    assert "chosen [0, 1, 2] Take 3" in out
    assert "most Three sticks is the most you can take. 3" in out and "back [0, 1]" in out
    assert "took You took 2. The computer is thinking. 11 sticks left True False" in out
    assert "wait 11 0" in out and "answer True True" in out
    assert "restored 11 1 True" in out and "begins 1 3 True" in out
    assert "lost You took the last stick. The computer wins. 0 sticks left False" in out
    assert "won The computer took the last stick. You win!" in out and "refused" in out


def test_bundle_is_registered():
    info = (PACKAGE / "activity/activity.info").read_text()
    assert "bundle_id = org.olpc-france.LOLActivity" in info
    assert "sugar-activity4 lolactivity4.LastOneLosesActivity" in info
    assert "org.olpc-france.LOLActivity" in (ROOT / "scripts/sugar-gtk4-activity-matrix.sh").read_text()
    for script in ("dev-sync", "build"):
        assert "gtk4-last-one-loses-activity" in (ROOT / ("scripts/sugar-gtk4-%s.sh" % script)).read_text()
