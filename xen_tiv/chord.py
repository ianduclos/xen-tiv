"""A chord in a sequence: which notes, and which voice plays each.

`sequence` turns a plain list of (root, shape) choices into voice-led chords.
Both halves of the program use it: chords picked one at a time on the page,
and the steps of a generated progression.
"""

from dataclasses import dataclass

from xen_tiv.bass import bass_step
from xen_tiv.shapes import pitch_classes
from xen_tiv.voice_leading import lead
from xen_tiv.voicing import close_voicing

Choice = tuple[int, tuple[int, ...]]        # (root, shape)


@dataclass(frozen=True)
class Chord:
    root: int                       # the pitch class the shape starts on
    shape: tuple[int, ...]          # close position from 0, such as (0, 10, 18)
    pcs: tuple[int, ...]            # the pitch classes, rising
    voices: tuple[int, ...]         # one step per upper voice
    bass: int | None                # the bass step, if there is a bass

    @property
    def steps(self) -> tuple[int, ...]:
        """Every note played: the upper voices, then the bass if there is one."""
        return self.voices if self.bass is None else self.voices + (self.bass,)


def sequence(choices: list[Choice], voice_count: int, bass: bool = False) -> list[Chord]:
    """The chosen chords, voice-led one from the next; with `bass`, each has its implied fundamental below."""
    chords: list[Chord] = []
    for root, shape in choices:
        pcs = pitch_classes(shape, root)
        if chords:
            voices, _ = lead(chords[-1].voices, pcs)
        else:
            voices = close_voicing(pcs, voice_count)
        bass_before = chords[-1].bass if chords else None
        chords.append(Chord(root, shape, pcs, voices, bass_step(pcs, voices, bass_before) if bass else None))
    return chords
