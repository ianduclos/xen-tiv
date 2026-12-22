// The Settings tab: the page's own sound, where OSC goes and comes from, and the list of messages, which the
// server gives (xen_tiv/osc_spec.py).

import { inBrowser } from "./python.js";
import { $, ask, attempt } from "./server.js";

const FIELDS = ["send_host", "send_port", "hear_port", "root"];     // text and numbers; `on` and `hear_network` are ticks

export async function setUpSettings({ player, element }) {
  setUpPlayback(player);
  if (inBrowser) {
    $("osc-settings").hidden = true;
    $("osc-elsewhere").hidden = false;
    return;
  }
  const osc = await ask("/api/osc", {});
  if (!osc.settings) {
    $("osc-settings").replaceChildren(element("p", "OSC is not available in this session."));
    return;
  }
  show(osc, element);
  $("osc-form").addEventListener("submit", (event) => {
    event.preventDefault();
    attempt(async () => show(await send(chosen()), element, true));
  });
  $("osc-test").addEventListener("click", () => attempt(async () => {
    await fetch("/api/osc/test");
    noteOsc("sent", `${$("osc-root").value}/voice 1 440 1`);
  }));
}

function setUpPlayback(player) {
  const setPlayback = (on) => {
    player.setPlayback(on);
    $("playback").checked = on;
    $("muted").hidden = on;
    localStorage.setItem("playback", on);
  };
  $("playback").addEventListener("change", (event) => setPlayback(event.target.checked));
  setPlayback(localStorage.getItem("playback") !== "false");
}

function chosen() {
  const settings = { on: $("osc-on").checked, hear_network: $("osc-hear_network").checked };
  for (const name of FIELDS) {
    const field = $(`osc-${name}`);
    settings[name] = field.type === "number" ? Number(field.value) : field.value.trim();
  }
  return settings;
}

async function send(settings) {
  const reply = await fetch("/api/osc", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(settings) });
  const answer = await reply.json();
  if (!reply.ok) throw new Error(answer.error);
  return answer;
}

function show({ settings, problem, sent, heard }, element, saved = false) {
  $("osc-on").checked = settings.on;
  $("osc-hear_network").checked = settings.hear_network;
  for (const name of FIELDS) $(`osc-${name}`).value = settings[name];
  $("osc-state").textContent = problem || (saved ? "Saved, and in use now." : "");
  $("osc-test").disabled = !settings.on;

  // The words and ports in the examples are the ones in use.
  for (const place of document.querySelectorAll("[data-osc]")) {
    place.textContent = place.dataset.osc.replaceAll("ROOTWORDS", settings.root.slice(1).replaceAll("/", "] - [route "))
      .replaceAll("ROOT", settings.root).replaceAll("SEND_PORT", settings.send_port)
      .replaceAll("HEAR_PORT", settings.hear_port);
  }
  const row = (message, values) => {
    const line = element("tr", "");
    const address = element("td", "");
    address.append(element("code", `${settings.root}/${message.name}`), ...(message.example ? [element("code", ` ${message.example}`, "example")] : []));
    const meaning = element("td", message.meaning);
    if (values) meaning.append(element("span", values, "small values"));
    line.append(address, meaning);
    return line;
  };
  $("osc-sent").replaceChildren(...sent.map((message) => row(message, message.values)));
  let group = "";
  $("osc-heard").replaceChildren(...heard.flatMap((message) => {
    const heading = message.group === group ? [] : [element("tr", "", "group")];
    if (heading.length) heading[0].append(Object.assign(element("th", message.group), { colSpan: 2 }));
    group = message.group;
    return [...heading, row(message, message.values)];
  }));
}

// Shows the last message sent or heard, so that it is plain at once whether anything gets through.
export function noteOsc(way, text) {
  $(`osc-last-${way}`).textContent = text;
}
