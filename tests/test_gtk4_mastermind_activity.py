import json
import random
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "packages/gtk4-mastermind-activity"
sys.path.insert(0, str(PACKAGE))
from mastermind_model import ADVANCED, COLORS, COLUMNS, EASY, EMPTY, EXPERT, MEDIUM, ROWS, Mastermind, score  # noqa: E402
from gtk4_activity_harness import needs_gtk4, run  # noqa: E402


def guess(game, *balls):
    for column, ball in enumerate(balls):
        game.place(column, ball)
    return game.check()


@pytest.mark.parametrize("level", range(4))
def test_codes_never_repeat_a_colour(level):
    for seed in range(50):
        code = Mastermind(level, random.Random(seed)).code
        assert len(set(code)) == len(code) == COLUMNS[level]
        assert all(0 <= ball < COLORS[level] for ball in code)


def test_every_colour_of_a_level_is_used():
    seen = {ball for seed in range(100) for ball in Mastermind(EASY, random.Random(seed)).code}
    assert seen == {0, 1, 2, 3}


def gtk3_score(correct, user):
    """The loops of result_box.py."""
    black = sum(1 for x in range(len(correct)) if correct[x] == user[x])
    white = sum(1 for x in range(len(correct)) if correct[x] in user and correct[x] != user[x])
    return black, white


def test_answers():
    assert score([0, 1, 2], [0, 2, 5]) == (1, 1)
    assert score([0, 1, 2], [0, 0, 0]) == (1, 0)
    assert score([0, 1, 2], [2, 0, 1]) == (0, 3)
    assert score([0, 0, 1], [3, 3, 0]) == (0, 1)    # codes of the first GTK4 version could repeat


def test_answers_are_the_gtk3_ones():
    rng = random.Random(1)
    for _ in range(500):
        game = Mastermind(rng.randrange(4), rng)
        row = [rng.randrange(game.colors) for _ in range(game.columns)]
        assert score(game.code, row) == gtk3_score(game.code, row)


def test_a_game_is_won_or_lost_in_ten_rows():
    game = Mastermind(MEDIUM)
    game.code = [5, 0, 3]
    assert guess(game, 0, 5, 3) == (1, 2) and not game.over
    assert guess(game, 5, 0, 3) == (3, 0) and game.won and game.over and not game.ready
    lost = Mastermind(EXPERT)
    lost.code = [0, 1, 2, 3, 4]
    for _ in range(ROWS):
        assert not lost.over
        guess(lost, 5, 6, 7, 5, 6)
    assert lost.over and not lost.won
    with pytest.raises(ValueError):
        lost.place(0, 1)


def test_a_row_must_be_full_and_balls_can_move():
    game = Mastermind(MEDIUM)
    game.place(0, 4)
    with pytest.raises(ValueError):
        game.check()
    game.swap(0, 2)
    assert game.current == [EMPTY, EMPTY, 4]
    game.place(2, EMPTY)
    assert game.current == [EMPTY] * 3
    for column, ball in ((3, 0), (0, 6), (-1, 0), (0, -2)):
        with pytest.raises(ValueError):
            game.place(column, ball)


def test_saved_games_open():
    game = Mastermind(ADVANCED)
    game.code = [0, 1, 2, 3]
    guess(game, 4, 5, 6, 7)
    game.place(1, 6)
    again = Mastermind.from_payload(json.loads(json.dumps(game.to_payload())))
    assert vars(again) == vars(game)


def test_games_of_the_first_gtk4_version_open():
    game = Mastermind.from_payload({"secret": ["red", "blue", "yellow", "green"],
                                    "guesses": [["red", "red", "red", "red"]], "current": ["blue"]})
    assert game.level == ADVANCED and game.code == [0, 6, 7, 1]
    assert game.guesses == [[0, 0, 0, 0]] and game.current == [6, EMPTY, EMPTY, EMPTY]


def gtk3_metadata(**changes):
    """What activity.py writes after two guesses and one ball of the third."""
    balls = {0: [3, 1, 2] + [-1] * 7, 1: [4, 0] + [-1] * 8, 2: [5, 5] + [-1] * 8}
    data = {"level": 2, "correct": [1, 2, 3], "balls": balls}
    data.update(changes)
    return {key: str(value).encode("utf-8") for key, value in data.items()}


def test_games_of_the_gtk3_version_open_from_the_metadata():
    game = Mastermind.from_gtk3(gtk3_metadata())
    assert game.level == MEDIUM and game.code == [1, 2, 3]
    assert game.guesses == [[3, 4, 5], [1, 0, 5]] and game.current == [2, EMPTY, EMPTY]
    text = {key: value.decode() for key, value in gtk3_metadata().items()}
    assert vars(Mastermind.from_gtk3(text)) == vars(game)
    lost = Mastermind.from_gtk3(gtk3_metadata(level=10, correct=[0, 1], balls={0: [2] * 10, 1: [3] * 10}))
    assert lost.over and lost.level == EASY


@pytest.mark.parametrize("changes", [
    {"level": 11}, {"level": "x"}, {"correct": [1, 2, 9]}, {"correct": [1]}, {"balls": {}},
    {"balls": {0: [1], 1: [1], 2: [1]}}, {"level": 4}, {"correct": "__import__('os').getcwd()"},
])
def test_malformed_gtk3_games_raise(changes):
    with pytest.raises(ValueError):
        Mastermind.from_gtk3(gtk3_metadata(**changes))


