// Runs the Python program inside the browser, off the page's own thread so that nothing stutters. Used only on
// the web site (see site.py); the downloaded program answers through server.py instead.

import { loadPyodide } from "https://cdn.jsdelivr.net/pyodide/v314.0.8/full/pyodide.mjs";

const started = start();

async function start() {
  const python = await loadPyodide();
  await python.loadPackage("numpy", { messageCallback: () => {} });
  const reply = await fetch("xen_tiv.zip");
  if (!reply.ok) throw new Error("The program's files could not be loaded.");
  python.unpackArchive(await reply.arrayBuffer(), "zip");
  return python.pyimport("xen_tiv.browser");
}

// Each message is {id, kind, address, query}; the answer carries the same id.
addEventListener("message", async ({ data: { id, kind, address, query } }) => {
  try {
    const program = await started;
    const json = JSON.stringify(query);
    if (kind === "file") {
      const made = program.file(address, json);
      const [body, name, type] = made.toJs();
      made.destroy();
      postMessage({ id, body, name, type });
    } else {
      postMessage({ id, answer: program.answer(address, json) });
    }
  } catch (problem) {
    postMessage({ id, problem: String(problem.message ?? problem).trim().split("\n").at(-1) });
  }
});
