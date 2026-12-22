"""Every OSC address, in one place. `xen-tiv osc` prints this list; `read` checks a message against it."""

from dataclasses import dataclass
from textwrap import wrap

from xen_tiv.edo import N
from xen_tiv.osc import Value
from xen_tiv.osc_settings import OscSettings
from xen_tiv.scales import SCALES

# The modes by plain words, easy to type in a patch: "Harmonic minor, Hijaz" is harmonic-minor, "Mothra[11]" mothra11.
MODE_WORDS = {name.split(",")[0].replace(" ", "-").replace("[", "").replace("]", "").lower(): name for name in SCALES}


@dataclass(frozen=True)
class Number:
    name: str
    low: float
    high: float
    whole: bool = False
    optional: bool = False

    def __str__(self) -> str:
        text = f"{self.name} {self.low:g}..{self.high:g}"
        return f"[{text}]" if self.optional else text


@dataclass(frozen=True)
class Word:
    name: str
    choices: tuple[str, ...]
    optional: bool = False

    def __str__(self) -> str:
        return f"{self.name}: " + " | ".join(self.choices)


@dataclass(frozen=True)
class Sent:
    name: str
    values: str
    example: str
    meaning: str


@dataclass(frozen=True)
class Heard:
    group: str
    name: str
    values: tuple[Number | Word, ...]
    example: str
    meaning: str


# Both lists have the most useful messages first.
SENT = (
    Sent("voice", "n  hz  on", "1 261.63 1", "Voice n plays this pitch. on is 0 when it ends. Voices 1 to 5 are the chord, from the lowest up."),
    Sent("voice 0", "hz  on", "65.41 1", "The bass: voice 0 is the implied fundamental, sent only while that is on."),
    Sent("off", "", "", "Every voice ends, voice 0 too."),
    Sent("chord", "name  ratios  consonance", "C 4:5:6 0.632", "Which chord it is, sent just before its voices. ratios is - when it has none."),
    Sent("mode", "hz hz ...", "261.63 294.21 ...", "The notes of the chord's mode, as on the keyboard."),
    Sent("key", "n  hz  on", "3 329.01 1", "A key of the keyboard. Sent again when a held key changes pitch."),
)

PLAY, CHOOSE, MORE = "Play", "Choose the chords", "Tuning, sound and keys"
HEARD = (
    Heard(PLAY, "play", (), "", "Play the progression in a loop."),
    Heard(PLAY, "stop", (), "", "Stop whatever sounds."),
    Heard(PLAY, "next", (), "", "Go to a new chord, picked at random."),
    Heard(PLAY, "back", (), "", "Go back to the chord before."),
    Heard(PLAY, "hold", (), "", "Sound the current chord until stop."),
    Heard(PLAY, "another", (), "", "Write another progression."),
    Heard(PLAY, "seconds", (Number("seconds", 0.3, 20),), "0.5", "Seconds per chord, in tenths."),
    Heard(CHOOSE, "size", (Number("notes", 3, 5, whole=True),), "4", "Notes in a chord."),
    Heard(CHOOSE, "mode", (Word("name", ("any", *MODE_WORDS)), Number("root", 0, N - 1, whole=True, optional=True)),
          "rast 5", "Stay inside a mode. root counts 31-EDO steps from C, so 5 is D."),
    Heard(CHOOSE, "consonance", (Number("least", 0, 1), Number("most", 0, 1)), "0.55 0.64", "The consonance range."),
    Heard(CHOOSE, "distance", (Number("nearest", 0, 1.1), Number("furthest", 0, 1.1)), "0.12 0.7", "The distance range."),
    Heard(CHOOSE, "length", (Number("chords", 3, 32, whole=True),), "8", "Chords in the next progression."),
    Heard(CHOOSE, "seed", (Number("seed", 0, 2**31 - 1, whole=True),), "12", "The seed of the next progression."),
    Heard(CHOOSE, "make", (), "", "Write the progression with these settings."),
    Heard(MORE, "tuning", (Word("name", ("equal", "just")),), "just", "31-EDO or Adaptive JI."),
    Heard(MORE, "fundamental", (Number("on", 0, 1, whole=True),), "1", "The implied fundamental, as voice 0."),
    Heard(MORE, "key", (Number("n", 1, 12, whole=True), Number("on", 0, 1)), "3 1", "Press a key of the keyboard; 0 lets it go."),
    Heard(MORE, "sound", (Word("name", ("synth", "piano")),), "piano", "The page's own sound."),
    Heard(MORE, "volume", (Number("level", 0, 1),), "0.8", "The page's own volume."),
    Heard(MORE, "playback", (Number("on", 0, 1, whole=True),), "0", "0 silences the page; OSC goes on."),
)
_BY_NAME = {message.name: message for message in HEARD}


def read(address: str, values: list[Value], root: str = OscSettings.root) -> tuple[str, list[Value]] | None:
    """The message as (name, values), checked and brought into range. None for a button let go.

    Raises ValueError with a sentence saying what was wrong.
    """
    known = _BY_NAME.get(address.removeprefix(root + "/")) if address.startswith(root + "/") else None
    if known is None:
        raise ValueError(f"no such address: {address}")
    if not known.values:                    # a button: whatever comes with it only says pressed or let go
        return None if values and values[0] == 0 else (known.name, [])
    needed = [value for value in known.values if not value.optional]
    if len(values) < len(needed):
        raise ValueError(f"{address} needs {len(needed)}: {', '.join(map(str, needed))}")
    checked = [_checked(address, wanted, value) for wanted, value in zip(known.values, values)]
    if known.name == "mode":
        checked[0] = MODE_WORDS.get(checked[0], "Any")
    return known.name, checked


def _checked(address: str, wanted: Number | Word, value: Value) -> Value:
    if isinstance(wanted, Word):
        match = next((choice for choice in wanted.choices if choice.lower() == str(value).lower()), None)
        if match is None:
            raise ValueError(f"{address}: {wanted}")
        return match
    if isinstance(value, str) or value != value:
        raise ValueError(f"{address}: {wanted.name} must be a number")
    value = min(max(value, wanted.low), wanted.high)
    return round(value) if wanted.whole else value


def as_data() -> dict:
    """Both lists for the page."""
    return {"sent": [vars(message) for message in SENT],
            "heard": [{**vars(message), "values": "  ".join(map(str, message.values))} for message in HEARD]}


def listing(settings: OscSettings) -> str:
    """The whole contract as text."""
    root = settings.root
    lines = [f"Sent to {settings.send_host} port {settings.send_port}, for every chord and key the page plays:"]
    for message in SENT:
        lines += ["", f"  {root}/{message.name}  {message.values}".rstrip(), f"      {message.meaning}"]
    lines += ["", "", f"Heard on port {settings.hear_port}, while the page is open:"]
    group = ""
    for message in HEARD:
        if message.group != group:
            group = message.group
            lines += ["", f"  -- {group} --"]
        lines += ["", f"  {root}/{message.name}  {message.example}".rstrip(), f"      {message.meaning}"]
        lines += [f"      {line}" for line in wrap("  ".join(map(str, message.values)), 90)]
    lines += ["", "", "Messages without values are buttons: they act on anything except a first value of 0.",
              "Numbers outside a range are brought into it."]
    return "\n".join(lines)
