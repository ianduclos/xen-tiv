// The drawings: a progression's tension and its voices, a chord's roughness in each tuning, and its TIV.

import { $ } from "./server.js";

const SVG = "http://www.w3.org/2000/svg";

export function draw(tag, attributes, title) {
  const shape = document.createElementNS(SVG, tag);
  for (const [name, value] of Object.entries(attributes)) shape.setAttribute(name, value);
  if (title) shape.append(Object.assign(document.createElementNS(SVG, "title"), { textContent: title }));
  return shape;
}

export function drawText(x, y, text, attributes = {}) {
  return Object.assign(draw("text", { x, y, ...attributes }), { textContent: text });
}

// --- a progression: its tension above, its voices below, on one grid with a column for each chord ---

const WIDTH = 976, LEFT = 44, EDGE = 12;        // pixels
const TENSE = 0.8, CALM = 0.2, TALL = 120;      // the span and the height of the tension part
const GAP = 28, STEP = 4, FOOT = 22;            // the space between the parts, one 31-EDO step, the row of names
const NATURALS = { 0: "C", 5: "D", 10: "E", 13: "F", 18: "G", 23: "A", 28: "B" };

// asked: the tension asked for at each chord. onChange(place, target) is called when a ring is let go.
export function showCurves(chords, asked, stepsPerOctave, onChange) {
  const voices = chords[0].notes.map((_, voice) => chords.map((chord) => chord.notes[voice]));
  const bass = chords[0].bass ? [chords.map((chord) => chord.bass)] : [];
  const steps = [...voices, ...bass].flat().map((note) => note.step);
  const top = Math.max(...steps) + 2, bottom = Math.min(...steps) - 2;
  const voicesTop = TALL + GAP, voicesEnd = voicesTop + (top - bottom) * STEP, height = voicesEnd + FOOT;

  const column = (WIDTH - LEFT) / chords.length;
  const left = (i) => LEFT + i * column;
  const middle = (i) => left(i + 0.5);
  const pitchY = (step) => voicesTop + (top - step) * STEP;
  const tensionY = (t) => EDGE + ((TENSE - Math.min(TENSE, Math.max(CALM, t))) / (TENSE - CALM)) * (TALL - 2 * EDGE);

  const chart = draw("svg", { viewBox: `0 0 ${WIDTH} ${height}` });
  chart.append(...chords.map((_, i) => draw("rect", { class: "column", x: left(i), y: 0, width: column, height: voicesEnd })));
  drawGrid(chart, { chords, left, middle, pitchY, tensionY, top, bottom, voicesTop, voicesEnd, stepsPerOctave });
  voices.forEach((notes, i) => drawVoice(chart, notes, `Voice ${i + 1}`, "line", { left, pitchY, column }));
  bass.forEach((notes) => drawVoice(chart, notes, "Bass", "line bass", { left, pitchY, column }));
  drawTension(chart, chords, asked, { middle, tensionY, onChange });
  $("curves").replaceChildren(chart);
  $("voices-summary").textContent = movementOf(chords);
}

function drawGrid(chart, { chords, left, middle, pitchY, tensionY, top, bottom, voicesTop, voicesEnd, stepsPerOctave }) {
  const across = (y, kind = "grid") => draw("line", { class: kind, x1: LEFT, x2: WIDTH, y1: y, y2: y });
  for (const t of [0.2, 0.4, 0.6, 0.8]) chart.append(across(tensionY(t)));
  chart.append(drawText(0, tensionY(TENSE) + 4, "tense"), drawText(0, tensionY(CALM) + 4, "calm"));
  for (let step = bottom; step <= top; step += 1) {
    const name = NATURALS[step % stepsPerOctave];
    if (!name) continue;
    chart.append(across(pitchY(step), name === "C" ? "grid strong" : "grid"));
    if (name === "C" || name === "G") chart.append(drawText(0, pitchY(step) + 4, `${name}${Math.floor(step / stepsPerOctave)}`));
  }
  for (let i = 0; i <= chords.length; i += 1) {
    chart.append(draw("line", { class: "grid", x1: left(i), x2: left(i), y1: tensionY(TENSE), y2: tensionY(CALM) }),
      draw("line", { class: "grid", x1: left(i), x2: left(i), y1: voicesTop, y2: voicesEnd }));
  }
  chart.append(...chords.map((chord, i) => drawText(middle(i), voicesEnd + 17, chords.length > 16 ? i + 1 : chord.name, { "text-anchor": "middle" })));
}

