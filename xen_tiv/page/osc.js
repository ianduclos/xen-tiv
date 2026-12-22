// OSC, seen from the page. Out: the server is told of every chord and key as it is played, and sends the
// messages. In: the server passes on each message it hears, and the page does what the matching control does.
// The addresses are in xen_tiv/osc_spec.py; `xen-tiv osc` prints them.

import { inBrowser } from "./python.js";
import { $, attempt, showProblem } from "./server.js";
import { noteOsc } from "./settings.js";

// A number that rises with every request, also after a reload: the server uses it to put them in order.
let last = 0;
const number = () => (last = Math.max(last + 1, Date.now() * 1000));

const tell = (what, parameters) =>
  fetch(`/api/osc/${what}?${new URLSearchParams(parameters)}`).catch(() => {});        // the sound does not depend on it

// For the "last sent" line on the Settings tab: the message most worth seeing.
const noteSent = (text) => noteOsc("sent", `${$("osc-root").value}/${text}`);

const send = {
  // `wait` is how many seconds from now the chord sounds.
  chord(chord, wait) {
    tell("chord", {
      number: number(), wait, name: chord.name, ratios: chord.reading, consonance: chord.consonance,
      voices: chord.notes.map((note) => note.hz).join(), bass: chord.bass ? chord.bass.hz : "",
      mode: chord.keys.map((key) => key.hz).join(),
    });
    noteSent(chord.bass ? `voice 0 ${chord.bass.hz.toFixed(2)} 1` : `voice ${chord.notes.length} ${chord.notes.at(-1).hz.toFixed(2)} 1`);
  },
  off() {
    tell("off", { number: number() });
    noteSent("off");
  },
  key(n, hz, on) {
    tell("key", { n, hz, on: on ? 1 : 0 });
    noteSent(`key ${n} ${hz.toFixed(2)} ${on ? 1 : 0}`);
  },
};

// On the web site there is no OSC: browsers cannot send it.
const nothing = () => {};
export const oscOut = inBrowser ? { chord: nothing, off: nothing, key: nothing } : send;

export function hearOsc({ player, keyboard, consonance, distance, fitted }) {
  const press = (id) => () => $(id).click();
  const fill = (id) => (value) => {
    $(id).value = value;
    $(id).dispatchEvent(new Event("change", { bubbles: true }));
  };
  const pick = (name) => (value) => document.querySelector(`[name=${name}][value="${value}"]`).click();

  const actions = {
    next: press("next-chord"),
    back: press("back"),
    hold: () => { if (!player.holding) $("hold").click(); if (!player.holding) $("hold").click(); },
    make: press("make"),
    another: press("another"),
    play: () => { if ($("play").textContent === "Play") $("play").click(); },
    stop: () => player.stop(),
    size: (notes) => { pick("size")(notes); return fitted(); },
    consonance: (least, most) => consonance.choose([Math.min(least, most), Math.max(least, most)]),
    distance: (nearest, furthest) => distance.choose([Math.min(nearest, furthest), Math.max(nearest, furthest)]),
    mode: (name, root) => {
      if (root !== undefined) $("scale-root").value = root;
      fill("scale")(name === "Any" ? "" : name);
      return fitted();
    },
    length: fill("length"),
    seed: fill("seed"),
    seconds: (seconds) => fill("seconds")(seconds.toFixed(1)),        // the field goes in tenths
    tuning: pick("tuning"),
    fundamental: (on) => { if ($("bass").checked !== Boolean(on)) $("bass").click(); },
    sound: pick("sound"),
    volume: (level) => {
      $("volume").value = level;
      $("volume").dispatchEvent(new Event("input"));
    },
    playback: (on) => { if ($("playback").checked !== Boolean(on)) $("playback").click(); },
    key: (n, on) => (on ? keyboard.press(n - 1) : keyboard.release(n - 1)),
  };

  const events = new EventSource("/api/events");
  let before = Promise.resolve();         // one message at a time, in the order they came
  events.addEventListener("message", (event) => { before = before.then(() => attempt(async () => {
    const { name, values, text, problem } = JSON.parse(event.data);
    noteOsc("heard", problem ? `Not understood: ${problem}` : text);
    if (problem) return;
    await actions[name](...values);
    setTimeout(() => {
      if (player.blocked) showProblem("Click anywhere on the page once: the browser allows sound only after that.");
    }, 300);
  })); });
}
