// The page: the bar, the lists of chords, and the current chord. All music theory happens on the server;
// this file asks for it, shows it and passes pitches to the player.

import { showComparison } from "./comparison.js";
import { showMeasures } from "./charts.js";
import { dragNumber } from "./drag_number.js";
import { setUpKeyboard } from "./keyboard.js";
import { hearOsc, oscOut } from "./osc.js";
import { Player, notesOf } from "./player.js";
import { setUpProgression } from "./progression.js";
import { $, ask, askNewest, attempt } from "./server.js";
import { inBrowser } from "./python.js";
import { setUpSettings } from "./settings.js";
import { setUpTabs } from "./tabs.js";
import { setUpFolds, setUpHelp } from "./panels.js";
import { twoHandles } from "./two_handles.js";

const HISTORY_SHOWN = 8;

let setup, player, keyboard, progression;     // set once, when the page opens

// Everything the user has chosen. `history` is every chord so far, the current one last. One that was not
// led from the chord before it is marked `fresh`. `from` names the button it was chosen with.
const state = {
  size: null,                       // notes in a chord: 3, 4 or 5
  scale: "",
  scaleRoot: 0,
  consonance: null,
  distance: null,
  tuning: "equal",
  bass: false,
  history: [{ root: 0, shape: [0, 10, 18], name: "C", reading: "4:5:6", fresh: true, from: "chords 0-10-18" }],
  current: null,                    // the current chord of Step by step, as the server describes it
  inHand: null,                     // the chord last heard or chosen: {chord, before, source, from}
};

// The choices every tab shares, as the server's parameters.
const shared = () => ({
  size: state.size,
  scale: state.scale,
  scale_root: state.scaleRoot,
  least: state.consonance[0],
  most: state.consonance[1],
  near: state.distance[0],
  far: state.distance[1],
  tuning: state.tuning,
  bass: state.bass ? 1 : 0,
});

// --- writing chords ---

const asParameter = ({ root, shape }) => `${root}:${shape.join("-")}`;
// In 31-EDO a chord only comes near its ratios, so they are marked ≈; in Adaptive JI it has them exactly.
const ratiosOf = (chord) => (chord.reading && state.tuning === "equal" ? `≈ ${chord.reading}` : chord.reading);
const readingOf = (chord) => ratiosOf(chord) || chord.shape.join(" ");
const signed = (cents) => (Math.abs(cents) < 0.05 ? "0.0" : `${cents > 0 ? "+" : "−"}${Math.abs(cents).toFixed(1)}`);
// How much rougher or smoother Adaptive JI makes a chord, such as −6.7%.
const percent = (share) => (share === null ? "–" : `${signed(100 * share)}%`);
const howMany = (shown, count) => (count > shown ? `${shown} of ${count} shown` : "");

function element(tag, text, className = "") {
  return Object.assign(document.createElement(tag), { textContent: text, className });
}

function tableRow(cells, className = "") {
  const row = element("tr", "", className);
  row.append(...cells.map((text) => element("td", text)));
  return row;
}

// --- chords that can be pressed ---

// Makes a button sound a chord. `from` names the button: pressed again while its chord sounds, it stops it.
// `choose` makes the chord the one in hand and sounds it.
function makePressable(button, from, choose) {
  button.type = "button";
  button.classList.add("sounds");
  button.dataset.from = from;
  button.addEventListener("click", () => attempt(() => press(from, choose)));
  return button;
}

function press(from, choose) {
  if (state.inHand.from === from) pressInHand();
  else return choose();
}

function pressInHand() {
  if (player.busy) player.stop();
  else player.hold(state.inHand.chord);
}

// Takes a chord in hand: the bar, the keyboard and the measures show it. `source` is the tab it comes from, "steps"
// or "progression". If a chord is being held and the new one has other pitches, the new one takes over.
function takeInHand(chord, before, source, from, sounding) {
  const pitches = (one) => notesOf(one).map((note) => note.hz).join();
  const changed = player.holding && pitches(chord) !== pitches(state.inHand.chord);
  state.inHand = { chord, before, source, from };
  $("name").textContent = chord.name;
  $("reading").textContent = readingOf(chord);
  keyboard.show(chord);
  showMeasures(chord, before, setup.weights);
  document.body.dataset.source = source;
  $("measured").textContent = source === "steps" ? `Step by step, chord ${state.history.length}`
    : `Progression, chord ${Number(from.split(" ").at(-1)) + 1}`;
  if (sounding || changed) player.hold(chord);
  markSounding();
}

// Marks every button of the chord now held.
function markSounding() {
  const from = state.inHand?.from;
  $("hold").textContent = player.busy ? "Stop" : "Play";
  for (const button of document.querySelectorAll(".sounds")) {
    button.setAttribute("aria-pressed", player.holding && (!button.dataset.from || button.dataset.from === from));
  }
}

function chordRow(cells, columns) {
  const row = element("button", "", `row ${columns}`);
  row.append(...cells.map((text) => element("span", text)));
  return row;
}

