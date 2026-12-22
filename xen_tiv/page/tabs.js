// The tabs. The one chosen is kept in the address (#steps), so a reload opens the same one.

// onChange is called when another tab is opened.
export function setUpTabs(box, onChange) {
  const tabs = [...box.querySelectorAll("[role=tab]")];
  const nameOf = (tab) => tab.id.replace("tab-", "");

  function choose(chosen) {
    const before = document.body.dataset.tab;
    for (const tab of tabs) {
      tab.setAttribute("aria-selected", tab === chosen);
      tab.tabIndex = tab === chosen ? 0 : -1;
      document.getElementById(tab.getAttribute("aria-controls")).hidden = tab !== chosen;
    }
    document.body.dataset.tab = nameOf(chosen);       // page.css hides the shared controls a tab does not use
    history.replaceState(null, "", `#${nameOf(chosen)}`);
    if (before && before !== nameOf(chosen)) onChange();
  }

  const fromAddress = () => tabs.find((tab) => `#${nameOf(tab)}` === location.hash) ?? tabs[0];

  tabs.forEach((tab, i) => {
    tab.addEventListener("click", () => choose(tab));
    tab.addEventListener("keydown", (event) => {
      const move = { ArrowRight: 1, ArrowLeft: -1 }[event.key];
      if (!move) return;
      const next = tabs[(i + move + tabs.length) % tabs.length];
      choose(next);
      next.focus();
    });
  });
  window.addEventListener("hashchange", () => choose(fromAddress()));
  choose(fromAddress());
}