@pytest.mark.parametrize("change", [
    {"version": 3}, {"difficulty": 4}, {"difficulty": True}, {"code": [0, 1]}, {"code": [0, 1, 6]},
    {"guesses": [[0, 1, -1]]}, {"guesses": [[4, 4, 4]] * 11}, {"current": []}, {"current": None},
    {"guesses": [[0, 1, 2], [0, 1, 3]]}, {"guesses": 5},
])
def test_malformed_games_raise(change):
    payload = {"version": 2, "difficulty": 1, "code": [0, 1, 2], "guesses": [], "current": [-1] * 3}
    Mastermind.from_payload(payload)
    with pytest.raises(ValueError):
        Mastermind.from_payload(dict(payload, **change))


@needs_gtk4
def test_activity_plays_saves_and_restores(tmp_path):
    out = run("gtk4-mastermind-activity", f"""
        from gi.repository import Gdk
        from mastermindactivity4 import MastermindActivity
        a = MastermindActivity(None)
        a.game.code = [0, 1, 2]
        def key(*names):
            for name in names: a._key(None, getattr(Gdk, "KEY_" + name), 0, 0)
        print("start", a.status.get_text(), a.progress.get_text(), a.check.get_sensitive())
        key("1", "3", "Return"); print("part", a.status.get_text(), a.game.current)
        key("8"); print("none", a.status.get_text())
        key("6"); print("full", a.check.get_sensitive(), a.game.current)
        button(a, "Check").emit("clicked")
        print("answer", a.status.get_text(), a.progress.get_text())
        # Drags on a board of 800 by 600.
        a.area.get_width, a.area.get_height = lambda: 800, lambda: 600
        g = a._geometry(800, 600)
        def drag(start, end):
            a._drag_begin(None, *start); a._drag_update(None, end[0] - start[0], end[1] - start[1])
            a._drag_end(None, end[0] - start[0], end[1] - start[1])
        ball, hole = (lambda n: a._source(n, g, 800)), (lambda n: a._hole(n, 1, g))
        drag(ball(4), hole(2)); print("drag", a.game.current)
        drag(hole(2), hole(0)); print("move", a.game.current)
        drag(ball(1), ball(1)); print("click", a.game.current)
        drag(hole(0), ball(-1)); drag(ball(3), (5, 5)); print("erase", a.game.current, a._drag)
        a.write_file({str(tmp_path / 'm.json')!r})
        b = MastermindActivity(None)
        b.read_file({str(tmp_path / 'm.json')!r})
        print("restored", vars(b.game) == vars(a.game), b.progress.get_text(), b.status.get_text())
        b.levels.set_selected(3); print("expert", b.status.get_text(), len(b.game.code), b.progress.get_text())
        a.cursor = 0; key("1", "2", "3", "Return"); print("win", a.status.get_text(), a.check.get_sensitive())
        key("1", "Left", "Return"); print("still", a.status.get_text())
        a._new(); a.game.code = [0, 1, 2]
        for _ in range(10): key("6", "6", "6", "Return")
        print("lost", a.status.get_text(), a.progress.get_text())
        c = MastermindActivity(None)
        c.metadata.update(level=b"1", correct=b"[1, 2]", balls=str({{0: [3] + [-1] * 9, 1: [1] + [-1] * 9}}).encode())
        c._open_gtk3_entry(); print("gtk3", c.levels.get_selected(), c.status.get_text(), c.progress.get_text())
        open({str(tmp_path / 'bad')!r}, "wb").write(b"\\xff\\xfe not a game")
        try:
            b.read_file({str(tmp_path / 'bad')!r})
        except ValueError:
            print("refused")
    """)
    assert "start Fill the marked row, then check it. Guess 1 of 10 False" in out
    assert "part Fill every hole of the marked row first. [0, 2, -1]" in out
    assert "none This level has balls 1 to 6." in out and "full True [0, 2, 5]" in out
    assert "answer 1 in the right place, 1 right colour in the wrong place. Guess 2 of 10" in out
    assert "drag [-1, -1, 4]" in out and "move [4, -1, -1]" in out
    assert "click [1, -1, -1]" in out and "erase [-1, -1, -1] None" in out
    assert "restored True Guess 2 of 10 1 in the right place" in out
    assert "expert Expert: 5 holes and 8 colours. 5 Guess 1 of 10" in out
    assert "win You win! You found the code in 2 guesses. False" in out and "still You win!" in out
    assert "lost You lost. The code was red, green, sky blue. Guess 10 of 10" in out
    assert "gtk3 0 0 in the right place, 1 right colour in the wrong place. Guess 2 of 10" in out
    assert "refused" in out


def test_bundle_is_registered():
    info = (PACKAGE / "activity/activity.info").read_text()
    assert "bundle_id = org.laptop.Mastermind" in info
    assert "mastermindactivity4.MastermindActivity" in info
    assert "org.laptop.Mastermind" in (ROOT / "scripts/sugar-gtk4-activity-matrix.sh").read_text()
    assert "gtk4-mastermind-activity" in (ROOT / "scripts/sugar-gtk4-dev-sync.sh").read_text()