// --- the lists ---

async function showChords() {
  const answer = await askNewest("chords", "/api/chords", shared());
  if (!answer) return;
  $("shape-count").textContent = answer.count;
  $("chords").replaceChildren(...answer.rows.map((chord) => {
    const from = `chords ${chord.shape.join("-")}`;
    const row = chordRow([chord.name, chord.shape.join(" "), ratiosOf(chord) || "–", percent(chord.just_change), chord.consonance.toFixed(3)], "chord-columns");
    return makePressable(row, from, () => goTo([...state.history, { ...chord, fresh: true, from }], true));
  }));
  $("chords-more").textContent = howMany(answer.rows.length, answer.count);
  markSounding();
}

const nextCells = (chord) => [chord.name, readingOf(chord),
  chord.distance ? chord.distance.toFixed(3) : "", chord.consonance.toFixed(3)];

let nextRows = [];      // the chords now listed under Next

// The Next chord button: moves to one of the listed chords, picked at random.
function nextChord() {
  const chord = nextRows[Math.floor(Math.random() * nextRows.length)];
  const from = `next ${state.history.length} ${asParameter(chord)}`;
  return goTo([...state.history, { ...chord, from }], true);
}

async function showNext() {
  const answer = await askNewest("next", "/api/next", { ...shared(), chord: asParameter(state.history.at(-1)) });
  if (!answer) return;
  $("next").replaceChildren(...answer.rows.map((chord) => {
    const from = `next ${state.history.length} ${asParameter(chord)}`;
    return makePressable(chordRow(nextCells(chord), "next-columns"), from,
      () => goTo([...state.history, { ...chord, from }], true));
  }));
  nextRows = answer.rows;
  $("next-chord").disabled = !nextRows.length;
  $("next").parentElement.scrollTop = 0;
  $("next-more").textContent = answer.count ? howMany(answer.rows.length, answer.count) : "No chord fits these settings. Widen a range.";
  markSounding();
}

// --- the current chord ---

// Makes the last chord of `history` the current one, and holds it if `sounding`. The server is given every
// chord it was led through. With `quietly`, a chord in hand from the progression stays in hand.
async function goTo(history, sounding, quietly = false) {
  const path = history.slice(history.findLastIndex((chord) => chord.fresh));
  const answer = await askNewest("current", "/api/current", { ...shared(), path: path.map(asParameter).join(",") });
  if (!answer) return;
  state.history = history;
  state.current = answer;
  showCurrent();
  showHistory();
  if (!quietly || state.inHand.source === "steps") takeInHand(answer, answer.before, "steps", history.at(-1).from, sounding);
  await showNext();
}

// After a change of tuning, bass or voices: the same chord again.
const refresh = () => goTo(state.history, false, true);

function showCurrent() {
  const chord = state.current;
  $("here").replaceChildren(makePressable(chordRow(nextCells({ ...chord, distance: null }), "next-columns"),
    state.history.at(-1).from, () => goTo(state.history, true)));

  const highestFirst = [...chord.notes].sort((a, b) => b.step - a.step);
  const cells = (note) => [note.name, note.step, note.hz.toFixed(2), signed(note.cents)];
  $("notes").replaceChildren(...highestFirst.map((note) => tableRow(cells(note))),
    ...(chord.bass ? [tableRow(cells(chord.bass), "bass")] : []));
  $("no-ratios").hidden = chord.has_ratios;

  const inChord = new Set(chord.notes.map((note) => note.step % setup.steps_per_octave));
  $("mode").replaceChildren(...(chord.mode
    ? chord.mode.steps.map((step, i) => element("span", chord.mode.names[i], inChord.has(step) ? "in-chord" : ""))
    : [element("span", "No seven-note mode holds this chord.")]));
  $("hear-mode").disabled = !chord.mode;
}

function showHistory() {
  const last = state.history.length - 1;
  const first = Math.max(0, last + 1 - HISTORY_SHOWN);
  $("history").replaceChildren(...state.history.slice(first).map((chord, i) => {
    const place = first + i;
    return makePressable(element("button", `${chord.name} ${readingOf(chord)}`),
      place === last ? chord.from : `history ${place}`, () => goTo(state.history.slice(0, place + 1), true));
  }));
  $("back").disabled = state.history.length < 2;
}

// --- the controls ---

// Waits until a handle rests for a moment before asking for new lists.
let settling;
function rangesMoved() {
  clearTimeout(settling);
  settling = setTimeout(() => attempt(() => Promise.all([showChords(), showNext()])), 80);
}

