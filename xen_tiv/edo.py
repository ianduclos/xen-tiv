"""Equal divisions of the octave (EDO): steps to cents, Hz and note names.

A step counts equal divisions upward from C0, so in 31-EDO step 124 is C4
(4 octaves of 31). A pitch class is a step without its octave, 0 to 30.
The tuning reference is A4 = 440 Hz.
"""

N = 31
A4_STEP = 23 + 4 * N
A4_HZ = 440.0

# 31-EDO is close to quarter-comma meantone. A sharp raises a note by 2 steps and a flat lowers it by 2, so a half
# sharp or half flat is 1 step, and C♯ (2) is lower than D♭ (3).
NAMES = ("C", "C½♯", "C♯", "D♭", "D½♭", "D", "D½♯", "D♯", "E♭", "E½♭", "E", "E½♯", "F½♭", "F", "F½♯", "F♯",
         "G♭", "G½♭", "G", "G½♯", "G♯", "A♭", "A½♭", "A", "A½♯", "A♯", "B♭", "B½♭", "B", "B½♯", "C½♭")


def cents(step: float, n: int = N) -> float:
    """How many cents a number of steps spans."""
    return step * 1200.0 / n


def equal_hz(step: int, ref_hz: float = A4_HZ, ref_step: int = A4_STEP, n: int = N) -> float:
    """The frequency of a step in the equal division, tuned from the reference."""
    return ref_hz * 2.0 ** ((step - ref_step) / n)


def note_name(step: int) -> str:
    """The name of a 31-EDO step with its octave, such as "E♭4"."""
    octave, pitch_class = divmod(step, N)
    name = NAMES[pitch_class]
    if name == "C½♭":           # C½♭ belongs to the octave of the C just above it
        octave += 1
    return f"{name}{octave}"
