// A number field that can also be dragged: up for more, down for less. Clicking still lets you type.

const PIXELS_PER_STEP = 6;

export function dragNumber(input) {
  const step = Number(input.step) || 1, min = Number(input.min), max = Number(input.max);
  const decimals = (input.step.split(".")[1] ?? "").length;
  let from = null;          // where the drag began: {y, value, moved}

  input.addEventListener("pointerdown", (event) => { from = { y: event.clientY, value: Number(input.value), moved: false }; });
  input.addEventListener("pointermove", (event) => {
    if (!from) return;
    const steps = Math.round((from.y - event.clientY) / PIXELS_PER_STEP);
    if (!steps && !from.moved) return;
    if (!from.moved) input.setPointerCapture(event.pointerId);
    from.moved = true;
    input.blur();
    input.value = Math.min(max, Math.max(min, from.value + steps * step)).toFixed(decimals);
  });
  for (const end of ["pointerup", "pointercancel"]) input.addEventListener(end, () => {
    if (from?.moved) input.dispatchEvent(new Event("change"));
    from = null;
  });
}
