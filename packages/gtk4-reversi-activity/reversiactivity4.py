"""Native GTK4 Reversi Activity.

A port of the GTK3 Reversi (Copyright (C) 2007 David Lee Ludwig and later
contributors, GPLv2 or later): two players, dots on the squares that can be
played, a tray of pieces for each player, colours to choose, and its sounds.
The computer player is new. The rules live in :mod:`reversi_model`.

Keyboard: the arrow keys move the marker, Enter or Space puts a piece down,
and R starts again.
"""

import json
import math
import re
from pathlib import Path

from gi.repository import Gdk, GLib, Gtk

from reversi_model import SIZE, Reversi, choose_move
from sounds import Sounds
from sugar4.activity import SimpleActivity

THINKING_MS = 600
# The GTK3 version's colours.
COLORS = {"player1": "#ffffff", "player2": "#000000", "lines": "#000000",
          "background": "#006400", "board": "#0000ff"}
COLOR_NAMES = (("player1", "Player 1"), ("player2", "Player 2"), ("lines", "Lines"),
               ("background", "Background"), ("board", "Board"))
TRAY = 2.7      # width of a tray, in squares


def rgb(color):
    return tuple(int(color[i:i + 2], 16) / 255 for i in (1, 3, 5))


def readable_on(color):
    red, green, blue = rgb(color)
    return (0, 0, 0) if 0.299 * red + 0.587 * green + 0.114 * blue > 0.55 else (1, 1, 1)


