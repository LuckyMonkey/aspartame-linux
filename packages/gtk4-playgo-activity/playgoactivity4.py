"""Native GTK4 PlayGo Activity.

A port of the GTK3 PlayGo (sugarlabs/playgo-activity): boards of 19, 13 and
9 lines, captures, ko, undo, passing, the final score, and a game against the
computer. The rules live in :mod:`go_model`; this module draws the board and
handles input. The GTK3 version needs GNU Go for the computer player; this
one brings a beginner-level player of its own.

Keyboard: arrow keys move the marker, Enter or Space places a stone,
Backspace takes a move back, and P passes.
"""

import json
from pathlib import Path

from gi.repository import Gdk, GLib, Gtk

from go_model import (BLACK, PASS, SIZES, WHITE, GoGame, IllegalMove,
                      choose_move, load_gtk3_moves)
from sugar4.activity import SimpleActivity

NAMES = {BLACK: "Black", WHITE: "White"}
COLUMNS = "ABCDEFGHJKLMNOPQRST"    # Go boards leave out the letter I
STARS = {19: (3, 9, 15), 13: (3, 6, 9), 9: (2, 4, 6)}
THINKING_MS = 350


def number(value):
    return "%g" % value


class PlayGoActivity(SimpleActivity):
    def __init__(self, activity_handle=None):
        super().__init__(activity_handle)
        self.set_title("PlayGo")
        self.game = GoGame(SIZES[0])
        self.cursor = (9, 9)
        self.show_cursor = False
        self.hover = None
        self.territory = None
        self._thinking = 0
        self._build()
        self._refresh("Black plays first.")
        self.connect("destroy", self._stop_thinking)

    # Interface

    def _build(self):
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        root.set_margin_top(20); root.set_margin_bottom(20)
        root.set_margin_start(28); root.set_margin_end(28)
        root.update_property([Gtk.AccessibleProperty.LABEL], ["PlayGo"])

        header = Gtk.Box(spacing=12)
        title = Gtk.Label(label="PlayGo", xalign=0)
        title.add_css_class("playgo-title")
        title.set_hexpand(True)
        header.append(title)
        header.append(Gtk.Label(label="Board size"))
        self.size_menu = self._menu(["%d × %d" % (n, n) for n in SIZES], "Board size",
                                    "Choose before the first stone", self._size_changed)
        header.append(self.size_menu)
        header.append(Gtk.Label(label="White is"))
        self.opponent = self._menu(["another player", "the computer"], "White is played by",
                                   "The computer plays like a beginner", self._opponent_changed)
        header.append(self.opponent)
        root.append(header)

        self.status = Gtk.Label(xalign=0, wrap=True)
        self.status.add_css_class("playgo-status")
        self.status.update_property([Gtk.AccessibleProperty.LABEL], ["Game status"])
        root.append(self.status)

        self.area = Gtk.DrawingArea(accessible_role=Gtk.AccessibleRole.GROUP)
        self.area.set_hexpand(True); self.area.set_vexpand(True)
        self.area.set_content_height(360)
        self.area.set_focusable(True)
        self.area.set_draw_func(self._draw)
        click = Gtk.GestureClick(button=1)
        click.connect("released", self._clicked)
        self.area.add_controller(click)
        motion = Gtk.EventControllerMotion()
        motion.connect("motion", self._moved)
        motion.connect("leave", self._left)
        self.area.add_controller(motion)
        keys = Gtk.EventControllerKey()
        keys.connect("key-pressed", self._key)
        self.area.add_controller(keys)
        focus = Gtk.EventControllerFocus()
        focus.connect("leave", self._focus_left)
        self.area.add_controller(focus)
        root.append(self.area)

        self.score = Gtk.Label(xalign=0.5)
        self.score.update_property([Gtk.AccessibleProperty.LABEL], ["Score"])
        root.append(self.score)

        controls = Gtk.Box(spacing=8)
        controls.set_halign(Gtk.Align.CENTER)
        self.buttons = {}
        for key, label, tip, handler in (
                ("pass", "Pass", "Skip your turn. Two passes in a row end the game.", self._pass),
                ("undo", "Undo", "Take the last move back", self._undo),
                ("new", "New game", "Clear the board", self._new)):
            button = Gtk.Button(label=label)
            button.set_tooltip_text(tip)
            button.connect("clicked", handler)
            controls.append(button)
            self.buttons[key] = button
        root.append(controls)
        self.set_canvas(root)

        provider = Gtk.CssProvider()
        provider.load_from_data(
            b" label.playgo-title { font-size: 26px; font-weight: bold; }"
            b" label.playgo-status { font-size: 18px; }"
            b" button { min-height: 40px; border-radius: 19px; }")
        display = Gdk.Display.get_default()
        if display:
            Gtk.StyleContext.add_provider_for_display(
                display, provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

    def _menu(self, labels, name, tip, handler):
        menu = Gtk.DropDown.new_from_strings(labels)
        menu.update_property([Gtk.AccessibleProperty.LABEL], [name])
        menu.set_tooltip_text(tip)
        menu.connect("notify::selected", handler)
        return menu

    @staticmethod
    def _select(menu, index, handler):
        """Set a menu without running its handler."""
        menu.handler_block_by_func(handler)
        menu.set_selected(index)
        menu.handler_unblock_by_func(handler)

    def _point_name(self, point):
        return "%s%d" % (COLUMNS[point[0]], self.game.size - point[1])

    def _refresh(self, message=None):
        game = self.game
        self.territory = game.territory() if game.over else None
        if game.over:
            score = game.score()
            ahead = BLACK if score[BLACK] > score[WHITE] else WHITE
            message = "%s wins! Stones left on the board count as alive." % NAMES[ahead]
            self.score.set_text("Final score: Black %s, White %s"
                                % (number(score[BLACK]), number(score[WHITE])))
        else:
            if message is None:
                message = "%s to play." % NAMES[game.turn]
            self.score.set_text("Stones captured: Black %d, White %d"
                                % (game.captured[BLACK], game.captured[WHITE]))
        self.status.set_text(message)
        self.buttons["pass"].set_sensitive(not game.over)
        self.buttons["undo"].set_sensitive(bool(game.moves))
        self.size_menu.set_sensitive(not game.moves and not game.setup[0])
        self._describe()
        self.area.queue_draw()

    def _describe(self):
        stone = self.game.stones.get(self.cursor)
        self.area.update_property(
            [Gtk.AccessibleProperty.LABEL],
            ["Go board, %s, %s" % (self._point_name(self.cursor),
                                   "%s stone" % NAMES[stone].lower() if stone else "empty")])

    # Drawing

    def _geometry(self, width, height):
        step = min(width, height) / (self.game.size + 0.6)
        span = step * (self.game.size - 1)
        return step, (width - span) / 2, (height - span) / 2

    def _draw(self, _area, cr, width, height):
        size = self.game.size
        step, left, top = self._geometry(width, height)
        span = step * (size - 1)
        edge = step * 0.7
        cr.set_source_rgb(0.87, 0.71, 0.44)
        cr.rectangle(left - edge, top - edge, span + 2 * edge, span + 2 * edge)
        cr.fill()
        cr.set_source_rgb(0.22, 0.16, 0.08)
        cr.set_line_width(max(1.0, step * 0.035))
        for i in range(size):
            cr.move_to(left + i * step, top); cr.line_to(left + i * step, top + span)
            cr.move_to(left, top + i * step); cr.line_to(left + span, top + i * step)
        cr.stroke()
        for x in STARS[size]:
            for y in STARS[size]:
                cr.arc(left + x * step, top + y * step, max(2.0, step * 0.1), 0, 6.2832)
                cr.fill()
        for (x, y), color in self.game.stones.items():
            self._stone(cr, left + x * step, top + y * step, step * 0.47, color, 1.0)
        last = self.game.moves[-1] if self.game.moves else PASS
        if last is not PASS:
            shade = 1.0 if self.game.stones[last] == BLACK else 0.0
            cr.set_source_rgb(shade, shade, shade)
            cr.set_line_width(max(1.5, step * 0.06))
            cr.arc(left + last[0] * step, top + last[1] * step, step * 0.22, 0, 6.2832)
            cr.stroke()
        if self.territory:
            for color, points in self.territory.items():
                for x, y in points:
                    shade = 0.05 if color == BLACK else 1.0
                    cr.set_source_rgb(shade, shade, shade)
                    cr.rectangle(left + x * step - step * 0.13, top + y * step - step * 0.13,
                                 step * 0.26, step * 0.26)
                    cr.fill()
        elif self.hover and not self._computer_to_move() and self.game.legal(self.hover):
            x, y = self.hover
            self._stone(cr, left + x * step, top + y * step, step * 0.47, self.game.turn, 0.45)
        if self.show_cursor:
            x, y = self.cursor
            cr.set_source_rgb(0.75, 0.05, 0.05)
            cr.set_line_width(max(2.0, step * 0.09))
            cr.rectangle(left + x * step - step * 0.5, top + y * step - step * 0.5, step, step)
            cr.stroke()

    @staticmethod
    def _stone(cr, x, y, radius, color, alpha):
        shade = 0.08 if color == BLACK else 0.97
        cr.set_source_rgba(shade, shade, shade, alpha)
        cr.arc(x, y, radius, 0, 6.2832)
        cr.fill_preserve()
        cr.set_source_rgba(0.1, 0.08, 0.05, alpha)
        cr.set_line_width(1)
        cr.stroke()

    # Input

    def _point_at(self, px, py):
        step, left, top = self._geometry(self.area.get_width(), self.area.get_height())
        x, y = round((px - left) / step), round((py - top) / step)
        return (x, y) if 0 <= x < self.game.size and 0 <= y < self.game.size else None

    def _moved(self, _controller, px, py):
        point = self._point_at(px, py)
        if point != self.hover:
            self.hover = point
            self.area.queue_draw()

    def _left(self, _controller):
        self.hover = None
        self.area.queue_draw()

    def _focus_left(self, _controller):
        self.show_cursor = False
        self.area.queue_draw()

    def _clicked(self, _gesture, _count, px, py):
        self.area.grab_focus()
        point = self._point_at(px, py)
        if point:
            self.cursor, self.show_cursor = point, False
            self._place(point)

    def _key(self, _controller, key, _code, _state):
        step = {Gdk.KEY_Up: (0, -1), Gdk.KEY_KP_Up: (0, -1), Gdk.KEY_Down: (0, 1), Gdk.KEY_KP_Down: (0, 1),
                Gdk.KEY_Left: (-1, 0), Gdk.KEY_KP_Left: (-1, 0),
                Gdk.KEY_Right: (1, 0), Gdk.KEY_KP_Right: (1, 0)}.get(key)
        if step:
            top = self.game.size - 1
            self.cursor = (min(top, max(0, self.cursor[0] + step[0])),
                           min(top, max(0, self.cursor[1] + step[1])))
            self.show_cursor = True
            self._describe()
            self.area.queue_draw()
        elif key in (Gdk.KEY_Return, Gdk.KEY_KP_Enter, Gdk.KEY_space, Gdk.KEY_KP_Home):
            self.show_cursor = True
            self._place(self.cursor)
        elif key in (Gdk.KEY_BackSpace, Gdk.KEY_KP_Next):
            self._undo()
        elif key in (Gdk.KEY_p, Gdk.KEY_P, Gdk.KEY_KP_End):
            self._pass()
        else:
            return False
        return True

    def _computer_to_move(self):
        return self.opponent.get_selected() == 1 and self.game.turn == WHITE and not self.game.over

    def _place(self, point):
        if self._computer_to_move():
            self.status.set_text("The computer is choosing a move.")
            return
        try:
            taken = self.game.play(point)
        except IllegalMove as error:
            self.status.set_text(str(error))
            return
        self._after_move(point, taken)

    def _pass(self, _button=None):
        if self._computer_to_move():
            self.status.set_text("The computer is choosing a move.")
        elif not self.game.over:
            self.game.pass_turn()
            self._after_move(PASS, ())

    def _after_move(self, point, taken):
        game = self.game
        mover = NAMES[BLACK if game.turn == WHITE else WHITE]
        text = "%s passed." % mover if point is PASS else "%s played %s" % (mover, self._point_name(point))
        if point is not PASS:
            text += " and captured %d." % len(taken) if taken else "."
        self._refresh("%s %s to play." % (text, NAMES[game.turn]))
        if self._computer_to_move():
            self._think()

    def _think(self):
        self._stop_thinking()
        self._thinking = GLib.timeout_add(THINKING_MS, self._computer_move)

    def _stop_thinking(self, *_args):
        if self._thinking:
            GLib.source_remove(self._thinking)
            self._thinking = 0

    def _computer_move(self):
        self._thinking = 0
        if self._computer_to_move():
            point = choose_move(self.game)
            if point is PASS:
                self.game.pass_turn()
                self._after_move(PASS, ())
            else:
                self._after_move(point, self.game.play(point))
        return GLib.SOURCE_REMOVE

    def _undo(self, _button=None):
        self._stop_thinking()
        if not self.game.undo():
            return
        # Against the computer, take back its move and yours.
        if self.opponent.get_selected() == 1 and self.game.turn == WHITE:
            self.game.undo()
        self._refresh()
        if self._computer_to_move():
            self._think()

    def _new(self, _button=None):
        self._stop_thinking()
        self.game.clear()
        self._refresh("New game. Black plays first.")

    def _size_changed(self, menu, _spec):
        self._stop_thinking()
        self.game = GoGame(SIZES[menu.get_selected()])
        self.cursor = (self.game.size // 2,) * 2
        self.hover = None
        self._refresh("Black plays first.")

    def _opponent_changed(self, _menu, _spec):
        self._stop_thinking()
        self._refresh()
        if self._computer_to_move():
            self._think()

    # Journal

    def read_file(self, file_path):
        """Open a saved game, also those of the GTK3 version; refuse anything else."""
        data = Path(file_path).read_bytes()
        computer = False
        if data[:1] == b"\x80":
            metadata = self.metadata or {}
            game = GoGame.replay(int(metadata.get("size", SIZES[0])), load_gtk3_moves(data))
            computer = str(metadata.get("ai")) == "True"
        else:
            payload = json.loads(data.decode("utf-8"))
            game = GoGame.from_payload(payload)
            computer = payload.get("opponent") == "computer"
        self._stop_thinking()
        self.game = game
        self.cursor = (game.size // 2,) * 2
        self._select(self.size_menu, SIZES.index(game.size), self._size_changed)
        self._select(self.opponent, int(computer), self._opponent_changed)
        self._refresh()
        if self._computer_to_move():
            self._think()

    def write_file(self, file_path):
        """Save the board size and every move as JSON."""
        payload = self.game.to_payload()
        payload["opponent"] = "computer" if self.opponent.get_selected() == 1 else "player"
        if self.metadata is not None:
            self.metadata["size"] = str(self.game.size)
            self.metadata["ai"] = str(self.opponent.get_selected() == 1)
        Path(file_path).write_text(json.dumps(payload, sort_keys=True) + "\n", encoding="utf-8")
