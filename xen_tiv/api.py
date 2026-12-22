"""What the page can ask for: reading the parameters and shaping the answers.

A chord is written root:shape, such as 0:0-10-18 for C major; a path is chords
joined by commas. A parameter that makes no sense raises BadRequest with a
sentence that the page shows.
"""

import numpy as np

from xen_tiv import compare, tiv, tone
from xen_tiv.chord import Chord, Choice, sequence
from xen_tiv.describe import Described, chord_roughness, describe
from xen_tiv.edo import N, NAMES, note_name
from xen_tiv.next_chords import neighbours
from xen_tiv.osc_out import OscOut
from xen_tiv.progression import NoProgression, Settings, generate, replace_chord, tensions
from xen_tiv.progression_file import progression_json
from xen_tiv.roughness import harmonic_tone
from xen_tiv.scales import SCALE_GROUPS, SCALES, roots_inside, scale_notes
from xen_tiv.shapes import pitch_classes
from xen_tiv.tables import SIZES, Row, reach_into, row_of, same_share, select, span
from xen_tiv.tunings import TUNINGS, tune
from xen_tiv.weights import weights_31

MOST_ROWS = 200             # the longest list sent to the page
LONGEST_PATH = 500
FURTHEST = 1.1              # the distance slider's end; the two furthest triads are 1.02 apart

Query = dict[str, str]


class BadRequest(Exception):
    pass


# --- reading the parameters ---

def _number(query: Query, name: str, default: float, lo: float, hi: float) -> float:
    try:
        value = float(query.get(name, default))
    except ValueError:
        raise BadRequest(f"{name} must be a number") from None
    if not lo <= value <= hi:
        raise BadRequest(f"{name} must be from {lo:g} to {hi:g}")
    return value


def _whole(query: Query, name: str, default: int, lo: int, hi: int) -> int:
    value = _number(query, name, default, lo, hi)
    if value != int(value):
        raise BadRequest(f"{name} must be a whole number")
    return int(value)


def _range(query: Query, low_name: str, high_name: str, default: tuple[float, float],
           top: float) -> tuple[float, float]:
    low = _number(query, low_name, default[0], 0.0, top)
    high = _number(query, high_name, default[1], 0.0, top)
    if low > high:
        raise BadRequest(f"{low_name} must not be above {high_name}")
    return low, high


def _consonance(query: Query) -> tuple[float, float]:
    return _range(query, "least", "most", Settings.consonance, 1.0)


def _distance(query: Query) -> tuple[float, float]:
    return _range(query, "near", "far", Settings.distance, FURTHEST)


def _size(query: Query, name: str = "size") -> int:
    return _whole(query, name, Settings.size, min(SIZES), max(SIZES))


def _scale(query: Query) -> tuple[int, ...] | None:
    """The pitch classes chords must stay inside, or None for all of them."""
    name = query.get("scale", "")
    if not name:
        return None
    if name not in SCALES:
        raise BadRequest(f"there is no mode called {name!r}")
    return scale_notes(name, _whole(query, "scale_root", 0, 0, N - 1))


def _scale_name(query: Query) -> str:
    """The mode chosen, such as "C Orwell[9]", or "" for none."""
    scale = _scale(query)
    return f"{NAMES[scale[0]]} {query['scale']}" if scale else ""


def _bass(query: Query) -> bool:
    return query.get("bass", "0") != "0"


def _tuning(query: Query) -> str:
    tuning = query.get("tuning", "equal")
    if tuning not in TUNINGS:
        raise BadRequest(f"tuning must be one of {', '.join(TUNINGS)}")
    return tuning


def _choice(text: str) -> Choice:
    try:
        root, shape = text.split(":")
        choice = int(root), tuple(int(step) for step in shape.split("-"))
    except ValueError:
        raise BadRequest(f"{text!r} is not a chord; write one as 0:0-10-18") from None
    if not 0 <= choice[0] < N or row_of(choice[1]) is None:
        raise BadRequest(f"{text!r} is not a chord of 3, 4 or 5 notes in close position from 0")
    return choice


# --- shaping the answers ---

def _row_json(row: Row) -> dict:
    return {"shape": row.shape, "reading": row.label, "consonance": row.tiv}


def _chord_json(d: Described, chosen_mode: str) -> dict:
    """`chosen_mode` names the mode the user chose; when it is "", the mode was found for the chord."""
    notes = [{"step": step, "name": note_name(step), "hz": hz, "cents": cents}
             for step, hz, cents in zip(d.chord.steps, d.tuned.hz, d.tuned.cents)]
    return {
        **_row_json(d.row),
        "root": d.chord.root,
        "name": NAMES[d.chord.root],
        "notes": notes[: len(d.chord.voices)],
        "bass": None if d.chord.bass is None else notes[-1],
        "has_ratios": d.tuned.has_ratios,
        "distance": d.distance,
        "roughness": d.roughness,
        "vector": [[part.real, part.imag] for part in d.vector],
        "keys": [{"step": step, "name": note_name(step), "hz": hz} for step, hz in zip(d.keys, d.keys_hz)],
        "chosen_mode": chosen_mode,
        "mode": d.mode and {"steps": d.mode, "names": [NAMES[pc] for pc in d.mode], "hz": d.mode_hz},
    }


