"""Native GTK4 Last One Loses Activity.

A port of the Last One Loses web activity by OLPC France: take one to three
sticks in turn with the computer, at three levels; whoever takes the last
stick loses. The rules live in :mod:`lol_model`.

Keyboard: 1 to 3 choose that many sticks, the left and right arrows and Space
choose single sticks, and Enter takes them.
"""

import json
import math
from pathlib import Path

from gi.repository import Gdk, GLib, Gtk

from lol_model import COMPUTER, MOST, YOU, LastOneLoses
from sugar4.activity import SimpleActivity

LEVELS = ("Easy", "Medium", "Hard")


class LastOneLosesActivity(SimpleActivity):
    def __init__(self, activity_handle=None):
        super().__init__(activity_handle)
        self.set_title("Last One Loses")
        self.game = LastOneLoses()
        self.chosen = set()
        self.cursor = 0
        self._timer = 0
        self._build()
        self._refresh()
        self.connect("destroy", self._stop)

    def _build(self):
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        root.set_margin_top(20); root.set_margin_bottom(20)
        root.set_margin_start(28); root.set_margin_end(28)
        root.update_property([Gtk.AccessibleProperty.LABEL], ["Last One Loses game"])

        header = Gtk.Box(spacing=12)
        title = Gtk.Label(label="Last One Loses", xalign=0)
        title.add_css_class("lol-title")
        title.set_hexpand(True)
        header.append(title)
        header.append(Gtk.Label(label="The computer plays"))
        self.levels = Gtk.DropDown.new_from_strings(list(LEVELS))
        self.levels.update_property([Gtk.AccessibleProperty.LABEL], ["The computer plays"])
        self.levels.connect("notify::selected", self._level_changed)
        header.append(self.levels)
        root.append(header)

        self.status = Gtk.Label(xalign=0, wrap=True)
        self.status.add_css_class("lol-status")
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

        self.remaining = Gtk.Label(xalign=0.5)
        self.remaining.update_property([Gtk.AccessibleProperty.LABEL], ["Sticks left"])
        root.append(self.remaining)

        controls = Gtk.Box(spacing=8)
        controls.set_halign(Gtk.Align.CENTER)
        self.take = Gtk.Button(label="Take")
        self.take.set_tooltip_text("Take the chosen sticks (Enter)")
        self.take.connect("clicked", self._take)
        controls.append(self.take)
        self.switch = Gtk.Button(label="Computer begins")
        self.switch.set_tooltip_text("Let the computer make the first move")
        self.switch.connect("clicked", self._switch)
        controls.append(self.switch)
        new = Gtk.Button(label="New game")
        new.connect("clicked", self._new)
        controls.append(new)
        root.append(controls)
        self.set_canvas(root)

        provider = Gtk.CssProvider()
        provider.load_from_data(
            b" label.lol-title { font-size: 26px; font-weight: bold; }"
            b" label.lol-status { font-size: 18px; }"
            b" button { min-height: 40px; border-radius: 19px; }")
        display = Gdk.Display.get_default()
        if display:
            Gtk.StyleContext.add_provider_for_display(
                display, provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

    # State

    def _yours(self):
        return self.game.turn == YOU and not self.game.over

    @staticmethod
    def _sticks(number):
        return "%d stick%s" % (number, "" if number == 1 else "s")

    def _refresh(self, message=""):
        game = self.game
        self.chosen = {stick for stick in self.chosen if stick < game.count}
        self.cursor = min(self.cursor, max(0, game.count - 1))
        if game.over:
            message = ""
            text = "The computer took the last stick. You win!" if game.winner == YOU \
                else "You took the last stick. The computer wins."
        elif self._yours():
            text = "Your turn: choose one to three sticks, then take them. Whoever takes the last one loses."
        else:
            text = "The computer is thinking."
        self.status.set_text(("%s %s" % (message, text)).strip())
        self.remaining.set_text("%s left" % self._sticks(game.count))
        self.take.set_label("Take %d" % len(self.chosen) if self.chosen and self._yours() else "Take")
        self.take.set_sensitive(self._yours() and bool(self.chosen))
        self.switch.set_sensitive(game.fresh and self._yours())
        self._describe()
        self.area.queue_draw()

    def _describe(self):
        chosen = "chosen" if self.cursor in self.chosen else "not chosen"
        self.area.update_property([Gtk.AccessibleProperty.LABEL], [
            "Sticks, %d of %d, %s" % (self.cursor + 1, self.game.count, chosen)
            if self.game.count else "No sticks left"])

    # Drawing

    def _geometry(self, width, height):
        """Distance between sticks, a stick's width, and the left, top and height of the row."""
        step = min(width / (self.game.size + 1), height / 5)
        return step, step * 0.55, (width - self.game.size * step) / 2, height * 0.08, height * 0.84

    def _draw(self, _area, cr, width, height):
        step, wide, left, top, tall = self._geometry(width, height)
        for stick in range(self.game.size):
            x = left + (stick + 0.5) * step - wide / 2
            if stick >= self.game.count:        # a mark where a stick was taken
                cr.set_source_rgba(0.5, 0.5, 0.5, 0.35)
                cr.rectangle(x, top + tall - wide * 0.25, wide, wide * 0.25)
                cr.fill()
                continue
            chosen = stick in self.chosen
            up = -height * 0.05 if chosen else 0        # chosen sticks stand out without colour too
            self._stick(cr, x + step * 0.07, top + up + step * 0.07, wide, tall)
            cr.set_source_rgba(0, 0, 0, 0.3)
            cr.fill()
            self._stick(cr, x, top + up, wide, tall)
            cr.set_source_rgb(*((0.12, 0.35, 0.80) if chosen else (0.65, 0.16, 0.16)))
            cr.fill_preserve()
            cr.set_source_rgb(*((0.05, 0.15, 0.40) if chosen else (0.30, 0.06, 0.06)))
            cr.set_line_width(max(1.0, wide * 0.06))
            cr.stroke()
            if self.area.has_focus() and self._yours() and stick == self.cursor:
                cr.rectangle(x - step * 0.12, top - height * 0.065, wide + step * 0.24, tall + height * 0.085)
                cr.set_source_rgb(0.95, 0.65, 0.1)
                cr.set_line_width(max(2.0, step * 0.05))
                cr.stroke()

    @staticmethod
    def _stick(cr, x, y, width, height):
        radius = width * 0.3
        cr.new_path()
        for cx, cy, turn in ((x + width - radius, y + radius, -0.5), (x + width - radius, y + height - radius, 0),
                             (x + radius, y + height - radius, 0.5), (x + radius, y + radius, 1)):
            cr.arc(cx, cy, radius, turn * math.pi, (turn + 0.5) * math.pi)
        cr.close_path()

    # Input

    def _clicked(self, _gesture, _count, px, _py):
        self.area.grab_focus()
        step, _wide, left, _top, _tall = self._geometry(self.area.get_width(), self.area.get_height())
        stick = math.floor((px - left) / step)
        if 0 <= stick < self.game.count:
            self._toggle(stick)

    def _key(self, _controller, key, _code, _state):
        number = {getattr(Gdk, "KEY_%s%d" % (pad, n)): n for pad in ("", "KP_") for n in (1, 2, 3)}.get(key)
        step = {Gdk.KEY_Left: -1, Gdk.KEY_KP_Left: -1, Gdk.KEY_Right: 1, Gdk.KEY_KP_Right: 1}.get(key)
        if number:
            self._select(number)
        elif step:
            self.cursor = min(max(0, self.game.count - 1), max(0, self.cursor + step))
            self._describe()
            self.area.queue_draw()
        elif key == Gdk.KEY_space:
            self._toggle(self.cursor)
        elif key in (Gdk.KEY_Return, Gdk.KEY_KP_Enter):
            self._take()
        else:
            return False
        return True

    def _toggle(self, stick):
        if not self._yours() or stick >= self.game.count:
            return
        self.cursor = stick
        if stick not in self.chosen and len(self.chosen) == MOST:
            self.status.set_text("Three sticks is the most you can take.")
            return
        self.chosen ^= {stick}
        self._refresh()

    def _select(self, number):
        """Choose that many sticks from the right."""
        if self._yours():
            count = self.game.count
            self.chosen = set(range(count - min(number, count), count))
            self._refresh()

    # Play

    def _take(self, _button=None):
        if not self._yours():
            return
        if not self.chosen:
            self.status.set_text("Choose one to three sticks first.")
            return
        number, self.chosen = len(self.chosen), set()
        self.game.take(number)
        self._refresh("You took %d." % number)
        self._think()

    def _think(self):
        """As in the web version: first the computer's sticks are marked, then taken."""
        self._stop()
        if self.game.turn == COMPUTER and not self.game.over:
            self._timer = GLib.timeout_add(400 + 50 * self.game.level, self._computer_step)

    def _computer_step(self):
        if not self.chosen:
            count = self.game.count
            self.chosen = set(range(count - self.game.think(), count))
            self._refresh()
            return GLib.SOURCE_CONTINUE
        self._timer = 0
        number, self.chosen = len(self.chosen), set()
        self.game.take(number)
        self._refresh("The computer took %d." % number)
        return GLib.SOURCE_REMOVE

    def _stop(self, *_args):
        if self._timer:
            GLib.source_remove(self._timer)
            self._timer = 0

    def _switch(self, _button):
        if self.game.fresh and self._yours():
            self.game.switch()
            self.chosen = set()
            self._refresh()
            self._think()

    def _new(self, _button=None):
        self._stop()
        self.game.new_game()
        self.chosen, self.cursor = set(), 0
        self._refresh("New game.")

    def _level_changed(self, menu, _spec):
        self.game.level = menu.get_selected() + 1

    # Journal

    def read_file(self, file_path):
        """Open a saved game, also those of the web version; refuse anything else."""
        game = LastOneLoses.from_payload(json.loads(Path(file_path).read_text(encoding="utf-8")))
        self._stop()
        self.game, self.chosen, self.cursor = game, set(), 0
        self.levels.set_selected(game.level - 1)
        self._refresh()
        self._think()

    def write_file(self, file_path):
        """Save the sticks, the level and whose turn it is, as the web version does."""
        Path(file_path).write_text(json.dumps(self.game.to_payload(), sort_keys=True) + "\n", encoding="utf-8")
