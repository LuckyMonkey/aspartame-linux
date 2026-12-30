"""Native GTK4 Mancala Activity.

A port of the GTK3 Mancala by Peter Hewitt: play against the wizard, sow the
stones one by one, get another turn for ending in your big dish, and capture
from the dish opposite. The rules live in :mod:`mancala_model`.

Keyboard: 1 to 6 play a dish; the left and right arrows move the marker and
Enter or Space plays the marked dish.
"""

import json
import math
from pathlib import Path

from gi.repository import Gdk, GLib, Gtk

from mancala_model import HOME, SIDE, THEM, YOU, Mancala
from sugar4.activity import SimpleActivity

SOW_MS, WIZARD_MS = 220, 900
STONE_COLORS = ((0.85, 0.22, 0.20), (0.18, 0.45, 0.80), (0.95, 0.75, 0.20), (0.25, 0.62, 0.35))


class MancalaActivity(SimpleActivity):
    def __init__(self, activity_handle=None):
        super().__init__(activity_handle)
        self.set_title("Mancala")
        self.game = Mancala()
        self.shown = list(self.game.dishes)
        self.marks = ()
        self.cursor = 1
        self._sowing = []
        self._message = ""
        self._timer = 0
        self._build()
        self._refresh("Your turn: choose a dish in the bottom row.")
        self.connect("destroy", self._stop)

    def _build(self):
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        root.set_margin_top(20); root.set_margin_bottom(20)
        root.set_margin_start(28); root.set_margin_end(28)
        root.update_property([Gtk.AccessibleProperty.LABEL], ["Mancala"])

        header = Gtk.Box(spacing=12)
        title = Gtk.Label(label="Mancala", xalign=0)
        title.add_css_class("mancala-title")
        title.set_hexpand(True)
        header.append(title)
        header.append(Gtk.Label(label="Play against"))
        self.opponent = Gtk.DropDown.new_from_strings(["the wizard", "another player"])
        self.opponent.update_property([Gtk.AccessibleProperty.LABEL], ["Play against"])
        self.opponent.connect("notify::selected", self._opponent_changed)
        header.append(self.opponent)
        root.append(header)

        self.status = Gtk.Label(xalign=0, wrap=True)
        self.status.add_css_class("mancala-status")
        self.status.update_property([Gtk.AccessibleProperty.LABEL], ["Game status"])
        root.append(self.status)

        self.area = Gtk.DrawingArea(accessible_role=Gtk.AccessibleRole.GROUP)
        self.area.set_hexpand(True); self.area.set_vexpand(True)
        self.area.set_content_height(300)
        self.area.set_focusable(True)
        self.area.set_draw_func(self._draw)
        click = Gtk.GestureClick(button=1)
        click.connect("released", self._clicked)
        self.area.add_controller(click)
        keys = Gtk.EventControllerKey()
        keys.connect("key-pressed", self._key)
        self.area.add_controller(keys)
        focus = Gtk.EventControllerFocus()
        focus.connect("enter", lambda _c: self.area.queue_draw())
        focus.connect("leave", lambda _c: self.area.queue_draw())
        self.area.add_controller(focus)
        root.append(self.area)

        self.score = Gtk.Label(xalign=0.5)
        self.score.update_property([Gtk.AccessibleProperty.LABEL], ["Games won"])
        root.append(self.score)

        controls = Gtk.Box(spacing=8)
        controls.set_halign(Gtk.Align.CENTER)
        new = Gtk.Button(label="New game")
        new.set_tooltip_text("Deal the stones again; the games won are kept")
        new.connect("clicked", self._new)
        controls.append(new)
        root.append(controls)
        self.set_canvas(root)

        provider = Gtk.CssProvider()
        provider.load_from_data(
            b" label.mancala-title { font-size: 26px; font-weight: bold; }"
            b" label.mancala-status { font-size: 18px; }"
            b" button { min-height: 40px; border-radius: 19px; }")
        display = Gdk.Display.get_default()
        if display:
            Gtk.StyleContext.add_provider_for_display(
                display, provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

    # Names and state

    def _wizard(self):
        return self.opponent.get_selected() == 0

    def _name(self, side):
        if self._wizard():
            return "You" if side == YOU else "The wizard"
        return "Player %d" % (side + 1)

    def _verb(self, side, plain, with_s):
        return "%s %s" % (self._name(side), plain if self._wizard() and side == YOU else with_s)

    def _turn_text(self):
        if self._wizard():
            return "Your turn: choose a dish." if self.game.turn == YOU else "The wizard is thinking."
        return "Player %d: choose a dish in the %s row." % (
            self.game.turn + 1, "bottom" if self.game.turn == YOU else "top")

    def _refresh(self, message=None):
        game = self.game
        if game.over and not self._sowing:
            yours, theirs = game.dishes[HOME[YOU]], game.dishes[HOME[THEM]]
            if game.winner is None:
                message = "A draw: 24 stones each."
            else:
                message = "%s with %d stones to %d." % (
                    self._verb(game.winner, "win", "wins"), max(yours, theirs), min(yours, theirs))
        self.status.set_text(message or self._turn_text())
        self.score.set_text("Games won: %s %d, %s %d" % (
            self._name(YOU).lower() if self._wizard() else "player 1", game.wins[YOU],
            "the wizard" if self._wizard() else "player 2", game.wins[THEM]))
        self._describe()
        self.area.queue_draw()

    def _describe(self):
        self.area.update_property([Gtk.AccessibleProperty.LABEL], [
            "Dish %d, %d stones. Big dishes: %s %d, %s %d" % (
                self._number(self.cursor), self.shown[self.cursor],
                self._name(YOU).lower(), self.shown[HOME[YOU]],
                self._name(THEM).lower(), self.shown[HOME[THEM]])])

    @staticmethod
    def _number(dish):
        """1 to 6 from the left, in both rows."""
        return dish if dish < 7 else 14 - dish

    def _mover(self):
        """The side whose dishes can be chosen now, or None."""
        if self.game.over or self._sowing or (self._wizard() and self.game.turn == THEM):
            return None
        return self.game.turn

    # Drawing

    def _place(self, dish, width, height):
        """Centre and radii of a dish."""
        unit = min(width / 8, height / 2.6)
        left, top = (width - 8 * unit) / 2, height / 2
        if dish in HOME.values():
            return left + (0.5 if dish == HOME[THEM] else 7.5) * unit, top, unit * 0.42, unit * 1.05
        row = 0.58 if dish < 7 else -0.58
        return left + (self._number(dish) + 0.5) * unit, top + row * unit, unit * 0.43, unit * 0.43

    def _draw(self, _area, cr, width, height):
        unit = min(width / 8, height / 2.6)
        cr.set_source_rgb(0.62, 0.40, 0.22)
        x, y, w, h, r = (width - 8 * unit) / 2, height / 2 - unit * 1.2, unit * 8, unit * 2.4, unit * 0.4
        for cx, cy, a in ((x + w - r, y + r, -0.5), (x + w - r, y + h - r, 0), (x + r, y + h - r, 0.5), (x + r, y + r, 1)):
            cr.arc(cx, cy, r, a * math.pi, (a + 0.5) * math.pi)
        cr.close_path()
        cr.fill()
        mover = self._mover()
        cr.select_font_face("Sans", 0, 1)
        for dish, count in enumerate(self.shown):
            cx, cy, rx, ry = self._place(dish, width, height)
            cr.new_path()       # text leaves a point behind that an arc would join up with
            cr.save()
            cr.translate(cx, cy); cr.scale(rx, ry)
            cr.arc(0, 0, 1, 0, 2 * math.pi)
            cr.restore()
            cr.set_source_rgb(*((0.93, 0.80, 0.45) if dish in self.marks else (0.40, 0.24, 0.12)))
            cr.fill_preserve()
            if mover is not None and dish in SIDE[mover] and count:
                cr.set_source_rgb(1.0, 0.95, 0.80)
                cr.set_line_width(max(2.0, unit * 0.035))
                cr.stroke()
            cr.new_path()
            self._stones(cr, count, cx, cy, rx, ry, unit)
            text = str(count)
            cr.set_font_size(unit * (0.30 if dish in HOME.values() else 0.24))
            box = cr.text_extents(text)
            cr.arc(cx, cy, unit * 0.19, 0, 2 * math.pi)
            cr.set_source_rgba(1, 1, 1, 0.92)
            cr.fill()
            cr.set_source_rgb(0.1, 0.08, 0.05)
            cr.move_to(cx - box.width / 2 - box.x_bearing, cy - box.height / 2 - box.y_bearing)
            cr.show_text(text)
        if self.area.has_focus():
            cx, cy, rx, _ry = self._place(self.cursor, width, height)
            cr.set_source_rgb(1, 1, 1)
            cr.set_line_width(max(2.0, unit * 0.04))
            cr.rectangle(cx - rx * 1.12, cy - rx * 1.12, rx * 2.24, rx * 2.24)
            cr.stroke()

    @staticmethod
    def _stones(cr, count, cx, cy, rx, ry, unit):
        """Stones in a spiral, so the same number always looks the same."""
        for i in range(count):
            angle, reach = i * 2.4, 0.86 * math.sqrt((i + 1.5) / (max(count, 6) + 1.5))
            cr.arc(cx + rx * reach * math.cos(angle), cy + ry * reach * math.sin(angle), unit * 0.075, 0, 2 * math.pi)
            cr.set_source_rgb(*STONE_COLORS[i % len(STONE_COLORS)])
            cr.fill_preserve()
            cr.set_source_rgba(0, 0, 0, 0.5)
            cr.set_line_width(1)
            cr.stroke()

    # Input

    def _clicked(self, _gesture, _count, px, py):
        self.area.grab_focus()
        for side in SIDE.values():
            for dish in side:
                cx, cy, rx, ry = self._place(dish, self.area.get_width(), self.area.get_height())
                if ((px - cx) / rx) ** 2 + ((py - cy) / ry) ** 2 <= 1.2:
                    self._choose(dish)
                    return

    def _key(self, _controller, key, _code, _state):
        side = SIDE[self._mover() if self._mover() is not None else YOU]
        dishes = sorted(side, key=self._number)
        digit = {getattr(Gdk, "KEY_%s%d" % (pad, n)): n for pad in ("", "KP_") for n in range(1, 7)}.get(key)
        step = {Gdk.KEY_Left: -1, Gdk.KEY_KP_Left: -1, Gdk.KEY_Right: 1, Gdk.KEY_KP_Right: 1}.get(key)
        if digit:
            self._choose(dishes[digit - 1])
        elif step:
            self.cursor = dishes[(self._number(self.cursor) - 1 + step) % 6]
            self._describe()
            self.area.queue_draw()
        elif key in (Gdk.KEY_Return, Gdk.KEY_KP_Enter, Gdk.KEY_space):
            self._choose(dishes[self._number(self.cursor) - 1])
        else:
            return False
        return True

    def _choose(self, dish):
        mover = self._mover()
        if mover is None:
            if not self.game.over:
                self.status.set_text("Wait for the stones." if self._sowing else "The wizard is thinking.")
            return
        if dish not in SIDE[mover] or not self.game.dishes[dish]:
            self.status.set_text("Choose a dish with stones on your own side.")
            return
        self._play(dish)

    # Play

    def _play(self, dish):
        side = self.game.turn
        self.cursor = dish if self._mover() is not None else self.cursor
        path, taken, again = self.game.move(dish)
        self.shown[dish] = 0
        self.marks = (dish,)
        self._sowing = list(path)
        text = "%s dish %d" % (self._verb(side, "played", "played"), self._number(dish))
        if taken:
            text += " and captured"
        text += "." if not again else ". The last stone fell in the big dish: another turn."
        self._message, self._taken = text, taken
        self._refresh(text)
        self._start(SOW_MS, self._sow_step)

    def _sow_step(self):
        if self._sowing:
            dish = self._sowing.pop(0)
            self.shown[dish] += 1
            self.marks = (dish,)
        if self._sowing:
            self.area.queue_draw()
            return GLib.SOURCE_CONTINUE
        self._timer = 0
        self._settle()
        return GLib.SOURCE_REMOVE

    def _settle(self):
        """The stones have landed: show the real board and go on."""
        self._sowing = []
        self.shown = list(self.game.dishes)
        self.marks = self._taken or self.marks
        self._refresh("%s %s" % (self._message, self._turn_text()))
        if self._wizard() and self.game.turn == THEM and not self.game.over:
            self._start(WIZARD_MS, self._wizard_move)

    def _wizard_move(self):
        self._timer = 0
        self._play(self.game.wizard_choice())
        return GLib.SOURCE_REMOVE

    def _start(self, delay, step):
        self._stop()
        self._timer = GLib.timeout_add(delay, step)

    def _stop(self, *_args):
        if self._timer:
            GLib.source_remove(self._timer)
            self._timer = 0

    def _show_game(self, message=None):
        self._stop()
        self._sowing, self._taken, self.marks = [], (), ()
        self.shown = list(self.game.dishes)
        self.cursor = SIDE[self.game.turn][0] if not self._wizard() else 1
        self._refresh(message)
        if self._wizard() and self.game.turn == THEM and not self.game.over:
            self._start(WIZARD_MS, self._wizard_move)

    def _new(self, _button=None):
        self.game.new_game()
        self._show_game("New game. %s" % self._turn_text())

    def _opponent_changed(self, _menu, _spec):
        self._show_game()

    # Journal

    def read_file(self, file_path):
        """Open a saved game, also the GTK3 version's games won; refuse anything else."""
        text = Path(file_path).read_text(encoding="utf-8")
        game = Mancala.from_text(text)
        payload = json.loads(text) if text.lstrip().startswith("{") else {}
        players = "pits" in payload or payload.get("opponent") == "player"
        self.opponent.handler_block_by_func(self._opponent_changed)
        self.opponent.set_selected(1 if players else 0)
        self.opponent.handler_unblock_by_func(self._opponent_changed)
        self.game = game
        self._show_game()

    def write_file(self, file_path):
        """Save the stones, whose turn it is and the games won as JSON."""
        payload = self.game.to_payload()
        payload["opponent"] = "wizard" if self._wizard() else "player"
        Path(file_path).write_text(json.dumps(payload, sort_keys=True) + "\n", encoding="utf-8")
