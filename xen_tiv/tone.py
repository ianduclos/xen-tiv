"""The tone, rendered: the same sound the browser makes, as samples.

A voice is a sum of harmonic sines with the amplitudes the roughness measure
assumes. Chords are struck together and held; each fades out while the next
fades in. The page's synth (page/synth.js) uses these same constants.
"""

import io
import wave

import numpy as np

from xen_tiv.roughness import harmonic_tone

SAMPLE_RATE = 44100
ATTACK_S = 0.04
RELEASE_S = 0.25
VOICE_GAIN = 0.055      # leaves room for six voices, and for one chord fading under the next


def _envelope(count: int, held_s: float) -> np.ndarray:
    """Up in a straight line, held, then down in a straight line."""
    t = np.arange(count) / SAMPLE_RATE
    up = np.minimum(t / ATTACK_S, 1.0)
    down = np.clip(1.0 - (t - held_s) / RELEASE_S, 0.0, 1.0)
    return np.minimum(up, down)


def _voice(hz: float, count: int) -> np.ndarray:
    """One steady note: its partials summed, those too high for the sample rate left out."""
    t = np.arange(count) / SAMPLE_RATE
    freqs, amps = harmonic_tone(hz)
    return sum(a * np.sin(2.0 * np.pi * f * t) for f, a in zip(freqs, amps) if f < SAMPLE_RATE / 2)


def render(chords_hz: list[tuple[float, ...]], seconds: float) -> np.ndarray:
    """The chords one after another, `seconds` each, as samples from -1 to 1."""
    count = round((seconds + RELEASE_S) * SAMPLE_RATE)
    envelope = _envelope(count, seconds)
    out = np.zeros(round(len(chords_hz) * seconds * SAMPLE_RATE) + count)
    for i, chord in enumerate(chords_hz):
        start = round(i * seconds * SAMPLE_RATE)
        for hz in chord:
            out[start : start + count] += VOICE_GAIN * envelope * _voice(hz, count)
    end = round((len(chords_hz) * seconds + RELEASE_S) * SAMPLE_RATE)
    return out[:end]


def wav_bytes(samples: np.ndarray) -> bytes:
    """A mono 16-bit WAV file. Louder than full scale is turned down as a whole, never clipped."""
    peak = np.abs(samples).max()
    if peak > 1.0:
        samples = samples / peak
    file = io.BytesIO()
    with wave.open(file, "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(SAMPLE_RATE)
        out.writeframes(np.round(samples * 32767).astype("<i2").tobytes())
    return file.getvalue()
