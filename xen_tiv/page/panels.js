// The parts of the page that open and close: the keyboard, the measures at the side, and the help.

import { $ } from "./server.js";

// Every button with data-folds opens and closes the element it names. The choice is kept between visits.
export function setUpFolds() {
  for (const button of document.querySelectorAll("[data-folds]")) {
    const id = button.dataset.folds;
    const setOpen = (open) => {
      $(id).hidden = !open;
      button.setAttribute("aria-expanded", open);
    };
    button.addEventListener("click", () => {
      const open = $(id).hidden;
      setOpen(open);
      localStorage.setItem(`open ${id}`, open);
    });
    const kept = localStorage.getItem(`open ${id}`);
    setOpen(kept === null ? window.innerWidth > Number(button.dataset.from ?? 0) : kept === "true");
  }
}

// The help floats over the page and can stay open while working. page.css shows the part for the tab in use.
export function setUpHelp() {
  const setOpen = (open) => {
    $("help").hidden = !open;
    $("help-open").setAttribute("aria-expanded", open);
  };
  $("help-open").addEventListener("click", () => setOpen($("help").hidden));
  $("help-close").addEventListener("click", () => setOpen(false));
  document.addEventListener("keydown", (event) => { if (event.key === "Escape") setOpen(false); });
}
