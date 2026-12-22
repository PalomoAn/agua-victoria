// GoatCounter events, once per page load; GoatCounter itself merges reloads in the same visit.
// Only these fixed names are ever sent, never the colonia or anything typed.
const visitas = (() => {
  const NAMES = { colonia: 'eligio-colonia', tinaco: 'uso-tinaco' }, done = new Set();
  const send = (path) => {
    // Its script reads localStorage, which throws when the browser blocks it. Counting must never break the page.
    try { window.goatcounter.count({ path, title: path, referrer: '', event: true }); } catch { /* not counted */ }
  };
  return {
    once(what) {
      const path = NAMES[what];
      if (!path || done.has(path)) return;
      done.add(path);
      if (window.goatcounter?.count) send(path);
      else document.querySelector('script[data-goatcounter]')?.addEventListener('load', () => send(path), { once: true });
    },
  };
})();
