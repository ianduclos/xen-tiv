// The synth: one steady tone per voice, with the overtones the roughness measure assumes.
//
// An instrument is any object with start(hz, at, output), which begins a note at time `at` (in the audio
// clock's seconds) and returns a voice with stop(at). The piano (piano.js) is another. This one's voices can also glide(hz, at).

const GLIDE = 0.08;         // seconds to reach another pitch, near enough

// tone: {amplitudes, attack, release, gain}, sent by the server so that sound and measure agree.
export function makeSynth(context, tone) {
  const sines = new Float32Array([0, ...tone.amplitudes]);
  const wave = context.createPeriodicWave(new Float32Array(sines.length), sines, { disableNormalization: true });

  function start(hz, at, output) {
    const oscillator = new OscillatorNode(context, { frequency: hz, periodicWave: wave });
    const level = new GainNode(context, { gain: 0 });
    oscillator.connect(level).connect(output);
    level.gain.setValueAtTime(0, at);
    level.gain.linearRampToValueAtTime(tone.gain, at + tone.attack);
    oscillator.start(at);

    // Fade out from whatever level the note has reached, so that stopping early does not click.
    function stop(when) {
      const reached = tone.gain * Math.min(Math.max((when - at) / tone.attack, 0), 1);
      level.gain.cancelScheduledValues(when);
      level.gain.setValueAtTime(reached, when);
      level.gain.linearRampToValueAtTime(0, when + tone.release);
      oscillator.stop(when + tone.release);
    }
    // Slides quickly to another pitch.
    function glide(to, when) {
      oscillator.frequency.cancelScheduledValues(when);
      oscillator.frequency.setTargetAtTime(to, when, GLIDE / 4);
    }
    return { stop, glide };
  }

  return { start };
}
