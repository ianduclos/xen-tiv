"""A progression as a JSON file: the settings it was made with, and every chord with its frequencies.

The page can import the file again. It then rebuilds the progression from the
settings and each chord's `root` and `shape`; the rest is there for other
programs to read.
"""

import json

FORMAT = "xen-tiv progression"
VERSION = 1
NOTE = ("Steps are 31 to the octave, counted from C0 (C4 is 124). Voices run from the lowest up. "
        "Cents are counted from 31-EDO. The distance and tension of the first chord are from the last: it is a loop.")


def _note(note: dict) -> dict:
    return {"name": note["name"], "step": note["step"], "hz": round(note["hz"], 4), "cents": round(note["cents"], 3)}


def _chord(chord: dict) -> dict:
    mode = chord["mode"]
    return {
        "name": chord["name"],
        "root": chord["root"],
        "shape": chord["shape"],
        "ratios": chord["reading"] or None,
        "voices": [_note(note) for note in chord["notes"]],
        "bass": chord["bass"] and _note(chord["bass"]),
        "consonance": round(chord["consonance"], 4),
        "distance": round(chord["distance"], 4),
        "tension": round(chord["tension"], 4),
        "roughness": {tuning: round(value, 4) for tuning, value in chord["roughness"].items()},
        "mode": mode and {"names": mode["names"], "hz": [round(hz, 4) for hz in mode["hz"]]},
    }


def progression_json(settings: dict, chords: list[dict]) -> bytes:
    """`chords` are as the page gets them (api.py)."""
    whole = {"format": FORMAT, "version": VERSION, "note": NOTE, "settings": settings,
             "chords": [_chord(chord) for chord in chords]}
    return (json.dumps(whole, indent=1, ensure_ascii=False) + "\n").encode()
