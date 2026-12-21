// Loads the data files and redraws the page. Every chart in app.js registers itself with dash.draw(name, fn).
const FILES = ["meta.json", "calendar.csv", "dam_monthly.csv", "supply.csv", "aqueduct_vs_dam.csv",
  "second_line.csv", "history.csv", "equity.csv", "forecast.csv", "map_areas.json", "colonia_months.csv"];
const store = {}, calcs = {}, draws = {}, listeners = [];

const dash = {
  data(id) {
    if (!calcs[id]) return store[id] ?? { status: "loading", data: [] };
    const inputs = calcs[id].inputs.map(dash.data);
    const waiting = inputs.find((d) => d.status !== "ok");
    return waiting ? { status: waiting.status, data: null } : { status: "ok", data: calcs[id].fn(...inputs.map((d) => d.data)) };
  },
  calc(id, def) { calcs[id] = def; },
  draw(name, fn) {
    if (fn) { draws[name] = fn; return; }
    if (!draws[name]) return;
    for (const el of document.querySelectorAll(`[data-draw="${name}"]`)) draws[name](el);
  },
  onData(fn) { listeners.push(fn); },
};
const redraw = () => { listeners.forEach((f) => f()); Object.keys(draws).forEach((n) => dash.draw(n)); };

addEventListener("DOMContentLoaded", async () => {
  await Promise.all(FILES.map(async (file) => {
    const id = file.split(".")[0];
    try {
      const r = await fetch(`data/${file}`, { cache: "no-cache" });
      if (!r.ok) throw new Error(r.status);
      store[id] = { status: "ok", data: file.endsWith(".json") ? await r.json() : d3.csvParse(await r.text()) };
    } catch (e) {
      console.error(file, e);
      store[id] = { status: "error", data: [] };
    }
  }));
  await document.fonts.ready;
  redraw();
  let width = innerWidth, timer;
  addEventListener("resize", () => {
    if (innerWidth === width) return; // phones fire this when the address bar hides
    width = innerWidth;
    clearTimeout(timer);
    timer = setTimeout(redraw, 150);
  });
});