def setup(query: Query) -> dict:
    """What the page needs once, when it opens."""
    return {
        "steps_per_octave": N,
        "consonance": {"span": span(Settings.size), "start": Settings.consonance},
        "size": Settings.size,
        "distance": {"span": [0.0, FURTHEST], "start": Settings.distance},
        "scales": {group: list(modes) for group, modes in SCALE_GROUPS.items()},
        "tension": Settings.tension,
        "note_names": NAMES,
        "weights": weights_31().tolist(),
        "tone": {"amplitudes": harmonic_tone(1.0)[1].tolist(), "attack": tone.ATTACK_S,
                 "release": tone.RELEASE_S, "gain": tone.VOICE_GAIN},
    }


def fitted_range(query: Query) -> dict:
    """The consonance range for another chord size or mode, and the span of the slider.

    It keeps the share of chords, and reaches further down when the mode holds too few.
    """
    size = _size(query)
    kept = same_share(_consonance(query), _size(query, "size_before"), size)
    return {"range": reach_into(kept, size, _scale(query)), "span": span(size)}


def comparison(query: Query) -> dict:
    """The 12-tone comparison with Bernardes' weights, for the page; `xen-tiv check-weights` prints more."""
    derived = compare.fit(12, compare.Assumptions())
    published = compare.BERNARDES_SYMBOLIC / np.linalg.norm(compare.BERNARDES_SYMBOLIC)
    published_two = compare.two_note_consonances(published, 12)
    return {
        "weights": [{"k": k, "derived": d, "published": p}
                    for k, (d, p) in enumerate(zip(derived.weights, published), start=1)],
        "intervals": [{"name": name, "derived": d, "published": p, "rating": r} for name, d, p, r in
                      zip(compare.INTERVALS_12, derived.reached, published_two, compare.RATINGS_12)],
        "weights_correlation": compare.correlation(derived.weights, published),
        "ratings_correlation": {"derived": compare.correlation(derived.reached, compare.RATINGS_12),
                                "published": compare.correlation(published_two, compare.RATINGS_12)},
    }


def chords(query: Query) -> dict:
    """The chord shapes inside the consonance range, most consonant first."""
    rows = select(_size(query), _consonance(query), _scale(query))
    return {"count": len(rows),
            "rows": [_listed(row, query) for row in rows[:MOST_ROWS]]}


def _listed(row: Row, query: Query) -> dict:
    """A listed shape, heard from C, or in a mode from the first of its notes where the whole chord fits.

    `just_change` is how much rougher (or, below 0, smoother) it is in Adaptive
    JI than in 31-EDO, as a share; None if it has no ratios. It ranks nothing.
    """
    root = roots_inside(row.shape, _scale(query))[0]
    chord = _led([(root, row.shape)], query)[0]
    just_change = None
    if row.label:
        equal, just = (chord_roughness(tune(chord, tuning).hz) for tuning in ("equal", "just"))
        just_change = just / equal - 1.0
    return {**_row_json(row), "root": root, "name": NAMES[root], "just_change": just_change}


def _path(query: Query) -> list[Choice]:
    parts = query.get("path", "").split(",")
    if len(parts) > LONGEST_PATH:
        raise BadRequest("The path has become too long. Click a chord in the ranked list to start a new one.")
    return [_choice(part) for part in parts]


def _led(path: list[Choice], query: Query) -> list[Chord]:
    """The path's chords, voice-led."""
    voices = max(_size(query), max(len(shape) for _, shape in path))
    return sequence(path, voices, _bass(query))


def current(query: Query) -> dict:
    """The last chord of a path, voice-led through every chord before it.

    There are as many upper voices as the chosen chord size has notes, or
    more if a chord on the path needs them.
    """
    made = describe(_led(_path(query), query), _tuning(query), _scale(query))
    name = _scale_name(query)
    return {**_chord_json(made[-1], name), "before": _chord_json(made[-2], name) if len(made) > 1 else None}


def next_chords(query: Query) -> dict:
    """The chords that can follow `chord`, nearest first."""
    root, shape = _choice(query.get("chord", ""))
    found = neighbours(pitch_classes(shape, root), _size(query), _consonance(query), _distance(query), _scale(query))
    return {"count": len(found),
            "rows": [{**_row_json(c.row), "root": c.root, "name": NAMES[c.root],
                      "distance": c.distance, "shared": c.shared} for c in found[:MOST_ROWS]]}


# --- the progression and its exports ---

def _settings(query: Query) -> Settings:
    length = _whole(query, "length", Settings.length, 3, 32)
    return Settings(length=length, size=_size(query), consonance=_consonance(query), distance=_distance(query),
                    scale=_scale(query), bass=_bass(query), tension=_tension_curve(query))


