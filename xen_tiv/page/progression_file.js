// Reading a progression saved as JSON (written by progression_file.py). Only what rebuilds the progression is read:
// the settings, and each chord's root and shape. The program works out the frequencies again, and checks the values.

const FORMAT = "xen-tiv progression";
const VERSION = 1;

// The settings as the server's parameters, the chords as a path, and what only the page needs.
export function readProgression(text) {
  let file;
  try {
    file = JSON.parse(text);
  } catch {
    throw new Error("This file is not JSON.");
  }
  if (file?.format !== FORMAT) throw new Error("This JSON file is not a xen-TIV progression.");
  if (file.version !== VERSION) throw new Error("This file was made by another version of xen-TIV.");
  try {
    const { settings, chords } = file;
    const [least, most] = settings.consonance.map(number), [near, far] = settings.distance.map(number);
    const tension = settings.tension.map(number);
    if (tension.length !== chords.length) throw new Error();
    return {
      settings: {
        size: number(settings.notes), scale: settings.mode ?? "", scale_root: number(settings.mode_root ?? 0),
        least, most, near, far, tuning: settings.tuning, bass: settings.bass ? 1 : 0,
        length: chords.length, seed: number(settings.seed), tension: tension.map((t) => t.toFixed(3)).join(","),
      },
      path: chords.map(({ root, shape }) => `${number(root)}:${shape.map(number).join("-")}`).join(","),
      tension,
      seconds: Math.min(20, Math.max(0.3, number(settings.seconds))),
      edited: Boolean(settings.edited),
    };
  } catch {
    throw new Error("Part of this progression is missing or damaged.");
  }
}

function number(value) {
  if (typeof value !== "number" || !Number.isFinite(value)) throw new Error();
  return value;
}
