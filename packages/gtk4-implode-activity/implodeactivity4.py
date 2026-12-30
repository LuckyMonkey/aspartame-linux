"""Native GTK4 Implode Activity.

A port of the GTK3 Implode (sugarlabs/implode-activity): remove groups of
three or more touching blocks of one colour until the board is empty. Every
puzzle can be solved. The game state lives in :mod:`implode_model`; this
module draws it and handles input.

Keyboard: arrow keys move the marker, Enter or Space removes a group, Page Up
and Page Down undo and redo.
"""

import json
import math
from pathlib import Path

from gi.repository import Gdk, GLib, Gtk

from implode_model import LEVELS, ImplodeGame
from sugar4.activity import SimpleActivity

# The GTK3 colours for blocks 1 to 5, with a mark so that colour is never the only difference.
# A mark is a shape's corners around the middle of the block; None is a circle.
_PLUS = ((-1, -3), (1, -3), (1, -1), (3, -1), (3, 1), (1, 1), (1, 3), (-1, 3), (-1, 1), (-3, 1), (-3, -1), (-1, -1))
BLOCKS = {1: ("Red", (0.90, 0.00, 0.04), None),
          2: ("Green", (0.00, 0.75, 0.10), ((0, -1.1), (1.1, 0.9), (-1.1, 0.9))),
          3: ("Yellow", (1.00, 0.92, 0.10), ((-0.85, -0.85), (0.85, -0.85), (0.85, 0.85), (-0.85, 0.85))),
          4: ("Purple", (0.44, 0.10, 0.62), tuple((x / 2.8, y / 2.8) for x, y in _PLUS)),
          5: ("Orange", (1.00, 0.56, 0.00), ((0, -1.2), (1.2, 0), (0, 1.2), (-1.2, 0)))}
UNDO_MS = 300


