// Asking the program, and saying so when something goes wrong.

import { answerTo } from "./python.js";

export const $ = (id) => document.getElementById(id);

export const ask = (address, parameters) => answerTo(address, parameters);

// Only the newest request of each kind may change the page: for an older, slower one the answer is null.
const newest = {};
export async function askNewest(kind, address, parameters) {
  const turn = (newest[kind] = (newest[kind] ?? 0) + 1);
  const answer = await ask(address, parameters);
  return turn === newest[kind] ? answer : null;
}

export function showProblem(text) {
  $("problem").textContent = text;
  $("problem").hidden = !text;
}

// Runs an action started by a control, and shows what went wrong if it fails.
export async function attempt(action) {
  try {
    showProblem("");
    await action();
  } catch (error) {
    const noAnswer = error instanceof TypeError && /fetch|network|load failed/i.test(error.message);
    showProblem(noAnswer ? "No answer from the server: is xen-tiv still running?" : error.message);
    if (error instanceof TypeError && !noAnswer) console.error(error);
  }
}
