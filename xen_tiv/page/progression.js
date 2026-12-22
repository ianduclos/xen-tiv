// The progression: written on the server from the settings above, a length, a seed and a tension curve; then
// played in a loop, edited one chord at a time, saved, and opened again.

import { markColumn, showCurves } from "./charts.js";
import { $, ask, attempt, showProblem } from "./server.js";
import { notesOf } from "./player.js";
import { fileFrom, inBrowser, saveAs } from "./python.js";
import { readProgression } from "./progression_file.js";
import { renderWav } from "./wav.js";

// shared: the page's choices as the server's parameters. takeInHand: makes a chord the one the bar, the keyboard and
// the measures show. startCurve: the tension curve to begin with. useSettings: sets the page's choices to a file's.
export function setUpProgression({ player, shared, readingOf, element, makePressable, takeInHand, markSounding,
  noteNames, stepsPerOctave, startCurve, useSettings }) {
  // What the shown progression was made from. The settings may be changed afterwards without changing it.
  let made = null;            // {settings, chords, name, edited}
  let count = 0;
  let curve = startCurve;     // the tension asked for at each chord, 0 to 1
  let place = 0;              // the chord last played or chosen
  let upcoming = 0;           // the chord the loop plays next
  let playing = false;

  const pathOf = (chords) => chords.map((chord) => `${chord.root}:${chord.shape.join("-")}`).join(",");

  // The shown progression as the server's parameters, with the tuning and bass chosen now.
  const parameters = () => ({ ...made.settings, path: pathOf(made.chords), edited: made.edited ? 1 : 0,
    tuning: shared().tuning, bass: shared().bass });

  const inText = (values) => values.map((t) => t.toFixed(3)).join(",");

  // The same for saving: with the rings as they are now, and the speed.
  const saved = () => ({ ...parameters(), tension: inText(curve), seconds: $("seconds").value });

  // The curve stretched or squeezed to another number of chords.
  function resampled(values, length) {
    return Array.from({ length }, (_, i) => {
      const at = (i * (values.length - 1)) / (length - 1), low = Math.floor(at);
      return values[low] + (at - low) * ((values[low + 1] ?? values[low]) - values[low]);
    });
  }

  async function make(from = curve) {
    const length = Number($("length").value);
    const asked = length >= 3 && length <= 32 ? resampled(from, length) : from;
    const settings = { ...shared(), length, seed: $("seed").value, tension: inText(asked) };
    $("make").disabled = $("another").disabled = true;
    try {
      const { chords } = await ask("/api/progression", settings);
      open(settings, chords, asked, false);
    } finally {
      $("make").disabled = $("another").disabled = false;
    }
  }

  function open(settings, chords, asked, edited) {
    count += 1;
    curve = asked;
    made = { settings, chords, name: `progression ${count}`, edited };
    place = upcoming = 0;
    show();
  }

  // Opens a saved progression. The page changes only once the program has accepted all of the file.
  async function importFile(file) {
    const { settings, path, tension, seconds, edited } = readProgression(await file.text());
    const { chords } = await ask("/api/progression", { ...settings, path });
    await useSettings(settings);
    $("length").value = settings.length;
    $("seed").value = settings.seed;
    $("seconds").value = seconds;
    open(settings, chords, tension, edited);
    if (document.body.dataset.source === "progression") take(false);
  }

  // The same chords in the tuning and with the bass chosen now. A playing loop goes on.
  async function retune() {
    made.chords = (await ask("/api/progression", parameters())).chords;
    show();
    if (document.body.dataset.source === "progression") take(false);
  }

  // Changes one chord to come near the tension asked for, within the settings chosen now; the others stay.
  async function changeTension(i, target) {
    curve[i] = target;
    const before = pathOf(made.chords);
    try {
      const settings = { ...made.settings, ...shared(), size: made.settings.size };
      made.chords = (await ask("/api/replace", { ...settings, path: before, place: i, target })).chords;
      made.settings = settings;
      if (pathOf(made.chords) === before) {
        showProblem(`Chord ${i + 1} is already the nearest that fits between its neighbours. Widen a range for more choice.`);
        return;
      }
      made.edited = true;
      if (document.body.dataset.source === "progression" && place === i) take(false);
    } finally {
      show();
    }
  }

  const fromOf = (i) => `${made.name} ${i}`;

  function take(sounding) {
    takeInHand(made.chords[place], made.chords.at(place - 1), "progression", fromOf(place), sounding);
  }

  function chordButton(chord, i) {
    const button = element("button", "");
    button.append(element("span", `${chord.name} ${readingOf(chord)}`),
      element("span", chord.notes.map((note) => note.name).join(" "), "small"));
    return makePressable(button, fromOf(i), () => {
      place = i;
      take(true);
    });
  }

  function show() {
    const { seed, least, most, near, far, size, scale, scale_root } = made.settings;
    const mode = scale ? ` ${noteNames[scale_root]} ${scale}.` : "";
    $("made-with").textContent = `Seed ${seed}${made.edited ? ", edited" : ""}. ${size} notes, consonance ${least.toFixed(2)} to ${most.toFixed(2)}, distance ${near.toFixed(2)} to ${far.toFixed(2)}.${mode}`;
    $("progression").replaceChildren(...made.chords.map(chordButton));
    $("made").hidden = false;
    showCurves(made.chords, curve, stepsPerOctave, (i, target) => attempt(() => changeTension(i, target)));
    showExports();
    showPlace();
    markSounding();
  }

  function showExports() {
    const query = new URLSearchParams(saved());
    for (const kind of ["wav", "json"]) $(`export-${kind}`).href = `/api/progression.${kind}?${query}`;
  }

  function showPlace() {
    $("play").textContent = playing ? "Stop" : "Play";
    [...$("progression").children].forEach((chord, i) => chord.classList.toggle("playing", playing && i === place));
    markColumn(playing ? place : null);
  }

  function nextChord() {
    if (upcoming >= made.chords.length) upcoming = 0;
    const i = upcoming;
    upcoming += 1;
    return {
      chord: made.chords[i],
      seconds: Number($("seconds").value),
      begins: () => {
        place = Math.min(i, made.chords.length - 1);
        take(false);
        showPlace();
      },
    };
  }

  function play() {
    if (playing) {
      player.stop();
      return;
    }
    upcoming = 0;
    player.playLoop(nextChord, () => {
      playing = false;
      showPlace();
      markSounding();
    });
    playing = true;
    showPlace();
    markSounding();
  }

  $("make").addEventListener("click", () => attempt(() => make()));
  $("another").addEventListener("click", () => {
    $("seed").value = Number($("seed").value) + 1;
    attempt(() => make());
  });
  $("straighten").addEventListener("click", () => {
    attempt(() => make(startCurve));
  });
  $("seconds").addEventListener("change", () => {
    if (!$("seconds").checkValidity() || !$("seconds").value) $("seconds").value = 1;
    showExports();
  });
  $("play").addEventListener("click", play);

  // The links save straight from the server. Two cases are made here instead: a WAV of the piano, whose recordings
  // only the page has, and everything on the web site, where there is no server.
  for (const kind of ["wav", "json"]) $(`export-${kind}`).addEventListener("click", (event) => {
    const piano = kind === "wav" && document.querySelector("[name=sound]:checked").value === "piano";
    if (!piano && !inBrowser) return;
    event.preventDefault();
    attempt(async () => {
      if (!piano) {
        const { blob, name } = await fileFrom(`/api/progression.${kind}`, saved());
        saveAs(blob, name);
        return;
      }
      const pitches = made.chords.map((chord) => notesOf(chord).map((note) => note.hz));
      saveAs(await renderWav(pitches, Number($("seconds").value), player.makeInstrument), `xen-tiv-${made.settings.seed}-piano.wav`);
    });
  });

  $("import").addEventListener("click", () => $("import-file").click());
  $("import-file").addEventListener("change", (event) => {
    const [file] = event.target.files;
    if (file) attempt(() => importFile(file));
    event.target.value = "";            // so that the same file can be chosen again
  });

  return { make, retune };
}