class ImplodeActivity(SimpleActivity):
    def __init__(self, activity_handle=None):
        super().__init__(activity_handle)
        self.set_title("Implode")
        self.game = ImplodeGame()
        self.cursor = (0, 0)
        self.show_cursor = False
        self.hover = None
        self._undoing = 0
        self._build()
        self._refresh("Remove groups of three or more touching blocks. Clear the board to win.")
        self.connect("destroy", self._stop_undoing)

    def _build(self):
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        root.set_margin_top(20); root.set_margin_bottom(20)
        root.set_margin_start(28); root.set_margin_end(28)
        root.update_property([Gtk.AccessibleProperty.LABEL], ["Implode"])

        header = Gtk.Box(spacing=12)
        title = Gtk.Label(label="Implode", xalign=0)
        title.add_css_class("implode-title")
        title.set_hexpand(True)
        header.append(title)
        header.append(Gtk.Label(label="Level"))
        self.level = Gtk.DropDown.new_from_strings([name for name, _size, _frag in LEVELS])
        self.level.update_property([Gtk.AccessibleProperty.LABEL], ["Level"])
        self.level.set_tooltip_text("Changing the level starts a new puzzle")
        self.level.connect("notify::selected", self._level_changed)
        header.append(self.level)
        root.append(header)

        self.status = Gtk.Label(xalign=0, wrap=True)
        self.status.add_css_class("implode-status")
        self.status.update_property([Gtk.AccessibleProperty.LABEL], ["Game status"])
        root.append(self.status)

        self.area = Gtk.DrawingArea(accessible_role=Gtk.AccessibleRole.GROUP)
        self.area.set_hexpand(True); self.area.set_vexpand(True)
        self.area.set_content_height(320)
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

        controls = Gtk.Box(spacing=8)
        controls.set_halign(Gtk.Align.CENTER)
        self.buttons = {}
        for key, label, tip, handler in (
                ("undo", "Undo", "Put the last group back", self._undo),
                ("redo", "Redo", "Remove it again", self._redo),
                ("solvable", "Undo until solvable", "Go back to where the puzzle can still be solved",
                 self._undo_to_solvable),
                ("replay", "Start over", "Try the same puzzle again", self._replay),
                ("new", "New puzzle", "Make another puzzle", self._new)):
            button = Gtk.Button(label=label)
            button.set_tooltip_text(tip)
            button.connect("clicked", handler)
            controls.append(button)
            self.buttons[key] = button
        root.append(controls)
        self.set_canvas(root)

        provider = Gtk.CssProvider()
        provider.load_from_data(
            b" label.implode-title { font-size: 26px; font-weight: bold; }"
            b" label.implode-status { font-size: 18px; }"
            b" button { min-height: 40px; border-radius: 19px; }")
        display = Gdk.Display.get_default()
        if display:
            Gtk.StyleContext.add_provider_for_display(
                display, provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

    def _refresh(self, message=None):
        game = self.game
        left = len(game.board.get_value_map())
        if game.won:
            message = "Solved! The board is empty."
        elif game.stuck:
            message = "Stuck: no group of three is left. Undo, or go back to where it can be solved."
        elif message is None:
            message = "%d blocks left." % left
        self.status.set_text(message)
        self.buttons["undo"].set_sensitive(bool(game.undo_stack))
        self.buttons["redo"].set_sensitive(bool(game.redo_stack))
        self.buttons["solvable"].set_visible(game.stuck)
        self._keep_cursor()
        self.area.queue_draw()

    def _keep_cursor(self):
        x = max(0, min(self.cursor[0], self.game.board.width - 1))
        y = max(0, min(self.cursor[1], self.game.board.get_column_height(x) - 1))
        self.cursor = (x, y)
        value = self.game.board.get_value(x, y)
        name = "empty" if value is None else "%s, group of %d" % (
            BLOCKS[value][0].lower(), len(self.game.board.get_contiguous(x, y)))
        self.area.update_property([Gtk.AccessibleProperty.LABEL],
                                  ["Blocks, column %d, row %d, %s" % (x + 1, y + 1, name)])

    # Drawing. Row 0 is at the bottom.

    def _geometry(self, width, height):
        columns, rows = self.game.size
        cell = min(width / columns, height / rows)
        return cell, (width - cell * columns) / 2, (height + cell * rows) / 2

    def _draw(self, _area, cr, width, height):
        cell, left, bottom = self._geometry(width, height)
        columns, rows = self.game.size
        cr.set_source_rgb(0.16, 0.17, 0.20)
        cr.rectangle(left, bottom - cell * rows, cell * columns, cell * rows)
        cr.fill()
        marked = self.game.group(*(self.cursor if self.show_cursor else self.hover or (-1, 0)))
        for (x, y), value in self.game.board.get_value_map().items():
            _name, color, mark = BLOCKS[value]
            px, py = left + x * cell, bottom - (y + 1) * cell
            if (x, y) in marked:
                color = tuple(0.45 + 0.55 * c for c in color)
            cr.set_source_rgb(*color)
            cr.rectangle(px + 1, py + 1, cell - 2, cell - 2)
            cr.fill()
            dark = value in (1, 4) and (x, y) not in marked
            cr.set_source_rgba(1, 1, 1, 0.85) if dark else cr.set_source_rgba(0, 0, 0, 0.6)
            cx, cy, size = px + cell / 2, py + cell / 2, cell * 0.17
            if mark is None:
                cr.arc(cx, cy, size, 0, 2 * math.pi)
            else:
                for dx, dy in mark:
                    cr.line_to(cx + dx * size, cy + dy * size)
                cr.close_path()
            cr.fill()
        if self.show_cursor and not self.game.won:
            x, y = self.cursor
            cr.set_source_rgb(1, 1, 1)
            cr.set_line_width(max(2.0, cell * 0.08))
            cr.rectangle(left + x * cell + 2, bottom - (y + 1) * cell + 2, cell - 4, cell - 4)
            cr.stroke()

    # Input

    def _cell_at(self, px, py):
        cell, left, bottom = self._geometry(self.area.get_width(), self.area.get_height())
        return int((px - left) // cell), int((bottom - py) // cell)

    def _moved(self, _controller, px, py):
        cell = self._cell_at(px, py)
        if cell != self.hover:
            self.hover = cell
            self.show_cursor = False
            self.area.queue_draw()

    def _left(self, _controller):
        self.hover = None
        self.area.queue_draw()

    def _focus_left(self, _controller):
        self.show_cursor = False
        self.area.queue_draw()

    def _clicked(self, _gesture, _count, px, py):
        self.area.grab_focus()
        self.show_cursor = False
        self._remove(*self._cell_at(px, py))

    def _key(self, _controller, key, _code, _state):
        step = {Gdk.KEY_Up: (0, 1), Gdk.KEY_KP_Up: (0, 1), Gdk.KEY_Down: (0, -1), Gdk.KEY_KP_Down: (0, -1),
                Gdk.KEY_Left: (-1, 0), Gdk.KEY_KP_Left: (-1, 0),
                Gdk.KEY_Right: (1, 0), Gdk.KEY_KP_Right: (1, 0)}.get(key)
        if step:
            self.cursor = (self.cursor[0] + step[0], self.cursor[1] + step[1])
            self.show_cursor = True
            self._keep_cursor()
            self.area.queue_draw()
        elif key in (Gdk.KEY_Return, Gdk.KEY_KP_Enter, Gdk.KEY_space, Gdk.KEY_KP_End):
            self.show_cursor = True
            self._remove(*self.cursor)
        elif key in (Gdk.KEY_Page_Up, Gdk.KEY_KP_Page_Up):
            self._undo()
        elif key in (Gdk.KEY_Page_Down, Gdk.KEY_KP_Page_Down):
            self._redo()
        else:
            return False
        return True

    def _remove(self, x, y):
        self._stop_undoing()
        value = self.game.board.get_value(x, y)
        if value is None:
            return
        count = self.game.remove(x, y)
        if not count:
            self.status.set_text("That group is too small: it takes three or more touching blocks.")
            return
        self._refresh("Removed %d %s blocks. %d left." % (
            count, BLOCKS[value][0].lower(), len(self.game.board.get_value_map())))

    def _undo(self, _button=None):
        self._stop_undoing()
        if self.game.undo():
            self._refresh()

    def _redo(self, _button=None):
        self._stop_undoing()
        if self.game.redo():
            self._refresh()

    def _undo_to_solvable(self, _button=None):
        self._stop_undoing()
        self._undoing = GLib.timeout_add(UNDO_MS, self._undo_step)

    def _undo_step(self):
        if self.game.solvable_steps():
            self.game.undo()
        self._refresh()
        if self.game.solvable_steps():
            return GLib.SOURCE_CONTINUE
        self._undoing = 0
        self._refresh("The puzzle can be solved from here.")
        return GLib.SOURCE_REMOVE

    def _stop_undoing(self, *_args):
        if self._undoing:
            GLib.source_remove(self._undoing)
            self._undoing = 0

    def _replay(self, _button=None):
        self._stop_undoing()
        self.game.replay()
        self._refresh("The same puzzle again.")

    def _new(self, _button=None):
        self._stop_undoing()
        self.game.new_game()
        self._refresh("A new puzzle. It can be solved.")

    def _level_changed(self, menu, _spec):
        self._stop_undoing()
        self.game = ImplodeGame(menu.get_selected())
        self._refresh("A new %s puzzle. It can be solved." % LEVELS[self.game.level][0].lower())

    # Journal

    def read_file(self, file_path):
        """Open a saved game, also those of the GTK3 version; refuse anything else."""
        game = ImplodeGame.from_payload(json.loads(Path(file_path).read_text(encoding="utf-8")))
        self._stop_undoing()
        self.game = game
        self.level.handler_block_by_func(self._level_changed)
        self.level.set_selected(game.level)
        self.level.handler_unblock_by_func(self._level_changed)
        self._refresh()

    def write_file(self, file_path):
        """Save the puzzle with its undo steps, in the GTK3 version's format."""
        Path(file_path).write_text(json.dumps(self.game.to_payload()) + "\n", encoding="utf-8")
