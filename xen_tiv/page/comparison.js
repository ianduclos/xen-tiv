// The 12-tone comparison on the About tab, worked out by the server when the page opens.

import { draw, drawText } from "./charts.js";
import { $, ask } from "./server.js";

export async function showComparison(tableRow) {
  const c = await ask("/api/comparison", {});
  const text = (value) => value.toFixed(3).replace("-", "−");
  $("weights").replaceChildren(...c.weights.map((w) => tableRow([w.k, text(w.derived), text(w.published)])));
  $("intervals").replaceChildren(...c.intervals.map((i) => tableRow([i.name, text(i.derived), text(i.published), text(i.rating)])));
  showChart(c.intervals);
  $("correlations").textContent = `Weights: the two sets correlate ${text(c.weights_correlation)}. `
    + "Intervals: the consonance the weights give two notes, beside listeners’ ratings (Huron 1994). "
    + `The derived weights correlate ${text(c.ratings_correlation.derived)} with the ratings; `
    + `the published ones, which were fitted to them, ${text(c.ratings_correlation.published)}.`;
}

// --- the chart: the six intervals as the three sets see them ---

const TALL = 244, FOOT = 42, EDGE = 24;     // pixels; as wide as the page gives it
const MOST = 1.8;                           // the scale runs this far above and below the average
const BAR = 0.5;                            // a bar's width, as a share of its column

// The ratings have a scale of their own, so each set is shown by how far each interval lies from that set's average,
// counted in its standard deviations. This changes no correlation.
function standardised(values) {
  const mean = values.reduce((sum, v) => sum + v, 0) / values.length;
  const spread = Math.sqrt(values.reduce((sum, v) => sum + (v - mean) ** 2, 0) / values.length);
  return values.map((v) => (v - mean) / spread);
}

// The chart is drawn again whenever its place changes width, so its text keeps its size.
function showChart(intervals) {
  const place = $("comparison-chart");
  new ResizeObserver(() => {
    if (place.clientWidth) place.replaceChildren(drawChart(intervals, place.clientWidth));
  }).observe(place);
}

// The listeners' ratings are bars from the average; the two sets of weights are lines over them.
function drawChart(intervals, width) {
  const [derived, published, rating] = ["derived", "published", "rating"].map((set) => standardised(intervals.map((i) => i[set])));
  const bottom = TALL - FOOT, column = width / intervals.length;
  const x = (i) => (i + 0.5) * column;
  const y = (v) => EDGE + ((MOST - v) / (2 * MOST)) * (bottom - 2 * EDGE);
  const line = (values, kind) => draw("polyline", { class: kind, points: values.map((v, i) => `${x(i)},${y(v)}`).join(" ") });

  const chart = draw("svg", { width, height: TALL, role: "img",
    "aria-label": "The consonance of the six intervals by the derived weights, the published weights and listeners' ratings. They differ most at the tritone." });
  chart.append(drawText(0, 13, "↑ more consonant"), drawText(0, bottom - 2, "↓ less consonant"));
  intervals.forEach(({ name }, i) => {
    const wide = Math.min(56, column * BAR);
    chart.append(draw("rect", { class: "rating", x: x(i) - wide / 2, y: Math.min(y(0), y(rating[i])), width: wide,
      height: Math.abs(y(rating[i]) - y(0)), rx: 3 }), drawText(x(i), TALL - 6, name, { "text-anchor": "middle" }));
  });
  chart.append(draw("line", { class: "average", x1: 0, x2: width, y1: y(0), y2: y(0) }),
    line(published, "published"), line(derived, "derived"));
  intervals.forEach((_, i) => chart.append(draw("circle", { class: "published", cx: x(i), cy: y(published[i]), r: 5 }),
    draw("circle", { class: "derived", cx: x(i), cy: y(derived[i]), r: 5 })));
  return chart;
}
