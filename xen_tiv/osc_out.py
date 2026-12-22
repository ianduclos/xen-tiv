"""Sending what the page plays as OSC.

The page makes its chords a little ahead of time and says how long to wait;
the waiting is done here, so the messages are on time even when the page is
in the background, where browsers slow it down.

Requests from the page can overtake each other. Each carries a rising number,
and an "off" that arrives after a newer chord does not silence it.
"""

import socket
import threading

from xen_tiv.osc import Value, encode
from xen_tiv.osc_settings import OscSettings

BASS_VOICE = 0          # the implied fundamental; the chord's own voices are 1, 2, 3...


class OscOut:
    def __init__(self, target: tuple[str, int], root: str = OscSettings.root):
        self.target, self.root = target, root
        self._socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self._lock = threading.Lock()
        self._waiting: dict[float, threading.Timer] = {}    # chords not yet due, by their number
        self._newest_chord = self._newest_off = -1.0
        self._voices: list[float] = []                      # what is sounding, in Hz
        self._bass: float | None = None

    def send(self, name: str, *values: Value) -> None:
        try:
            self._socket.sendto(encode(f"{self.root}/{name}", *values), self.target)
        except OSError:
            pass                    # nobody there, or no network: the page plays on

    def chord(self, number: float, wait_s: float, name: str, ratios: str, consonance: float,
              mode: list[float], voices: list[float], bass: float | None) -> None:
        def sound() -> None:
            with self._lock:
                if self._waiting.pop(number, None) is None:
                    return          # called off in the meantime
                self.send("chord", name, ratios or "-", consonance)
                self.send("mode", *mode)
                for i, hz in enumerate(voices, start=1):
                    self.send("voice", i, hz, 1)
                for i, hz in enumerate(self._voices[len(voices):], start=len(voices) + 1):
                    self.send("voice", i, hz, 0)
                if bass is not None:
                    self.send("voice", BASS_VOICE, bass, 1)
                elif self._bass is not None:
                    self.send("voice", BASS_VOICE, self._bass, 0)
                self._voices, self._bass = voices, bass

        with self._lock:
            if number < self._newest_off:
                return
            self._newest_chord = max(self._newest_chord, number)
            timer = self._waiting[number] = threading.Timer(max(wait_s, 0.0), sound)
            timer.daemon = True
        timer.start()

    def off(self, number: float) -> None:
        with self._lock:
            self._newest_off = max(self._newest_off, number)
            for waiting in [n for n in self._waiting if n < number]:
                self._waiting.pop(waiting).cancel()
            if number > self._newest_chord:
                self._voices, self._bass = [], None
                self.send("off")

    def test(self) -> None:
        """One second of A4 on voice 1, to see whether anything arrives."""
        self.send("voice", 1, 440.0, 1)
        timer = threading.Timer(1.0, self.send, ("voice", 1, 440.0, 0))
        timer.daemon = True
        timer.start()

    def key(self, n: int, hz: float, on: int) -> None:
        self.send("key", n, hz, on)

    def close(self) -> None:
        self.off(float("inf"))
        self._socket.close()
