// Who does the maths. The downloaded program: its server, asked over HTTP. The web site: the same Python, running
// in this browser (python_worker.js). The rest of the page does not know which.

export const inBrowser = document.documentElement.dataset.python === "browser";

const waiting = new Map();      // request number -> the functions that settle it
let worker, count = 0;

function askWorker(kind, address, query) {
  if (!worker) {
    worker = new Worker("python_worker.js", { type: "module" });
    worker.addEventListener("message", ({ data }) => {
      const { resolve, reject } = waiting.get(data.id);
      waiting.delete(data.id);
      if (data.problem) reject(new Error(data.problem));
      else resolve(data);
    });
    worker.addEventListener("error", () => {
      for (const { reject } of waiting.values()) reject(new Error("Python could not be started in this browser. Is there an internet connection?"));
      waiting.clear();
    });
  }
  count += 1;
  const text = Object.fromEntries(new URLSearchParams(query));      // as the server would get them: all text
  return new Promise((resolve, reject) => {
    waiting.set(count, { resolve, reject });
    worker.postMessage({ id: count, kind, address, query: text });
  });
}

// The JSON answer to a request. Throws what the program says is wrong.
export async function answerTo(address, query) {
  const answer = inBrowser ? JSON.parse((await askWorker("answer", address, query)).answer)
    : await (await fetch(`${address}?${new URLSearchParams(query)}`)).json();
  if (answer.error) throw new Error(answer.error);
  return answer;
}

// An export made in the browser: {blob, name}.
export async function fileFrom(address, query) {
  const { body, name, type } = await askWorker("file", address, query);
  return { blob: new Blob([body], { type }), name };
}

export function saveAs(blob, name) {
  const link = Object.assign(document.createElement("a"), { href: URL.createObjectURL(blob), download: name });
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 10000);
}
