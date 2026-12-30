"""Native GTK4 Mastermind Activity.

A port of the GTK3 Mastermind (Copyright (C) 2017 Cristian García, LGPLv3 or
later): four levels, ten rows filled from the bottom up, balls dragged from
the row of colours, an eraser, and black and white balls for the answer. The
rules live in :mod:`mastermind_model`.

Keyboard: 1 to 8 put a ball in the marked hole, the left and right arrows
move the marker, Backspace empties the hole, Enter checks the row, and
Ctrl+N starts again.
"""

import json
import logging
import math
from pathlib import Path

from gi.repository import Gdk, Gtk

from mastermind_model import BALLS, EMPTY, LEVELS, MEDIUM, ROWS, Mastermind, score
from sugar4.activity import SimpleActivity

# The colours of the GTK3 version's balls.
FILL = ("#ff0000", "#00ff00", "#00ffff", "#a06400", "#800080", "#ffb4b4", "#0000ff", "#ffff00")
DARK = (3, 4, 6)        # balls that need a light number
HELP = (
    "Put a ball in every hole of the marked row: drag it there, press its number, or click it.",
    "When the row is full, choose Check.",
    "Next to the row black and white balls appear.",
    "A black ball: one of yours has the right colour and is in the right place.",
    "A white ball: one of yours has the right colour but is in the wrong place.",
    "Find the whole code in ten rows. No colour is in the code twice.",
)


def rgb(color):
    return tuple(int(color[i:i + 2], 16) / 255 for i in (1, 3, 5))


