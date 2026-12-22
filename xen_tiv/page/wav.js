// A progression as a WAV file made in the browser, for the sounds the server does not have (the piano).

const RATE = 44100;
const TAIL = 1;         // seconds left for the last chord to fade

// chords: a list of lists of Hz. makeInstrument is given an audio context, as in player.js.
export async function renderWav(chords, seconds, makeInstrument) {
  const context = new OfflineAudioContext(1, Math.ceil((chords.length * seconds + TAIL) * RATE), RATE);
  const instrument = makeInstrument(context);
  chords.forEach((pitches, i) => {
    for (const hz of pitches) instrument.start(hz, i * seconds, context.destination).stop((i + 1) * seconds);
  });
  return wavFile((await context.startRendering()).getChannelData(0));
}

// 16 bits, one channel. Louder than full scale is turned down as a whole, never clipped.
function wavFile(samples) {
  const peak = samples.reduce((most, sample) => Math.max(most, Math.abs(sample)), 1);
  const data = new DataView(new ArrayBuffer(44 + 2 * samples.length));
  const text = (at, letters) => [...letters].forEach((letter, i) => data.setUint8(at + i, letter.charCodeAt(0)));
  text(0, "RIFF"); data.setUint32(4, 36 + 2 * samples.length, true); text(8, "WAVEfmt ");
  data.setUint32(16, 16, true); data.setUint16(20, 1, true); data.setUint16(22, 1, true);
  data.setUint32(24, RATE, true); data.setUint32(28, 2 * RATE, true); data.setUint16(32, 2, true); data.setUint16(34, 16, true);
  text(36, "data"); data.setUint32(40, 2 * samples.length, true);
  samples.forEach((sample, i) => data.setInt16(44 + 2 * i, Math.round((sample / peak) * 32767), true));
  return new Blob([data], { type: "audio/wav" });
}