class ReversiActivity(SimpleActivity):
    def __init__(self, activity_handle=None):
        super().__init__(activity_handle)
        self.set_title("Reversi")
        self.game = Reversi()
        self.colors = dict(COLORS)
        self.cursor = (3, 2)
        self.show_cursor = False
        self.last = None
        self.sounds = Sounds()
        self._timer = 0
        self._build()
        self._refresh()
        self.connect("destroy", self._closed)

    # Interface

    def _build(self):
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        root.set_margin_top(20); root.set_margin_bottom(20)
        root.set_margin_start(28); root.set_margin_end(28)
        root.update_property([Gtk.AccessibleProperty.LABEL], ["Reversi"])

        header = Gtk.Box(spacing=12)
        title = Gtk.Label(label="Reversi", xalign=0)
        title.add_css_class("reversi-title")
        title.set_hexpand(True)
        header.append(title)
        header.append(Gtk.Label(label="Player 2 is"))
        self.opponent = Gtk.DropDown.new_from_strings(["another player", "the computer"])
        self.opponent.update_property([Gtk.AccessibleProperty.LABEL], ["Player 2 is"])
        self.opponent.connect("notify::selected", self._opponent_changed)
        header.append(self.opponent)
        root.append(header)

        self.status = Gtk.Label(xalign=0, wrap=True)
        self.status.add_css_class("reversi-status")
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
        keys = Gtk.EventControllerKey()
        keys.connect("key-pressed", self._key)
        self.area.add_controller(keys)
        focus = Gtk.EventControllerFocus()
        focus.connect("leave", self._focus_left)
        self.area.add_controller(focus)
        root.append(self.area)

        self.score = Gtk.Label(xalign=0.5)
        self.score.update_property([Gtk.AccessibleProperty.LABEL], ["Pieces"])
        root.append(self.score)

        controls = Gtk.Box(spacing=8)
        controls.set_halign(Gtk.Align.CENTER)
        new = Gtk.Button(label="New game")
        new.set_tooltip_text("Set the board up again")
        new.connect("clicked", self._new)
        controls.append(new)
        controls.append(self._colors_menu())
        self.sound = Gtk.ToggleButton(label="Sound", active=True)
        self.sound.set_tooltip_text("Turn the sounds on or off")
        controls.append(self.sound)
        root.append(controls)
        self.set_canvas(root)

        provider = Gtk.CssProvider()
        provider.load_from_data(
            b" label.reversi-title { font-size: 26px; font-weight: bold; }"
            b" label.reversi-status { font-size: 18px; }"
            b" button { min-height: 40px; border-radius: 19px; }")
        display = Gdk.Display.get_default()
        if display:
            Gtk.StyleContext.add_provider_for_display(
                display, provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

    def _colors_menu(self):
        grid = Gtk.Grid(column_spacing=12, row_spacing=8)
        self.color_buttons = {}
        for row, (key, name) in enumerate(COLOR_NAMES):
            grid.attach(Gtk.Label(label=name, xalign=0), 0, row, 1, 1)
            button = Gtk.ColorDialogButton.new(Gtk.ColorDialog(title=name, with_alpha=False))
            button.update_property([Gtk.AccessibleProperty.LABEL], ["%s colour" % name])
            button.connect("notify::rgba", self._color_chosen, key)
            self.color_buttons[key] = button
            grid.attach(button, 1, row, 1, 1)
        again = Gtk.Button(label="First colours")
        again.connect("clicked", lambda _b: self._set_colors(COLORS))
        grid.attach(again, 0, len(COLOR_NAMES), 2, 1)
        self._show_colors()
        menu = Gtk.MenuButton(label="Colours")
        menu.set_tooltip_text("Choose the colours of the board and the pieces")
        menu.set_popover(Gtk.Popover(child=grid))
        return menu

    def _show_colors(self):
        for key, button in self.color_buttons.items():
            rgba = Gdk.RGBA()
            rgba.parse(self.colors[key])
            button.handler_block_by_func(self._color_chosen)
            button.set_rgba(rgba)
            button.handler_unblock_by_func(self._color_chosen)

    def _set_colors(self, colors):
        self.colors = dict(colors)
        self._show_colors()
        self.area.queue_draw()

    def _color_chosen(self, button, _spec, key):
        rgba = button.get_rgba()
        color = "#%02x%02x%02x" % tuple(round(part * 255) for part in (rgba.red, rgba.green, rgba.blue))
        chosen = dict(self.colors, **{key: color})
        if color != self.colors[key] and len({chosen[k] for k in ("player1", "player2", "board")}) < 3:
            self.status.set_text("The players and the board need different colours.")
            self._show_colors()
            return
        self.colors = chosen
        self.area.queue_draw()

    # State

    def _computer(self):
        return self.opponent.get_selected() == 1

    def _computer_to_move(self):
        return self._computer() and self.game.player == 2 and not self.game.over

    def _name(self, player):
        return "The computer" if player == 2 and self._computer() else "Player %d" % player

    def _refresh(self, message=""):
        game = self.game
        if game.over:
            counts = sorted((game.count(1), game.count(2)), reverse=True)
            if game.winner is None:
                text = "Game over. A draw: %d pieces each." % counts[0]
            else:
                text = "Game over. %s wins with %d pieces to %d." % ((self._name(game.winner),) + tuple(counts))
        elif self._computer_to_move():
            text = "The computer is thinking."
        else:
            text = "Player %d: put a piece on a square with a dot." % game.player
        self.status.set_text(("%s %s" % (message, text)).strip())
        self.score.set_text("Pieces: player 1 %d, %s %d" % (
            game.count(1), "the computer" if self._computer() else "player 2", game.count(2)))
        self._describe()
        self.area.queue_draw()

    def _describe(self):
        x, y = self.cursor
        piece = self.game.board[y][x]
        what = "piece of player %d" % piece if piece else \
            "can be played" if self.cursor in self.game.moves() else "empty"
        self.area.update_property([Gtk.AccessibleProperty.LABEL],
                                  ["Reversi board, column %d, row %d, %s" % (x + 1, y + 1, what)])

    # Drawing

    @staticmethod
    def _geometry(width, height):
        """Size of a square and the board's top left corner."""
        square = min(width / (SIZE + 2 * TRAY + 0.4), height / (SIZE + 0.3))
        return square, (width - SIZE * square) / 2, (height - SIZE * square) / 2

    @staticmethod
    def _piece(cr, x, y, radius, color):
        cr.new_path()       # text leaves a point behind that an arc would join up with
        cr.arc(x, y, radius, 0, 2 * math.pi)
        cr.set_source_rgb(*rgb(color))
        cr.fill_preserve()
        cr.set_source_rgb(*(0.55 * part + 0.225 for part in readable_on(color)))
        cr.set_line_width(max(1.0, radius * 0.06))
        cr.stroke()

    def _draw(self, _area, cr, width, height):
        square, left, top = self._geometry(width, height)
        span = SIZE * square
        colors = [None, self.colors["player1"], self.colors["player2"]]
        cr.set_source_rgb(*rgb(self.colors["background"]))
        cr.rectangle(left - TRAY * square, top - square * 0.15, span + 2 * TRAY * square, span + square * 0.3)
        cr.fill()
        cr.set_source_rgb(*rgb(self.colors["board"]))
        cr.rectangle(left, top, span, span)
        cr.fill()
        cr.set_source_rgb(*rgb(self.colors["lines"]))
        cr.set_line_width(max(1.5, square * 0.05))
        for i in range(SIZE + 1):
            cr.move_to(left + i * square, top); cr.line_to(left + i * square, top + span)
            cr.move_to(left, top + i * square); cr.line_to(left + span, top + i * square)
        cr.stroke()
        for y, row in enumerate(self.game.board):
            for x, piece in enumerate(row):
                if piece:
                    self._piece(cr, left + (x + 0.5) * square, top + (y + 0.5) * square,
                                square * 0.4, colors[piece])
        if not self._computer_to_move():
            for x, y in self.game.moves():
                self._piece(cr, left + (x + 0.5) * square, top + (y + 0.5) * square,
                            square * 0.1, colors[self.game.player])
        if self.last:
            x, y = self.last
            cr.set_source_rgb(0.95, 0.35, 0.1)
            cr.arc(left + (x + 0.5) * square, top + (y + 0.5) * square, square * 0.09, 0, 2 * math.pi)
            cr.fill()
        for player, x in ((1, left - (TRAY - 0.1) * square), (2, left + span + 0.1 * square)):
            self._tray(cr, player, x, top, square, colors[player])
        if self.show_cursor:
            x, y = self.cursor
            for color, line in (((0, 0, 0), 0.13), ((1, 0.85, 0.2), 0.07)):
                cr.set_source_rgb(*color)
                cr.set_line_width(max(2.0, square * line))
                cr.rectangle(left + (x + 0.05) * square, top + (y + 0.05) * square, square * 0.9, square * 0.9)
                cr.stroke()

    def _tray(self, cr, player, left, top, square, color):
        """A player's name and pieces, five in a row as in the GTK3 version."""
        wide = (TRAY - 0.2) * square
        cr.set_source_rgb(*readable_on(self.colors["background"]))
        cr.select_font_face("Sans", 0, 1)
        name = "Computer" if player == 2 and self._computer() else "Player %d" % player
        for text, size, y in ((name, 0.36, 0.35), (str(self.game.count(player)), 0.75, 1.2)):
            cr.set_font_size(square * size)
            box = cr.text_extents(text)
            cr.move_to(left + (wide - box.width) / 2 - box.x_bearing,
                       top + y * square - box.height / 2 - box.y_bearing)
            cr.show_text(text)
        cr.new_path()
        if not self.game.over and self.game.player == player:
            cr.set_line_width(max(2.0, square * 0.05))
            cr.rectangle(left + square * 0.05, top + square * 0.02, wide - square * 0.1, square * 0.68)
            cr.stroke()
        step = wide / 5
        for i in range(self.game.count(player)):
            self._piece(cr, left + (i % 5 + 0.5) * step, top + 2.0 * square + (i // 5) * step * 0.92,
                        step * 0.42, color)

    # Input

    def _clicked(self, _gesture, _count, px, py):
        self.area.grab_focus()
        square, left, top = self._geometry(self.area.get_width(), self.area.get_height())
        x, y = math.floor((px - left) / square), math.floor((py - top) / square)
        if 0 <= x < SIZE and 0 <= y < SIZE:
            self.cursor, self.show_cursor = (x, y), False
            self._choose((x, y))

    def _key(self, _controller, key, _code, _state):
        step = {Gdk.KEY_Up: (0, -1), Gdk.KEY_KP_Up: (0, -1), Gdk.KEY_Down: (0, 1), Gdk.KEY_KP_Down: (0, 1),
                Gdk.KEY_Left: (-1, 0), Gdk.KEY_KP_Left: (-1, 0),
                Gdk.KEY_Right: (1, 0), Gdk.KEY_KP_Right: (1, 0)}.get(key)
        if step:
            self.cursor = tuple(min(SIZE - 1, max(0, at + by)) for at, by in zip(self.cursor, step))
            self.show_cursor = True
            self._describe()
            self.area.queue_draw()
        elif key in (Gdk.KEY_Return, Gdk.KEY_KP_Enter, Gdk.KEY_space, Gdk.KEY_KP_Home):
            self.show_cursor = True
            if self.game.over:
                self._new()
            else:
                self._choose(self.cursor)
        elif key in (Gdk.KEY_r, Gdk.KEY_R):
            self._new()
        else:
            return False
        return True

    def _focus_left(self, _controller):
        self.show_cursor = False
        self.area.queue_draw()

    def _choose(self, square):
        if self.game.over:
            return
        if self._computer_to_move():
            self.status.set_text("Wait for the computer.")
        elif square not in self.game.moves():
            self.status.set_text("Choose a square with a dot: a piece must close in others to turn them over.")
        else:
            self._play(square)

    # Play

    def _play(self, square):
        mover = self.game.player
        turned = self.game.play(*square)
        self.last = square
        message = "%s turned over %d." % (self._name(mover), len(turned))
        if self.game.over:
            self._sound("clapping")
        else:
            # The GTK3 version picks one of two sounds for small moves.
            self._sound("putdownflip2" if len(turned) > 2 else ("putdownflip", "putdownflip3")[len(turned) % 2])
            if self.game.player == mover:
                message += " %s cannot move." % self._name(3 - mover)
        self._refresh(message)
        self._think()

    def _sound(self, name):
        if self.sound.get_active() and self.get_mapped():
            self.sounds.play(name)

    def _think(self):
        self._stop()
        if self._computer_to_move():
            self._timer = GLib.timeout_add(THINKING_MS, self._computer_move)

    def _computer_move(self):
        self._timer = 0
        if self._computer_to_move():
            self._play(choose_move(self.game))
        return GLib.SOURCE_REMOVE

    def _stop(self):
        if self._timer:
            GLib.source_remove(self._timer)
            self._timer = 0

    def _closed(self, *_args):
        self._stop()
        self.sounds.stop()

    def _new(self, _button=None):
        self.game.new_game()
        self.last = None
        self._refresh("New game.")
        self._think()

    def _opponent_changed(self, _menu, _spec):
        self._refresh()
        self._think()

    # Journal

    def read_file(self, file_path):
        """Open a saved game; refuse anything else. (The GTK3 version saved nothing.)"""
        payload = json.loads(Path(file_path).read_text(encoding="utf-8"))
        game = Reversi.from_payload(payload)
        if "version" in payload:
            colors = payload.get("colors")
            if not (isinstance(colors, dict) and set(colors) == set(COLORS)
                    and all(isinstance(c, str) and re.fullmatch("#[0-9a-f]{6}", c) for c in colors.values())):
                raise ValueError("not a Reversi game")
        else:       # in the first GTK4 version player 1 was black
            colors = dict(COLORS, player1=COLORS["player2"], player2=COLORS["player1"])
        self._stop()
        self.game, self.last = game, None
        self._set_colors(colors)
        self.sound.set_active(payload.get("sound", True) is not False)
        self.opponent.handler_block_by_func(self._opponent_changed)
        self.opponent.set_selected(int(payload.get("opponent") == "computer"))
        self.opponent.handler_unblock_by_func(self._opponent_changed)
        self._refresh()
        self._think()

    def write_file(self, file_path):
        """Save the board, whose turn it is, and the choices made, as JSON."""
        payload = self.game.to_payload()
        payload["opponent"] = "computer" if self._computer() else "player"
        payload["colors"] = self.colors
        payload["sound"] = self.sound.get_active()
        Path(file_path).write_text(json.dumps(payload, sort_keys=True) + "\n", encoding="utf-8")
