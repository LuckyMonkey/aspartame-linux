"""Short sounds through GStreamer; silent where it is missing."""

from pathlib import Path

try:
    import gi
    gi.require_version("Gst", "1.0")
    from gi.repository import Gst
    Gst.init(None)
except (ImportError, ValueError):
    Gst = None

DATA = Path(__file__).resolve().parent / "data"


class Sounds:
    def __init__(self):
        self._player = None

    def play(self, name):
        if Gst is None:
            return
        if self._player is None:
            self._player = Gst.ElementFactory.make("playbin", None)
        if self._player is not None:
            self._player.set_state(Gst.State.NULL)
            self._player.set_property("uri", (DATA / (name + ".ogg")).as_uri())
            self._player.set_state(Gst.State.PLAYING)

    def stop(self):
        if self._player is not None:
            self._player.set_state(Gst.State.NULL)
            self._player = None
