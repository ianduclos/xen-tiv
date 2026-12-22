// Playing chords, scales and progressions on an instrument. Every time is on the audio clock, so a
// progression keeps time even when the page is in the background.

import { loadPiano, makePiano } from "./piano.js";
import { makeSynth } from "./synth.js";

const SOON = 0.03;              // seconds between asking for a sound and hearing it
const SCALE_NOTE_SECONDS = 0.35;
const AHEAD = 0.15;             // how far ahead of the sound a loop's chords are made, in seconds
const TICK = 40;                // how often a loop looks whether the next chord is due, in milliseconds

// Browsers slow the clock of a page in the background, all the more when it is silent. A worker's keeps going.
function startTicker(tick) {
  const program = URL.createObjectURL(new Blob([`setInterval(() => postMessage(0), ${TICK})`], { type: "text/javascript" }));
  const worker = new Worker(program);
  URL.revokeObjectURL(program);
  worker.addEventListener("message", tick);
  return worker;
}

export const notesOf = (chord) => (chord.bass ? [...chord.notes, chord.bass] : chord.notes);

export class Player {
  // onHold is called whenever a held chord starts or stops. `out` is told of every chord and key, for OSC.
  constructor(tone, onHold, out) {
    this.tone = tone;
    this.onHold = onHold;
    this.out = out;
    this.makeInstrument = (context) => makeSynth(context, this.tone);
    this.holding = false;       // whether a chord is held until further notice
    this.volume = 0.8;
    this.playback = true;       // off: the page is silent, but keeps time and sends OSC
    this.sounding = [];         // {voice, start, end} for every note started or planned
  }

  // Browsers allow sound only after a click, so the audio is set up at the first one.
  open() {
    if (!this.context) {
      this.context = new AudioContext();
      this.output = new GainNode(this.context, { gain: this.level });
      this.output.connect(this.context.destination);
      this.instrument = this.makeInstrument(this.context);
    }
    this.context.resume();
    return this.context.currentTime + SOON;
  }

  // "synth" or "piano". What is sounding goes on as it is; the next note has the new sound.
  async useSound(name) {
    if (name === "piano") {
      this.open();
      const recordings = await loadPiano(this.context);
      this.makeInstrument = (context) => makePiano(context, recordings);
    } else {
      this.makeInstrument = (context) => makeSynth(context, this.tone);
    }
    if (this.context) this.instrument = this.makeInstrument(this.context);
  }

  // Whether the browser is holding the sound back until the page is clicked.
  get blocked() {
    return Boolean(this.context) && this.context.state !== "running";
  }

  // Whether anything that goes on until stopped is sounding.
  get busy() {
    return this.holding || Boolean(this.ended);
  }

  setVolume(volume) {
    this.volume = volume;
    this.output?.gain.setTargetAtTime(this.level, this.context.currentTime, 0.02);
  }

  setPlayback(on) {
    this.playback = on;
    this.setVolume(this.volume);
  }

  get level() {
    return this.playback ? this.volume : 0;
  }

  // Without `seconds` the note lasts until stop().
  note(hz, start, seconds = Infinity) {
    const voice = this.instrument.start(hz, start, this.output);
    if (seconds < Infinity) voice.stop(start + seconds);
    this.sounding.push({ voice, start, end: start + seconds });
  }

  // Holds a chord until stop(), or until something else is played.
  hold(chord) {
    this.stop();
    const start = this.open();
    for (const { hz } of notesOf(chord)) this.note(hz, start);
    this.out.chord(chord, SOON);
    this.holding = true;
    this.onHold();
  }

  // Presses key `n` of the keyboard: one note beside whatever else is sounding. Answers a key that can change
  // to another pitch, if the instrument can, and be let go.
  press(n, hz) {
    this.open();
    const { instrument, context, out } = this;
    const voice = instrument.start(hz, context.currentTime, this.output);
    out.key(n, hz, true);
    return {
      change(to) {
        if (!voice.glide || to === hz) return;
        hz = to;
        voice.glide(hz, context.currentTime);
        out.key(n, hz, true);
      },
      release() {
        voice.stop(context.currentTime);
        out.key(n, hz, false);
      },
    };
  }

  playScale(pitches) {
    this.stop();
    const start = this.open();
    pitches.forEach((hz, i) => this.note(hz, start + i * SCALE_NOTE_SECONDS, SCALE_NOTE_SECONDS));
  }

  // Plays until stop(). `next` is asked for each chord just before it is due, so a change to the chords or
  // the speed is heard at once; it answers {chord, seconds, begins}, and `begins` is called as the chord sounds.
  playLoop(next, ended) {
    this.stop();
    let due = this.open();
    const beginnings = [];          // chords made but not yet heard
    const tick = () => {
      if (!this.ticker) return;       // stopped, with one tick still on its way
      const now = this.context.currentTime;
      due = Math.max(due, now);
      while (due < now + AHEAD) {
        const { chord, seconds, begins } = next();
        for (const { hz } of notesOf(chord)) this.note(hz, due, seconds);
        this.out.chord(chord, due - now);
        beginnings.push({ due, begins });
        due += seconds;
      }
      while (beginnings.length && beginnings[0].due <= now + TICK / 2000) beginnings.shift().begins();
      this.sounding = this.sounding.filter(({ end }) => end > now);
    };
    this.ticker = startTicker(tick);
    this.ended = ended;
    tick();
  }

  // Everything sounding fades out; notes planned for later are never heard.
  stop() {
    this.ticker?.terminate();
    this.ticker = null;
    const now = (this.context?.currentTime ?? 0) + 0.01;
    for (const { voice, start, end } of this.sounding) {
      if (end > now) voice.stop(Math.max(now, start));      // a note not yet begun ends as it begins: silent
    }
    this.sounding = [];
    const { ended, holding } = this;
    if (ended || holding) this.out.off();
    this.ended = null;
    this.holding = false;
    ended?.();
    if (holding) this.onHold();
  }
}
