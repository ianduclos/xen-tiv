// A slider with two handles, for choosing a range. It is two ordinary sliders on one track, so the
// keyboard works: Tab to a handle, then the arrow keys.

const STEP = 0.01;
const HANDLE = 20;      // a handle's width in pixels, as in page.css

// names: what the low and the high value mean. onChange is called with [low, high] as they move. The answer has
// set(span, range), which moves the slider without calling onChange, and choose(range), which calls it.
export function twoHandles(box, { span, start, names, onChange }) {
  let min, max;
  box.innerHTML = `
    <div class="two-handles"><div class="track"></div><div class="inside"></div><input type="range"><input type="range"></div>
    <div class="two-values"><span></span><span></span></div>`;
  const inside = box.querySelector(".inside");
  const inputs = box.querySelectorAll("input");
  const texts = box.querySelectorAll(".two-values span");

  inputs.forEach((input, i) => {
    input.setAttribute("aria-label", names[i]);
    input.addEventListener("input", () => {
      const low = Number(inputs[0].value), high = Number(inputs[1].value);
      if (low > high) input.value = i === 0 ? high : low;     // the handles meet but do not cross
      show();
      onChange(values());
    });
  });

  const values = () => [...inputs].map((input) => Number(Number(input.value).toFixed(2)));

  function show() {
    const [low, high] = values();
    const share = (v) => (v - min) / (max - min);
    const middleOfHandle = (s) => `calc(${s * 100}% + ${HANDLE * (0.5 - s)}px)`;     // handles stay within the track's ends
    inside.style.left = middleOfHandle(share(low));
    inside.style.right = middleOfHandle(1 - share(high));
    texts.forEach((text, i) => { text.textContent = `${names[i]}: ${[low, high][i].toFixed(2)}`; });
    inputs[0].style.zIndex = low > (min + max) / 2 ? 2 : 1;   // where the handles meet, the one with room to move is on top
    inputs[1].style.zIndex = 1;
  }

  function set(newSpan, range) {
    min = Math.floor(newSpan[0] / STEP) * STEP;
    max = Math.ceil(newSpan[1] / STEP) * STEP;
    inputs.forEach((input, i) => {
      Object.assign(input, { min, max, step: STEP });
      input.value = range[i];
    });
    show();
  }

  set(span, start);
  // Moves the handles as if by hand.
  function choose(range) {
    inputs.forEach((input, i) => { input.value = range[i]; });
    show();
    onChange(values());
  }

  return { set, choose };
}