class MastermindActivity(SimpleActivity):
    def __init__(self, activity_handle=None):
        super().__init__(activity_handle)
        self.set_title("Mastermind")
        self.game = Mastermind(MEDIUM)
        self.cursor = 0
        self._drag = None       # (what is held, x, y)
        self._build()
        self._refresh()
        self._open_gtk3_entry()

    # Interface

    def _build(self):
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        root.set_margin_top(20); root.set_margin_bottom(20)
        root.set_margin_start(28); root.set_margin_end(28)
        root.update_property([Gtk.AccessibleProperty.LABEL], ["Mastermind"])

        header = Gtk.Box(spacing=12)
        title = Gtk.Label(label="Mastermind", xalign=0)
        title.add_css_class("mastermind-title")
        title.set_hexpand(True)
        header.append(title)
        header.append(Gtk.Label(label="Difficulty"))
        self.levels = Gtk.DropDown.new_from_strings(list(LEVELS))
        self.levels.update_property([Gtk.AccessibleProperty.LABEL], ["Difficulty"])
        self.levels.set_tooltip_text("More holes and more colours; this starts a new game")
        self.levels.connect("notify::selected", self._level_changed)
        header.append(self.levels)
        root.append(header)

        self.status = Gtk.Label(xalign=0, wrap=True)
        self.status.add_css_class("mastermind-status")
        self.status.update_property([Gtk.AccessibleProperty.LABEL], ["Game status"])
        root.append(self.status)

        self.area = Gtk.DrawingArea(accessible_role=Gtk.AccessibleRole.GROUP)
        self.area.set_hexpand(True); self.area.set_vexpand(True)
        self.area.set_content_height(400)
        self.area.set_focusable(True)
        self.area.set_draw_func(self._draw)
        drag = Gtk.GestureDrag(button=1)
        drag.connect("drag-begin", self._drag_begin)
        drag.connect("drag-update", self._drag_update)
        drag.connect("drag-end", self._drag_end)
        drag.connect("cancel", self._drag_cancel)
        self.area.add_controller(drag)
        keys = Gtk.EventControllerKey()
        keys.connect("key-pressed", self._key)
        self.area.add_controller(keys)
        root.append(self.area)

        self.progress = Gtk.Label(xalign=0.5)
        self.progress.update_property([Gtk.AccessibleProperty.LABEL], ["Guess progress"])
        root.append(self.progress)

        controls = Gtk.Box(spacing=8)
        controls.set_halign(Gtk.Align.CENTER)
        self.check = Gtk.Button(label="Check")
        self.check.set_tooltip_text("Compare the row with the code (Enter)")
        self.check.connect("clicked", self._check)
        controls.append(self.check)
        new = Gtk.Button(label="New game")
        new.set_tooltip_text("Hide another code (Ctrl+N)")
        new.connect("clicked", self._new)
        controls.append(new)
        help_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        for text in HELP:
            help_box.append(Gtk.Label(label=text, xalign=0, wrap=True, max_width_chars=48))
        help_menu = Gtk.MenuButton(label="How to play")
        help_menu.set_popover(Gtk.Popover(child=help_box))
        controls.append(help_menu)
        root.append(controls)
        self.set_canvas(root)

        shortcuts = Gtk.ShortcutController(scope=Gtk.ShortcutScope.GLOBAL)
        shortcuts.add_shortcut(Gtk.Shortcut.new(
            Gtk.ShortcutTrigger.parse_string("<Control>n"),
            Gtk.CallbackAction.new(lambda *_args: self._new() or True)))
        root.add_controller(shortcuts)

        provider = Gtk.CssProvider()
        provider.load_from_data(
            b" label.mastermind-title { font-size: 26px; font-weight: bold; }"
            b" label.mastermind-status { font-size: 18px; }"
            b" button { min-height: 40px; border-radius: 19px; }")
        display = Gdk.Display.get_default()
        if display:
            Gtk.StyleContext.add_provider_for_display(
                display, provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

    # State

    @staticmethod
    def _answer(exact, near):
        return "%d in the right place, %d right colour%s in the wrong place." % (
            exact, near, "" if near == 1 else "s")

    def _refresh(self, message=None):
        game = self.game
        if game.won:
            message = "You win! You found the code in %d guess%s." % (
                len(game.guesses), "" if len(game.guesses) == 1 else "es")
        elif game.over:
            message = "You lost. The code was %s." % ", ".join(BALLS[ball] for ball in game.code)
        self.status.set_text(message or "Fill the marked row, then check it.")
        self.progress.set_text("Guess %d of %d" % (min(len(game.guesses) + (not game.over), ROWS), ROWS))
        self.check.set_sensitive(game.ready)
        self._describe()
        self.area.queue_draw()

    def _describe(self):
        ball = self.game.current[self.cursor]
        self.area.update_property([Gtk.AccessibleProperty.LABEL], [
            "Code board, hole %d of %d, %s" % (
                self.cursor + 1, self.game.columns, "empty" if ball == EMPTY else BALLS[ball])])

    # Drawing

    def _geometry(self, width, height):
        """Size of a cell, and the left and top of the board."""
        cell = min(height / (ROWS + 2.9), width / 10.6)
        wide = self.game.columns * cell * 1.5 + cell * 0.4
        return cell, (width - wide) / 2, (height - (ROWS + 2.3) * cell) / 2

    def _hole(self, column, row, geometry):
        """Centre of a hole; row 0 is the lowest and row ROWS holds the code."""
        cell, left, top = geometry
        return left + (column + 0.5) * cell, top + (ROWS - row + (0.5 if row < ROWS else 0.4)) * cell

    def _source(self, ball, geometry, width):
        """Centre of a ball in the row of colours; EMPTY is the eraser, at its left."""
        cell, _left, top = geometry
        step = cell * 1.15
        return width / 2 + (ball + 1 - self.game.colors / 2) * step, top + (ROWS + 2.0) * cell

    @staticmethod
    def _ball(cr, ball, x, y, radius, alpha=1.0):
        cr.new_path()       # text leaves a point behind that an arc would join up with
        cr.arc(x, y, radius, 0, 2 * math.pi)
        cr.set_source_rgba(*rgb(FILL[ball]), alpha)
        cr.fill_preserve()
        cr.set_source_rgba(0.15, 0.15, 0.15, alpha)
        cr.set_line_width(max(1.0, radius * 0.08))
        cr.stroke()
        # The number is also the key, and tells the balls apart without colour.
        shade = 1.0 if ball in DARK else 0.05
        cr.set_source_rgba(shade, shade, shade, alpha)
        cr.select_font_face("Sans", 0, 1)
        cr.set_font_size(radius)
        box = cr.text_extents(str(ball + 1))
        cr.move_to(x - box.width / 2 - box.x_bearing, y - box.height / 2 - box.y_bearing)
        cr.show_text(str(ball + 1))
        cr.new_path()

    @staticmethod
    def _box(cr, x, y, width, height, radius):
        cr.new_path()
        for cx, cy, turn in ((x + width - radius, y + radius, -0.5), (x + width - radius, y + height - radius, 0),
                             (x + radius, y + height - radius, 0.5), (x + radius, y + radius, 1)):
            cr.arc(cx, cy, radius, turn * math.pi, (turn + 0.5) * math.pi)
        cr.close_path()

    def _draw(self, _area, cr, width, height):
        game = self.game
        geometry = cell, left, top = self._geometry(width, height)
        columns, filling = game.columns, None if game.over else len(game.guesses)
        self._box(cr, left - cell * 0.2, top - cell * 0.15,
                  (columns * 1.5 + 0.7) * cell, (ROWS + 1.3) * cell, cell * 0.25)
        cr.set_source_rgb(0.24, 0.27, 0.32)
        cr.fill()
        if filling is not None:
            _x, y = self._hole(0, filling, geometry)
            self._box(cr, left - cell * 0.06, y - cell * 0.48, (columns + 0.12) * cell, cell * 0.96, cell * 0.2)
            cr.set_source_rgb(0.42, 0.50, 0.62)
            cr.fill()
        for row in range(ROWS):
            balls = game.guesses[row] if row < len(game.guesses) else \
                game.current if row == filling else [EMPTY] * columns
            for column, ball in enumerate(balls):
                x, y = self._hole(column, row, geometry)
                held = self._drag and self._drag[0] == ("hole", column) and row == filling
                if ball == EMPTY or held:
                    self._dot(cr, x, y, cell * 0.16, 0.10)
                else:
                    self._ball(cr, ball, x, y, cell * 0.4)
                if row == filling and column == self.cursor:
                    cr.arc(x, y, cell * 0.45, 0, 2 * math.pi)
                    cr.set_source_rgb(1, 1, 1)
                    cr.set_line_width(max(2.0, cell * 0.05))
                    cr.stroke()
            if row < len(game.guesses):
                exact, near = score(game.code, balls)
                for i in range(exact + near):
                    x = left + (columns + 0.35 + i * 0.45) * cell
                    self._dot(cr, x, y, cell * 0.17, 0.0 if i < exact else 1.0, 0.75)
        for column, ball in enumerate(game.code):
            x, y = self._hole(column, ROWS, geometry)
            if game.over:
                self._ball(cr, ball, x, y, cell * 0.4)
            else:
                self._dot(cr, x, y, cell * 0.4, 0.36, 0.55)
                cr.set_source_rgb(0.9, 0.9, 0.9)
                cr.select_font_face("Sans", 0, 1)
                cr.set_font_size(cell * 0.45)
                box = cr.text_extents("?")
                cr.move_to(x - box.width / 2 - box.x_bearing, y - box.height / 2 - box.y_bearing)
                cr.show_text("?")
                cr.new_path()
        alpha = 0.35 if game.over else 1.0
        for ball in range(game.colors):
            self._ball(cr, ball, *self._source(ball, geometry, width), cell * 0.45, alpha)
        self._eraser(cr, *self._source(EMPTY, geometry, width), cell, alpha)
        if self._drag:
            held, x, y = self._drag
            ball = self._held_ball(held)
            if ball != EMPTY:
                self._ball(cr, ball, x, y, cell * 0.45, 0.85)

    @staticmethod
    def _dot(cr, x, y, radius, shade, edge=None):
        cr.new_path()
        cr.arc(x, y, radius, 0, 2 * math.pi)
        cr.set_source_rgb(shade, shade, shade)
        cr.fill_preserve()
        if edge is not None:
            cr.set_source_rgb(edge, edge, edge)
            cr.set_line_width(max(1.0, radius * 0.15))
            cr.stroke()
        cr.new_path()

    def _eraser(self, cr, x, y, cell, alpha):
        """A slanted rubber in two colours."""
        cr.save()
        cr.translate(x, y)
        cr.rotate(-0.6)
        self._box(cr, -cell * 0.38, -cell * 0.2, cell * 0.76, cell * 0.4, cell * 0.07)
        cr.set_source_rgba(0.93, 0.55, 0.60, alpha)
        cr.fill()
        cr.rectangle(-cell * 0.02, -cell * 0.2, cell * 0.3, cell * 0.4)
        cr.set_source_rgba(0.35, 0.50, 0.75, alpha)
        cr.fill()
        self._box(cr, -cell * 0.38, -cell * 0.2, cell * 0.76, cell * 0.4, cell * 0.07)
        cr.set_source_rgba(0.15, 0.15, 0.15, alpha)
        cr.set_line_width(max(1.0, cell * 0.04))
        cr.stroke()
        cr.restore()

    # Input

    def _at(self, px, py):
        """What is under the pointer: ("ball", number), ("hole", column) or None."""
        width, height = self.area.get_width(), self.area.get_height()
        geometry = self._geometry(width, height)
        reach = geometry[0] * 0.55
        for ball in range(EMPTY, self.game.colors):
            if math.dist((px, py), self._source(ball, geometry, width)) <= reach:
                return "ball", ball
        for column in range(self.game.columns):
            if math.dist((px, py), self._hole(column, len(self.game.guesses), geometry)) <= reach:
                return "hole", column
        return None

    def _held_ball(self, held):
        return held[1] if held[0] == "ball" else self.game.current[held[1]]

    def _drag_begin(self, _gesture, x, y):
        self.area.grab_focus()
        if self.game.over:
            return
        held = self._at(x, y)
        self._start = (x, y)
        self._drag = (held, x, y) if held else None
        self.area.queue_draw()

    def _drag_update(self, _gesture, dx, dy):
        if self._drag:
            self._drag = (self._drag[0], self._start[0] + dx, self._start[1] + dy)
            self.area.queue_draw()

    def _drag_cancel(self, *_args):
        self._drag = None
        self.area.queue_draw()

    def _drag_end(self, _gesture, dx, dy):
        if not self._drag:
            return
        held, self._drag = self._drag[0], None
        target = self._at(self._start[0] + dx, self._start[1] + dy)
        kind, number = held
        if target == held:                      # a click
            if kind == "ball":
                self._put(number)
            else:
                self.cursor = number
                self._refresh()
        elif target and target[0] == "hole":    # dropped in a hole
            self.cursor = target[1]
            if kind == "ball":
                self.game.place(target[1], number)
            else:
                self.game.swap(number, target[1])
            self._refresh()
        elif target == ("ball", EMPTY) and kind == "hole":
            self.game.place(number, EMPTY)      # dropped on the eraser
            self._refresh()
        else:
            self.area.queue_draw()

    def _put(self, ball):
        """Fill (or empty) the marked hole and go on to the next empty one."""
        self.game.place(self.cursor, ball)
        if ball != EMPTY:
            columns = self.game.columns
            for step in range(1, columns):
                if self.game.current[(self.cursor + step) % columns] == EMPTY:
                    self.cursor = (self.cursor + step) % columns
                    break
        self._refresh()

    def _key(self, _controller, key, _code, state):
        if state & (Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.ALT_MASK):
            return False
        ball = {getattr(Gdk, "KEY_%s%d" % (pad, n)): n - 1 for pad in ("", "KP_") for n in range(1, 9)}.get(key)
        step = {Gdk.KEY_Left: -1, Gdk.KEY_KP_Left: -1, Gdk.KEY_Right: 1, Gdk.KEY_KP_Right: 1}.get(key)
        if key in (Gdk.KEY_Return, Gdk.KEY_KP_Enter):
            self._check()
        elif ball is None and step is None and key not in (Gdk.KEY_BackSpace, Gdk.KEY_Delete):
            return False
        elif self.game.over:
            pass
        elif step:
            self.cursor = (self.cursor + step) % self.game.columns
            self._refresh()
        elif ball is None:
            self._put(EMPTY)
        elif ball < self.game.colors:
            self._put(ball)
        else:
            self.status.set_text("This level has balls 1 to %d." % self.game.colors)
        return True

    def _check(self, _button=None):
        if self.game.over:
            return
        if not self.game.ready:
            self.status.set_text("Fill every hole of the marked row first.")
            return
        answer = self.game.check()
        self.cursor = 0
        self._refresh(self._answer(*answer))

    def _new(self, _button=None):
        self.game.new_game()
        self.cursor, self._drag = 0, None
        self._refresh("A new code is hidden. Fill the marked row, then check it.")

    def _level_changed(self, menu, _spec):
        self.game.new_game(menu.get_selected())
        self.cursor, self._drag = 0, None
        self._refresh("%s: %d holes and %d colours." % (
            LEVELS[self.game.level], self.game.columns, self.game.colors))

    # Journal

    def _show_game(self, game):
        self.game, self.cursor, self._drag = game, 0, None
        self.levels.handler_block_by_func(self._level_changed)
        self.levels.set_selected(game.level)
        self.levels.handler_unblock_by_func(self._level_changed)
        self._refresh(self._answer(*score(game.code, game.guesses[-1])) if game.guesses else None)

    def _open_gtk3_entry(self):
        """The GTK3 version saved no file, so read_file is never called for its games."""
        metadata = self.metadata or {}
        if "correct" in metadata and "balls" in metadata:
            try:
                self._show_game(Mastermind.from_gtk3(metadata))
            except ValueError:
                logging.exception("Mastermind: this entry's GTK3 game cannot be read")

    def read_file(self, file_path):
        """Open a saved game; refuse anything else."""
        self._show_game(Mastermind.from_payload(json.loads(Path(file_path).read_text(encoding="utf-8"))))

    def write_file(self, file_path):
        """Save the code, the guesses and the row being filled as JSON."""
        Path(file_path).write_text(json.dumps(self.game.to_payload(), sort_keys=True) + "\n", encoding="utf-8")
