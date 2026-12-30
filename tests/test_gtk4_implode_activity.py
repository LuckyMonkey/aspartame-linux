import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]
PACKAGE = ROOT / "packages/gtk4-implode-activity"
REFERENCE = ROOT / "packages/upstream-activities/implode-activity"
sys.path.insert(0, str(PACKAGE))
from implode_model import LEVELS, ImplodeGame  # noqa: E402
from gtk4_activity_harness import needs_gtk4, run  # noqa: E402


def test_board_and_generator_are_the_gtk3_ones():
    for name in ("board.py", "boardgen.py"):
        assert (PACKAGE / name).read_bytes() == (REFERENCE / name).read_bytes()
    source = (REFERENCE / "implodegame.py").read_text()
    for level, (_name, size, fragmentation) in enumerate(LEVELS):
        assert "%d: (%s, %d)" % (level, size, fragmentation) in source


@pytest.mark.parametrize("level", range(3))
@pytest.mark.parametrize("seed", range(5))
def test_every_puzzle_is_solved_by_its_known_moves(level, seed):
    game = ImplodeGame(level, seed)
    moves = list(game.winning_moves)
    assert moves and not game.won
    for x, y in moves:
        assert game.solvable_steps() == 0
        assert game.remove(x, y) >= 3
    assert game.won and not game.stuck


def test_small_groups_stay_and_undo_and_redo_work():
    game = ImplodeGame(1, 3)
    small = [cell for cell in game.board.get_value_map() if len(game.board.get_contiguous(*cell)) < 3]
    assert all(game.remove(*cell) == 0 for cell in small) and not game.undo_stack
    before = repr(game.board)
    game.remove(*game.winning_moves[0])
    after = repr(game.board)
    assert after != before
    assert game.undo() and repr(game.board) == before and not game.undo()
    assert game.redo() and repr(game.board) == after and not game.redo()


def play_until_stuck():
    """Take the last group each time; some puzzle gets stuck that way."""
    for seed in range(200):
        game = ImplodeGame(1, seed)
        while not game.won and not game.stuck:
            game.remove(*min(game.board.get_all_contiguous()[-1]))
        if game.stuck:
            return game
    raise AssertionError("no puzzle got stuck")


def test_going_back_to_a_solvable_board():
    game = play_until_stuck()
    for _ in range(game.solvable_steps()):
        assert game.undo()
    done = len(game.undo_stack)
    for move in game.winning_moves[done:]:
        assert game.remove(*move)
    assert game.won


def test_saved_games_keep_undo_and_match_the_gtk3_layout():
    game = ImplodeGame(1, 42)
    game.remove(*game.winning_moves[0]); game.remove(*game.winning_moves[1]); game.undo()
    payload = json.loads(json.dumps(game.to_payload()))
    assert payload[:2] == ["Implode save game", [1, 0]]
    assert set(payload[2]) == {"difficulty", "seed", "size", "fragmentation", "board", "undo_stack", "redo_stack",
                               "win_draw_flag", "win_color", "winning_moves"}
    again = ImplodeGame.from_payload(payload)
    assert repr(again.board) == repr(game.board) and again.to_payload() == game.to_payload()
    assert again.redo() and again.undo() and again.undo() and not again.undo()
    del payload[2]["winning_moves"]          # GTK3 games from before version 8
    assert ImplodeGame.from_payload(payload).winning_moves == []


def broken(**changes):
    payload = json.loads(json.dumps(ImplodeGame(0, 1).to_payload()))
    payload[2].update(changes)
    return payload


@pytest.mark.parametrize("payload", [
    [], {}, None, ["other", [1, 0], {}], ["Implode save game", [2, 0], {}], ["Implode save game", [1, 0], {}],
    broken(difficulty=3), broken(board=[2, 2, 1, 1, 1]), broken(board=[1, 1, 9]), broken(board=[1, 2, None, 1]),
    broken(board=[99999, 99999]), broken(undo_stack=[[1, 1, 1]]), broken(undo_stack=3), broken(seed="1"),
    {"blocks": [0] * 8},
])
def test_malformed_payloads_raise(payload):
    with pytest.raises(ValueError):
        ImplodeGame.from_payload(payload)


def test_the_first_gtk4_versions_file_gives_a_new_puzzle():
    assert not ImplodeGame.from_payload({"blocks": [0, 0, None, 1, 1, 2, 2, 2, 0]}).board.is_empty()


@needs_gtk4
def test_activity_plays_saves_and_restores(tmp_path):
    out = run("gtk4-implode-activity", f"""
        from gi.repository import Gdk
        from implodeactivity4 import ImplodeActivity
        from implode_model import ImplodeGame
        a = ImplodeActivity(None)
        a.level.set_selected(1)
        a.game = ImplodeGame(1, 7); a._refresh()
        a.cursor = a.game.winning_moves[0]; a._keep_cursor()
        a._key(None, Gdk.KEY_Return, 0, 0)
        print("removed", a.status.get_text(), a.buttons["undo"].get_sensitive(), a.buttons["solvable"].get_visible())
        a.write_file({str(tmp_path / 'i.json')!r})
        b = ImplodeActivity(None)
        b.read_file({str(tmp_path / 'i.json')!r})
        print("restored", repr(b.game.board) == repr(a.game.board), b.level.get_selected(), b.status.get_text())
        button(b, "Undo").emit("clicked")
        print("undone", b.buttons["redo"].get_sensitive())
        for move in b.game.winning_moves:
            b._remove(*move)
        print("end", b.status.get_text())
        button(b, "Start over").emit("clicked")
        for seed in range(200):
            b.game = ImplodeGame(1, seed)
            while not b.game.won and not b.game.stuck:
                b._remove(*min(b.game.board.get_all_contiguous()[-1]))
            if b.game.stuck: break
        print("stuck", b.status.get_text()[:6], b.buttons["solvable"].get_visible())
        button(b, "Undo until solvable").emit("clicked")
        b._stop_undoing()
        while b._undo_step(): pass
        print("back", b.status.get_text(), b.game.solvable_steps())
        open({str(tmp_path / 'bad')!r}, "wb").write(b"\\xff\\xfe not json")
        try:
            b.read_file({str(tmp_path / 'bad')!r})
        except ValueError:
            print("refused")
    """)
    assert "removed Removed " in out and "blocks. " in out and "left. True False" in out
    assert "restored True 1 " in out
    assert "undone True" in out
    assert "end Solved! The board is empty." in out
    assert "stuck Stuck: True" in out
    assert "back The puzzle can be solved from here. 0" in out
    assert "refused" in out


def test_bundle_is_registered():
    info = (PACKAGE / "activity/activity.info").read_text()
    assert "bundle_id = com.jotaro.ImplodeActivity" in info
    assert "sugar-activity4 implodeactivity4.ImplodeActivity" in info
    assert "com.jotaro.ImplodeActivity" in (ROOT / "scripts/sugar-gtk4-activity-matrix.sh").read_text()
    assert "gtk4-implode-activity" in (ROOT / "scripts/sugar-gtk4-dev-sync.sh").read_text()
    assert "gtk4-implode-activity" in (ROOT / "scripts/sugar-gtk4-build.sh").read_text()