// Flat where the voice holds its note, sloping where it moves.
function drawVoice(chart, notes, name, kind, { left, pitchY, column }) {
  const points = notes.flatMap((note, i) => [[left(i + 0.15), pitchY(note.step)], [left(i + 0.85), pitchY(note.step)]]);
  chart.append(draw("polyline", { class: kind, points: points.join(" ") }));
  notes.forEach((note, i) => {
    const moved = i ? note.step - notes[i - 1].step : null;
    const how = moved === null ? "" : moved === 0 ? ", held" : `, ${moved > 0 ? "up" : "down"} ${Math.abs(moved)}`;
    chart.append(draw("rect", { class: "hit", x: left(i), y: pitchY(note.step) - 7, width: column, height: 14 }, `${name}: ${note.name}${how}`));
  });
}

// The line is what the chords have; the rings are what is asked for. The first chord is home: no ring.
function drawTension(chart, chords, asked, { middle, tensionY, onChange }) {
  const has = chords.map((chord, i) => [i, chord.tension]);
  chart.append(draw("polyline", { class: "line", points: has.map(([i, t]) => `${middle(i)},${tensionY(t)}`).join(" ") }));
  chart.append(...has.map(([i, t]) => draw("circle", { class: "now-dot", cx: middle(i), cy: tensionY(t), r: 4 }, `Chord ${i + 1}: tension ${t.toFixed(2)}`)));

  for (let i = 1; i < chords.length; i += 1) {
    const ring = draw("circle", { class: "handle", cx: middle(i), cy: tensionY(asked[i]), r: 8, tabindex: 0, role: "slider",
      "aria-label": `Tension asked for at chord ${i + 1}`, "aria-valuemin": 0, "aria-valuemax": 1, "aria-valuenow": asked[i].toFixed(2) });
    let target = null;
    const move = (t) => {
      target = Math.min(TENSE, Math.max(CALM, t));
      ring.setAttribute("cy", tensionY(target));
    };
    ring.addEventListener("pointerdown", (event) => { ring.setPointerCapture(event.pointerId); target = asked[i]; });
    ring.addEventListener("pointermove", (event) => {
      if (target === null) return;
      const box = chart.getBoundingClientRect();
      const down = ((event.clientY - box.top) / box.width) * WIDTH;
      move(TENSE - ((down - EDGE) / (TALL - 2 * EDGE)) * (TENSE - CALM));
    });
    ring.addEventListener("pointerup", () => {
      if (target !== null && target !== asked[i]) onChange(i, target);
      target = null;
    });
    ring.addEventListener("keydown", (event) => {
      const by = { ArrowUp: 0.05, ArrowDown: -0.05 }[event.key];
      if (!by) return;
      event.preventDefault();
      move(asked[i] + by);
      onChange(i, target);
    });
    chart.append(ring);
  }
}

// Over the whole loop, the step from the last chord back to the first included.
function movementOf(chords) {
  const moves = chords.flatMap((chord, i) => chord.notes.map((note, voice) => Math.abs(note.step - chords.at(i - 1).notes[voice].step)));
  const mean = moves.reduce((sum, move) => sum + move, 0) / moves.length;
  const held = moves.filter((move) => move === 0).length / moves.length;
  return `A voice moves ${mean.toFixed(1)} steps on average from chord to chord, ${Math.max(...moves)} at most, and stays put ${Math.round(held * 100)}% of the time.`;
}

export function markColumn(place) {
  $("curves").querySelectorAll(".column").forEach((column, i) => column.classList.toggle("playing", i === place));
}

// --- one chord's measures ---

export function showMeasures(chord, before, weights) {
  $("consonance-now").textContent = chord.consonance.toFixed(3);
  showRoughness(chord);
  showVector(chord, before, weights);
}

function showRoughness({ roughness }) {
  const widest = Math.max(roughness.equal, roughness.just);
  for (const tuning of ["equal", "just"]) {
    $(`rough-${tuning}`).style.width = `${(100 * roughness[tuning]) / widest}%`;
    $(`rough-${tuning}-value`).textContent = roughness[tuning].toFixed(2);
  }
  const change = Math.round(1000 * (roughness.just / roughness.equal - 1)) / 10;
  $("rough-change").textContent = change === 0 ? "The two tunings beat equally."
    : `Adaptive JI beats ${Math.abs(change).toFixed(1)}% ${change < 0 ? "less" : "more"}.`;
}

// One circle per TIV coefficient, its radius the coefficient's weight, all to one scale. Small marks on the rim are
// the chord's notes, going clockwise from C at the top, k times round for one octave. The dot is their average, so
// it is near the rim when the notes fall together; the ring is the chord before. Pressing a circle shows it large.
let enlarged = null;        // the number of the coefficient shown large

