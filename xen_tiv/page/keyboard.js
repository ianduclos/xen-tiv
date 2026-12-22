// The keyboard: a row of keys that keep their place while the mode moves under them. Each key takes the nearest
// note of the chord's mode, so the range stays put and the mode is what changes. It can be folded away.
// Played with the mouse or a finger, sliding from key to key, or with the letters A S D F G H J K.

import { $ } from "./server.js";

const LETTERS = ["A", "S", "D", "F", "G", "H", "J", "K", "L", ";"];
const CODES = ["KeyA", "KeyS", "KeyD", "KeyF", "KeyG", "KeyH", "KeyJ", "KeyK", "KeyL", "Semicolon"];

export function setUpKeyboard({ player, element, stepsPerOctave }) {
  let keys = [];             // {step, name, hz}, as the server gives them
  const ringing = new Map();    // key number -> the key held down, from player.press

  function press(i) {
    if (!keys[i] || ringing.has(i)) return;
    ringing.set(i, player.press(i + 1, keys[i].hz));
    $("keys").children[i].classList.add("ringing");
  }

  function release(i) {
    ringing.get(i)?.release();
    ringing.delete(i);
    $("keys").children[i]?.classList.remove("ringing");
  }

  // Shows the mode of `chord`. A key held down goes to its new pitch, if the instrument can.
  function show(chord) {
    keys = chord.keys;
    const row = $("keys");
    while (row.children.length > keys.length) {
      release(row.children.length - 1);
      row.lastChild.remove();
    }
    while (row.children.length < keys.length) row.append(makeKey(row.children.length));
    const inChord = new Set(chord.notes.map((note) => note.step % stepsPerOctave));
    keys.forEach((key, i) => {
      row.children[i].firstChild.textContent = key.name;
      row.children[i].classList.toggle("in-chord", inChord.has(key.step % stepsPerOctave));
    });
    for (const [i, held] of ringing) held.change(keys[i].hz);
    $("keys-mode").textContent = chord.chosen_mode
      ? `The mode you chose, ${chord.chosen_mode}, stays the same for every chord.`
      : "No mode chosen: the keys adapt to each chord, taking the most consonant mode that contains it.";
    $("last-letter").textContent = LETTERS[Math.min(keys.length, LETTERS.length) - 1];
    $("keys-hint").hidden = keys.length === 0;
    $("no-keys").hidden = keys.length > 0;
  }

  function makeKey(i) {
    const key = element("button", "");
    key.type = "button";
    key.append(element("span", ""), element("span", LETTERS[i] ?? "", "small"));
    return key;
  }

  // Each finger, or the mouse, sounds the key it is on; sliding to another key passes the sound on.
  const fingers = new Map();    // pointer id -> key number, or null between keys
  const keyAt = (event) => {
    const found = document.elementFromPoint(event.clientX, event.clientY)?.closest("#keys button");
    return found ? [...$("keys").children].indexOf(found) : null;
  };

  function moveTo(finger, i) {
    const before = fingers.get(finger);
    if (before === i) return;
    if (before !== null && before !== undefined) release(before);
    fingers.set(finger, i);
    if (i !== null) press(i);
  }

  $("keys").addEventListener("pointerdown", (event) => {
    event.target.releasePointerCapture?.(event.pointerId);      // a finger would otherwise stay with its first key
    moveTo(event.pointerId, keyAt(event));
  });
  document.addEventListener("pointermove", (event) => {
    if (!fingers.has(event.pointerId)) return;
    for (const passed of event.getCoalescedEvents?.() ?? []) moveTo(event.pointerId, keyAt(passed));
    moveTo(event.pointerId, keyAt(event));
  });
  for (const end of ["pointerup", "pointercancel"]) document.addEventListener(end, (event) => {
    moveTo(event.pointerId, null);
    fingers.delete(event.pointerId);
  });

  const typing = (event) => event.target.matches("select, input[type=number]");
  const onScreen = () => $("keys").offsetParent !== null;

  document.addEventListener("keydown", (event) => {
    if (event.repeat || event.metaKey || event.ctrlKey || event.altKey || typing(event) || !onScreen()) return;
    press(CODES.indexOf(event.code));
  });
  document.addEventListener("keyup", (event) => release(CODES.indexOf(event.code)));
  window.addEventListener("blur", () => [...ringing.keys()].forEach(release));

  return { show, press, release };
}