def _tension_curve(query: Query) -> tuple[float, ...]:
    """The tension asked for, as numbers from 0 to 1 joined by commas; they are stretched over the length."""
    if "tension" not in query:
        return Settings.tension
    try:
        curve = tuple(float(part) for part in query["tension"].split(","))
    except ValueError:
        raise BadRequest("tension must be numbers joined by commas") from None
    if not 2 <= len(curve) <= 32 or not all(0 <= t <= 1 for t in curve):
        raise BadRequest("tension must be 2 to 32 numbers from 0 to 1")
    return curve


def _chords_of(query: Query) -> list[Chord]:
    """The progression asked for: the chords of a `path`, or a new one from the seed."""
    if "path" in query:
        return _led(_path(query), query)
    made = generate(_settings(query), _seed(query))
    if isinstance(made, NoProgression):
        raise BadRequest(made.reason)
    return made


def _seed(query: Query) -> int:
    return _whole(query, "seed", 1, 0, 2**31)


def _progression(query: Query) -> tuple[list[Described], int]:
    return describe(_chords_of(query), _tuning(query), _scale(query)), _seed(query)


def _seconds(query: Query) -> float:
    return _number(query, "seconds", 2.0, 0.3, 20.0)


def progression(query: Query) -> dict:
    return _progression_json(_chords_of(query), query)


def _progression_json(chords: list[Chord], query: Query) -> dict:
    described = describe(chords, _tuning(query), _scale(query))
    from_last = tiv.distance(chords[-1].pcs, chords[0].pcs, weights_31())      # it is a loop
    answer = [{**_chord_json(d, _scale_name(query)), "tension": tension} for d, tension in zip(described, tensions(_settings(query), chords))]
    answer[0]["distance"] = from_last
    return {"chords": answer}


def replace(query: Query) -> dict:
    """The progression `path` with the chord at `place` changed to come near the tension `target`."""
    path = _path(query)
    if len(path) < 3:
        raise BadRequest("a progression has at least 3 chords")
    place = _whole(query, "place", 1, 1, len(path) - 1)
    target = _number(query, "target", 0.5, 0.0, 1.0)
    found = replace_chord(_settings(query), _led(path, query), place, target)
    if isinstance(found, NoProgression):
        raise BadRequest(found.reason)
    return _progression_json(_led(path[:place] + [found] + path[place + 1:], query), query)


def wav_file(query: Query) -> tuple[bytes, str]:
    made, seed = _progression(query)
    return tone.wav_bytes(tone.render([d.tuned.hz for d in made], _seconds(query))), f"xen-tiv-{seed}.wav"


def json_file(query: Query) -> tuple[bytes, str]:
    s, seed = _settings(query), _seed(query)
    settings = {
        "seed": seed, "edited": query.get("edited") == "1",
        "notes": s.size, "consonance": s.consonance, "distance": s.distance,
        "mode": query.get("scale") or None, "mode_root": s.scale[0] if s.scale else None,
        "tension": s.tension, "tuning": _tuning(query), "bass": s.bass, "seconds": _seconds(query),
    }
    return progression_json(settings, progression(query)["chords"]), f"xen-tiv-{seed}.json"


# --- OSC ---

def _hz_list(query: Query, name: str) -> list[float]:
    try:
        return [float(hz) for hz in query.get(name, "").split(",") if hz]
    except ValueError:
        raise BadRequest(f"{name} must be numbers joined by commas") from None


def send_osc(out: OscOut, what: str, query: Query) -> None:
    """Passes on what the page plays. `number` rises with every request, `wait` is in seconds."""
    if what == "chord":
        bass = _hz_list(query, "bass")
        out.chord(_number(query, "number", 0, 0, 1e18), _number(query, "wait", 0, 0, 60), query.get("name", ""),
                  query.get("ratios", ""), _number(query, "consonance", 0, 0, 1), _hz_list(query, "mode"),
                  _hz_list(query, "voices"), bass[0] if bass else None)
    elif what == "off":
        out.off(_number(query, "number", 0, 0, 1e18))
    elif what == "key":
        out.key(_whole(query, "n", 1, 1, 12), _number(query, "hz", 0, 0, 1e5), _whole(query, "on", 0, 0, 1))
    elif what == "test":
        out.test()
    else:
        raise BadRequest(f"nothing called {what!r} can be sent")


# --- every address and what answers it ---

ANSWERS = {
    "/api/setup": setup,
    "/api/chords": chords,
    "/api/fitted_range": fitted_range,
    "/api/current": current,
    "/api/next": next_chords,
    "/api/comparison": comparison,
    "/api/progression": progression,
    "/api/replace": replace,
}
FILES = {
    "/api/progression.wav": (wav_file, "audio/wav"),
    "/api/progression.json": (json_file, "application/json"),
}