function showVector(chord, before, weights) {
  const scale = 38 / Math.max(...weights);
  const at = ([real, imaginary]) => ({ cx: 42 - imaginary * scale, cy: 42 - real * scale });
  $("vector").replaceChildren(...weights.map((weight, i) => {
    const k = i + 1;
    const circle = draw("svg", { viewBox: "0 0 84 104", role: "button", tabindex: 0, "aria-pressed": enlarged === k, "aria-label": `Coefficient ${k}` },
      `Coefficient ${k}: the notes are ${together(chord, k)}% together`);
    circle.append(draw("circle", { class: "back", cx: 42, cy: 42, r: 41 }), ...divisions(42, 42, weight * scale),
      draw("circle", { class: "rim", cx: 42, cy: 42, r: weight * scale }));
    for (const { angle } of notesRound(chord, k)) circle.append(draw("circle", { class: "note", ...onCircle(42, 42, weight * scale, angle), r: 2 }));
    if (before) {
      const from = at(before.vector[i]), to = at(chord.vector[i]);
      circle.append(draw("line", { class: "gap", x1: from.cx, y1: from.cy, x2: to.cx, y2: to.cy }), draw("circle", { class: "before", ...from, r: 4 }));
    }
    circle.append(draw("circle", { class: "now-dot", ...at(chord.vector[i]), r: 4 }), drawText(42, 100, k, { "text-anchor": "middle" }));
    const press = () => {
      enlarged = enlarged === k ? null : k;
      showVector(chord, before, weights);
    };
    circle.addEventListener("click", press);
    circle.addEventListener("keydown", (event) => { if (event.key === "Enter") press(); });
    return circle;
  }));
  showEnlarged(chord);
  const apart = before && Math.hypot(...chord.vector.flatMap(([a, b], i) => [a - before.vector[i][0], b - before.vector[i][1]]));
  $("distance-now").textContent = before ? apart.toFixed(3) : "–";
  $("before-key").hidden = !before;
}

const STEPS = 31;
const onCircle = (x, y, radius, angle) => ({ cx: x + radius * Math.sin(angle), cy: y - radius * Math.cos(angle) });

// A faint grid: a spoke for each of the 31 steps, and rings at 25, 50 and 75% of the way out.
function divisions(x, y, radius) {
  const spokes = Array.from({ length: STEPS }, (_, i) => {
    const end = onCircle(x, y, radius, (2 * Math.PI * i) / STEPS);
    return `M${x} ${y}L${end.cx.toFixed(2)} ${end.cy.toFixed(2)}`;
  });
  return [draw("path", { class: "division", d: spokes.join("") }),
    ...[0.25, 0.5, 0.75].map((share) => draw("circle", { class: "division", cx: x, cy: y, r: share * radius }))];
}

// Where the chord's notes fall when the octave goes k times round the circle: {name, angle}, clockwise from the top.
function notesRound(chord, k) {
  const byClass = new Map(chord.notes.map((note) => [note.step % STEPS, note.name.replace(/\d+$/, "")]));
  return [...byClass].map(([pitchClass, name]) => ({ name, angle: (2 * Math.PI * ((k * pitchClass) % STEPS)) / STEPS }));
}

// How far their average is from the centre, in percent of the way to the rim.
function together(chord, k) {
  const notes = notesRound(chord, k);
  const sum = (part) => notes.reduce((total, { angle }) => total + part(angle), 0) / notes.length;
  return Math.round(100 * Math.hypot(sum(Math.sin), sum(Math.cos)));
}

// One coefficient large, with the 31 places a note can fall.
function showEnlarged(chord) {
  $("enlarged").hidden = enlarged === null;
  if (enlarged === null) return;
  const X = 140, Y = 118, R = 88, notes = notesRound(chord, enlarged);
  const picture = draw("svg", { viewBox: "0 0 280 236", role: "img", "aria-label": `Coefficient ${enlarged}` });
  picture.append(...divisions(X, Y, R), draw("circle", { class: "rim", cx: X, cy: Y, r: R }));
  const average = { cx: 0, cy: 0 };
  for (const { angle } of notes) {
    const place = onCircle(X, Y, R, angle);
    average.cx += place.cx / notes.length;
    average.cy += place.cy / notes.length;
  }
  for (const { name, angle } of notes) {
    const place = onCircle(X, Y, R, angle), label = onCircle(X, Y, R + 18, angle);
    picture.append(draw("line", { class: "gap", x1: average.cx, y1: average.cy, x2: place.cx, y2: place.cy }),
      draw("circle", { class: "note", ...place, r: 4 }), drawText(label.cx, label.cy + 4, name, { "text-anchor": "middle" }));
  }
  picture.append(draw("circle", { class: "now-dot", ...average, r: 6 }));
  $("enlarged-picture").replaceChildren(picture);
  $("enlarged-text").textContent = `Coefficient ${enlarged}: one octave goes ${enlarged === 1 ? "once" : `${enlarged} times`} round. The notes are ${together(chord, enlarged)}% together.`;
}
