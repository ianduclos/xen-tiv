// The piano: recordings of a real one, every minor third, each played a little faster or slower to give the
// pitch asked for. An instrument like the one in synth.js.
//
// A piano is never exactly in tune with itself, so the pitch of each recording was measured and is given here;
// notes land where they should to within a cent or so. Salamander Grand Piano by Alexander Holm, CC-BY 3.0: see
// piano/CREDITS.txt.

const RECORDED = {      // Hz
  C1: 32.235, Ds1: 38.495, Fs1: 45.968, A1: 54.779, C2: 65.038, Ds2: 77.353, Fs2: 92.246, A2: 109.696,
  C3: 130.503, Ds3: 155.309, Fs3: 184.507, A3: 220.052, C4: 261.474, Ds4: 311.07, Fs4: 369.343, A4: 440.24,
  C5: 524.444, Ds5: 623.318, Fs5: 740.728, A5: 883.913, C6: 1050.248,
};
const LEVEL = 0.8;
const RELEASE = 0.35;       // seconds for a note let go to fade

// Loads the recordings, once. Answers a list of {hz, sound}.
let loading = null;
export function loadPiano(context) {
  loading ??= Promise.all(Object.entries(RECORDED).map(async ([name, hz]) => {
    const reply = await fetch(`piano/${name}.mp3`);
    if (!reply.ok) throw new Error("The piano recordings could not be loaded.");
    return { hz, sound: await context.decodeAudioData(await reply.arrayBuffer()) };
  })).catch((problem) => {
    loading = null;         // so that it can be tried again
    throw problem;
  });
  return loading;
}

export function makePiano(context, recordings) {
  const distance = (recording, hz) => Math.abs(Math.log2(recording.hz / hz));

  function start(hz, at, output) {
    const nearest = recordings.reduce((best, one) => (distance(one, hz) < distance(best, hz) ? one : best));
    const source = new AudioBufferSourceNode(context, { buffer: nearest.sound, playbackRate: hz / nearest.hz });
    const level = new GainNode(context, { gain: LEVEL });
    source.connect(level).connect(output);
    source.start(at);

    function stop(when) {
      if (when <= at) level.gain.setValueAtTime(0, when);       // called off before it began
      else {
        level.gain.setValueAtTime(LEVEL, when);
        level.gain.linearRampToValueAtTime(0, when + RELEASE);
      }
      source.stop(when + RELEASE);
    }
    return { stop };
  }

  return { start };
}