function setUpControls() {
  // The range last set by hand, and the chord size it was set for. Another size gets the range that holds the same
  // share of its chords.
  let byHand = { size: state.size, range: state.consonance };
  const consonance = twoHandles($("consonance"), {
    ...setup.consonance, names: ["Least", "Most"],
    onChange: (range) => {
      state.consonance = range;
      byHand = { size: state.size, range };
      rangesMoved();
    },
  });
  // Another size or mode: the range that keeps the share of chords, reaching further down if the mode has too few.
  let fitting = null;           // the fitting under way, for whoever has to wait for it
  async function fitRange() {
    const answer = await askNewest("range", "/api/fitted_range", { size: state.size, scale: state.scale,
      scale_root: state.scaleRoot, size_before: byHand.size, least: byHand.range[0], most: byHand.range[1] });
    if (!answer) return;
    state.consonance = answer.range;
    consonance.set(answer.span, answer.range);
    await Promise.all([showChords(), refresh()]);
  }
  $("size").querySelector(`[value="${state.size}"]`).checked = true;
  $("size").addEventListener("change", (event) => {
    state.size = Number(event.target.value);
    fitting = attempt(fitRange);
  });
  const distance = twoHandles($("distance"), {
    ...setup.distance, names: ["Nearest", "Furthest"],
    onChange: (range) => { state.distance = range; rangesMoved(); },
  });

  $("scale").append(...Object.entries(setup.scales).map(([group, names]) => {
    const options = Object.assign(document.createElement("optgroup"), { label: group });
    options.append(...names.map((name) => new Option(name)));
    return options;
  }));
  $("scale-root").append(...setup.note_names.map((name, pitchClass) => new Option(name, pitchClass)));
  for (const id of ["scale", "scale-root"]) $(id).addEventListener("change", () => {
    state.scale = $("scale").value;
    state.scaleRoot = $("scale-root").value;
    $("scale-root-label").hidden = !state.scale;
    fitting = attempt(fitRange);
  });

  // Sets every choice to those of an opened progression, given as the server's parameters.
  async function useSettings(chosen) {
    const range = [chosen.least, chosen.most];
    const { span } = await ask("/api/fitted_range", { ...chosen, size_before: chosen.size });
    Object.assign(state, { size: chosen.size, scale: chosen.scale, scaleRoot: chosen.scale_root, consonance: range,
      distance: [chosen.near, chosen.far], tuning: chosen.tuning, bass: chosen.bass === 1 });
    byHand = { size: state.size, range };
    $("size").querySelector(`[value="${state.size}"]`).checked = true;
    $("scale").value = state.scale;
    $("scale-root").value = state.scaleRoot;
    $("scale-root-label").hidden = !state.scale;
    consonance.set(span, range);
    distance.set(setup.distance.span, state.distance);
    $("tuning").querySelector(`[value="${state.tuning}"]`).checked = true;
    $("bass").checked = state.bass;
    await Promise.all([showChords(), refresh()]);
  }

  $("tuning").addEventListener("change", (event) => {
    state.tuning = event.target.value;
    attempt(() => Promise.all([showChords(), refresh(), progression.retune()]));
  });
  $("bass").addEventListener("change", (event) => {
    state.bass = event.target.checked;
    attempt(() => Promise.all([refresh(), progression.retune()]));
  });
  $("sound").addEventListener("change", (event) => attempt(async () => {
    await player.useSound(event.target.value);
    if (player.holding) player.hold(state.inHand.chord);
  }));
  $("volume").addEventListener("input", (event) => player.setVolume(Number(event.target.value)));

  $("now").addEventListener("click", pressInHand);
  $("hold").addEventListener("click", () => {
    if (player.busy) player.stop();
    else goTo(state.history, true);
  });
  for (const field of document.querySelectorAll("input[type=number]:not(.plain)")) dragNumber(field);
  $("hear-mode").addEventListener("click", () => player.playScale(state.current.mode.hz));
  $("next-chord").addEventListener("click", () => attempt(nextChord));
  $("back").addEventListener("click", () => attempt(() => goTo(state.history.slice(0, -1), true)));

  return { consonance, distance, fitted: () => fitting, useSettings };
}

// --- opening the page ---

// Another tab ends a chord that is being held. A progression plays on, so that it can be heard while reading.
setUpTabs($("tabs"), () => { if (player?.holding) player.stop(); });
setUpFolds();
setUpHelp();
attempt(async () => {
  document.body.classList.add("starting");
  $("starting").hidden = !inBrowser;
  setup = await ask("/api/setup", {});
  state.consonance = setup.consonance.start;
  state.distance = setup.distance.start;
  state.size = setup.size;
  player = new Player(setup.tone, markSounding, oscOut);
  keyboard = setUpKeyboard({ player, element, stepsPerOctave: setup.steps_per_octave });
  progression = setUpProgression({ player, shared, readingOf, element, makePressable, takeInHand, markSounding,
    noteNames: setup.note_names, stepsPerOctave: setup.steps_per_octave, startCurve: setup.tension,
    useSettings: (chosen) => ranges.useSettings(chosen) });
  const ranges = setUpControls();
  await Promise.all([showChords(), goTo(state.history, false), showComparison(tableRow)]);
  await progression.make();
  document.body.classList.remove("starting");
  $("starting").hidden = true;
  await setUpSettings({ player, element });
  if (!inBrowser) hearOsc({ player, keyboard, ...ranges });
});
