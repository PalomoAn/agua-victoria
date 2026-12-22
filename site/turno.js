// "¿Cuándo me toca el agua?": the colonia search and its answer. Loads data/turns.json on its own, before the charts.
// Times are minutes counted from 1970 on Ciudad Victoria's wall clock, never the visitor's.
const turno = (() => {
  const DAY = 1440, SITE = 'https://tandeo.comapavictoria.gob.mx/', KEY = 'colonia';
  const DIAS = ['domingo', 'lunes', 'martes', 'miércoles', 'jueves', 'viernes', 'sábado'];
  const MESES = ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre'];
  const MSG = {
    no_list: 'COMAPA todavía no publica ese día.',
    first: 'Del día 1 no tenemos datos: el sitio de COMAPA no deja consultarlo.',
    unread: 'No tenemos el horario de ese día. Revísalo en COMAPA.',
  };
  const $ = (id) => document.getElementById(id);
  let data = null, sel = null, checked = null; // checked: the last good check, { t, hour: is the time known }

  // ---- Dates
  const clock = new Intl.DateTimeFormat('en-US', { timeZone: 'America/Monterrey', hourCycle: 'h23',
    year: 'numeric', month: 'numeric', day: 'numeric', hour: 'numeric', minute: 'numeric' });
  const local = (date) => {
    const p = Object.fromEntries(clock.formatToParts(date).map((x) => [x.type, +x.value]));
    return Date.UTC(p.year, p.month - 1, p.day, p.hour, p.minute) / 6e4;
  };
  const dayOf = (t) => Math.floor(t / DAY), utc = (day) => new Date(day * DAY * 6e4);
  const dayNum = (iso) => Date.parse(iso) / 864e5;
  const cap = (s) => s[0].toUpperCase() + s.slice(1);
  const full = (day) => `${DIAS[utc(day).getUTCDay()]} ${utc(day).getUTCDate()} de ${MESES[utc(day).getUTCMonth()]}`;
  // "martes 22", with the month only when it isn't this one
  const short = (day, today) => utc(day).getUTCMonth() === utc(today).getUTCMonth() ? full(day).split(' de ')[0] : full(day);
  const near = (day, today) => ({ 0: 'hoy, ', 1: 'mañana, ' })[day - today] ?? '';
  const hour = (t) => `${Math.floor((t % DAY) / 60)}:${String(t % 60).padStart(2, '0')}`;
  const at = (t) => (hour(t).startsWith('1:') ? 'la ' : 'las ') + hour(t);

  const ampm = (t) => `${Math.floor((t % DAY) / 60) % 12 || 12}:${String(t % 60).padStart(2, '0')} ${t % DAY < 720 ? 'a' : 'p'}. m.`;
  const old = (now) => !checked || now - checked.t > 2 * DAY;

  // ---- What comes next for a colonia
  function timeline(c, now) {
    const today = dayOf(now), days = data.days.map(([iso, why]) => [dayNum(iso), why]);
    const status = new Map(days), listed = new Set(), broken = new Set((c.unread ?? []).map((i) => days[i][0]));
    const spans = [];
    for (const [a, b, on] of c.turns) for (const i of on) {
      const day = days[i][0];
      listed.add(day);
      spans.push([day * DAY + a, day * DAY + b]);
    }
    const why = (day) => {
      if (broken.has(day)) return 'unread';
      const s = status.get(day) ?? (utc(day).getUTCDate() === 1 ? 'first' : 'unread');
      if (s === 'ok' || (s === 'partial' && listed.has(day))) return null;
      if (s === 'first') return s;
      return s === 'unread' || old(now) ? 'unread' : 'no_list'; // an old check can't say what COMAPA publishes today
    };
    // Shifts that touch are one turn: 22:00-24:00 and 0:00-8:00
    const turns = [];
    for (const [a, b] of spans.sort((p, q) => p[0] - q[0])) {
      const last = turns[turns.length - 1];
      if (last && a <= last.b) last.b = Math.max(last.b, b); else turns.push({ a, b });
    }
    const items = turns.filter((t) => t.b > now);
    // "open": it runs into a day we know nothing about, so it may not end at midnight
    items.forEach((t) => { t.open = t.b % DAY === 0 && !!why(t.b / DAY); });
    const end = Math.max(today, ...status.keys()) + 2;
    for (let day = today; day <= end; day++) if (why(day)) items.push({ a: day * DAY, day, missing: why(day) });
    items.sort((p, q) => p.a - q.a || (p.missing ? -1 : 1));
    return items;
  }

  function range(t, today) {
    const from = dayOf(t.a), end = dayOf(t.b - 1), midnight = t.b % DAY === 0;
    if (midnight) return `de ${hour(t.a)} a la medianoche${end === from ? '' : ` del ${short(end, today)}`}${t.open ? ', por lo menos' : ''}`;
    return `de ${hour(t.a)} a ${hour(t.b)}${end === from ? '' : ` del ${short(end, today)}`}`;
  }
  function headline(item, now) {
    const today = dayOf(now);
    if (item.missing) {
      const gap = item.day - today, day = near(item.day, today) + full(item.day);
      const lead = gap === 0 ? `${cap(day)}.` : gap === 1 ? `Hoy no hay más agua programada. ${cap(day)}.`
        : `No hay agua programada antes del ${full(item.day)}.`;
      return { lead, why: item.missing };
    }
    if (item.a <= now) {
      const end = dayOf(item.b - 1), day = end === today ? '' : `${near(end, today) || 'el '}${short(end, today)}, `;
      const until = item.b % DAY === 0 ? `${day ? `${day}a ` : ''}la medianoche` : day ? `${day}a ${at(item.b)}` : at(item.b);
      return { text: `Hay agua programada ahora, hasta ${until}${item.open ? ', por lo menos' : ''}.` };
    }
    const day = dayOf(item.a);
    return { text: `Te toca ${near(day, today) || 'el '}${short(day, today)}, ${range(item, today)}.` };
  }
  // The turns after the headline, with the days we can't answer for in between. Those don't count as turns.
  function following(items, n = 3) {
    const out = [];
    let left = n;
    for (let i = 1; i < items.length && left; i++) {
      out.push(items[i]);
      if (!items[i].missing) left--;
      else if (items[i].missing !== 'first' && !items.slice(i).some((x) => !x.missing)) break; // nothing known after this
    }
    return out;
  }

  // ---- Search and matching
  const plain = (t) => String(t).normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
  const squeeze = (t) => plain(t).replace(/[^a-z0-9]/g, '');
  const words = (t) => ` ${plain(t).replace(/[^a-z0-9]+/g, ' ').trim()}`;
  function search(text) {
    const parts = plain(text).split(/\s+/).map(squeeze).filter(Boolean), q = parts.join('');
    if (!q) return [];
    const rank = (c) => squeeze(c.name).startsWith(q) ? 0 : words(c.name).includes(words(text)) ? 1 : 2;
    return data.colonias.filter((c) => parts.every((p) => squeeze(c.name).includes(p))).map((c) => [rank(c), c])
      .sort(([r, a], [s, b]) => r - s || a.name.length - b.name.length || a.name.localeCompare(b.name, 'es') || a.sector.localeCompare(b.sector))
      .map(([, c]) => c);
  }
  function match({ raw, sector }) {
    const same = data.colonias.filter((c) => c.raw === raw);
    const exact = same.filter((c) => c.sector === sector);
    return exact.length ? exact : same;
  }
  const saved = {
    get() { try { const v = JSON.parse(localStorage.getItem(KEY)); return v && v.raw ? v : null; } catch { return null; } },
    set(c) { try { localStorage.setItem(KEY, JSON.stringify({ raw: c.raw, sector: c.sector })); } catch { /* private mode */ } },
  };
  const fromLink = () => {
    const p = new URLSearchParams(location.hash.slice(1));
    return p.get('colonia') ? { raw: p.get('colonia'), sector: p.get('sector') } : null;
  };

  // ---- Page
  const make = (tag, text, cls) => { const e = document.createElement(tag); e.textContent = text ?? ''; if (cls) e.className = cls; return e; };
  function message(why) {
    const s = make('span', MSG[why]);
    if (why === 'unread') s.replaceChildren(MSG[why].slice(0, -7), comapa('COMAPA'), '.');
    return s;
  }
  function nextDays(c, now) {
    const today = dayOf(now), turns = timeline(c, now).filter((x) => !x.missing).slice(0, 3);
    return turns.length ? turns.map((t) => { const d = Math.max(today, dayOf(t.a)); return near(d, today).slice(0, -2) || short(d, today); }).join(', ') : 'sin turnos publicados';
  }
  function results(list, note) {
    const now = local(new Date());
    let n = Math.min(8, list.length);
    while (n < list.length && list[n].raw === list[n - 1].raw) n++; // never split two with the same name
    $('cm-list').replaceChildren(...list.slice(0, n).map((c) => {
      const li = document.createElement('li'), b = make('button');
      b.type = 'button';
      b.append(make('b', c.name), make('span', `Sector ${c.sector_name}. Le toca: ${nextDays(c, now)}`));
      b.onclick = () => choose(c);
      li.append(b);
      return li;
    }));
    $('cm-note').textContent = note ?? (list.length > n ? `Hay ${list.length - n} más. Escribe más letras.` : '');
  }
  const comapa = (text) => Object.assign(make('a', text), { href: SITE, target: '_blank', rel: 'noopener' });
  let shown = '';
  function render() {
    const now = local(new Date()), since = checked && full(dayOf(checked.t)).split(' ').slice(1).join(' ');
    $('cm-checked').textContent = checked ? `Revisado por última vez: ${since}${checked.hour ? `, ${ampm(checked.t)}` : ''}` : '';
    if (!sel) return;
    const today = dayOf(now), items = timeline(sel, now), h = headline(items[0], now), rest = following(items), late = old(now);
    const state = JSON.stringify([late, sel.raw, sel.sector, h, rest, today]);
    if (state === shown) return; // so a screen reader doesn't repeat it every minute
    shown = state;
    $('cm-name').textContent = sel.name;
    $('cm-sector').textContent = `Sector ${sel.sector_name}`;
    if (h.text) $('cm-big').replaceChildren(h.text);
    else $('cm-big').replaceChildren(make('span', h.lead, 'lead'), ' ', message(h.why));
    $('cm-stale').hidden = !late;
    $('cm-stale').replaceChildren(checked ? `Ojo: no hemos podido revisar el horario desde el ${since}. Puede haber cambiado. ` : 'Ojo: no sabemos cuándo se revisó este horario. ',
      comapa('Revísalo en COMAPA'), '.');
    $('cm-next-h').hidden = !rest.length;
    $('cm-next').replaceChildren(...rest.map((x) => {
      const day = x.missing ? x.day : dayOf(x.a), li = document.createElement('li');
      li.append(make('b', cap(near(day, today) + short(day, today))), ' ', x.missing ? message(x.missing) : make('span', range(x, today)));
      if (x.missing) li.className = 'falta';
      return li;
    }));
  }
  function open(c) {
    sel = c;
    $('cm-find').hidden = true;
    $('cm-answer').hidden = false;
    render();
    document.dispatchEvent(new CustomEvent('colonia'));
  }
  function choose(c) {
    saved.set(c);
    history.replaceState(null, '', `#${new URLSearchParams({ colonia: c.raw, sector: c.sector })}`); // ready to share
    open(c);
    $('cm-answer').focus();
    visitas.once('colonia');
  }
  function ask(list, note) {
    $('cm-answer').hidden = true;
    $('cm-find').hidden = false;
    results(list, note);
  }
  function start(wanted) {
    if (!wanted) return;
    const found = match(wanted);
    if (found.length === 1) open(found[0]);
    else ask(found, found.length ? `Hay ${found.length} con ese nombre. Elige la tuya por su sector.` : 'No encontramos esa colonia. Búscala por su nombre.');
  }

  const typed = () => { const q = $('cm-q').value, list = search(q); results(list, q.trim() && !list.length ? 'No encontramos esa colonia. Prueba con menos letras.' : undefined); };
  const buttons = () => [...$('cm-list').querySelectorAll('button')];
  function wire() {
    $('cm-q').addEventListener('input', typed);
    $('cm-find').addEventListener('submit', (e) => {
      e.preventDefault();
      const b = buttons();
      if (b.length === 1) b[0].click(); else b[0]?.focus();
    });
    $('cm-find').addEventListener('keydown', (e) => {
      const step = { ArrowDown: 1, ArrowUp: -1 }[e.key], b = buttons();
      if (!step || !b.length) return;
      e.preventDefault();
      const i = b.indexOf(document.activeElement) + step;
      if (i < 0) $('cm-q').focus(); else b[Math.min(i, b.length - 1)].focus();
    });
    $('cm-change').addEventListener('click', () => { ask([]); $('cm-q').value = ''; $('cm-q').focus(); });
    addEventListener('hashchange', () => { if (fromLink()) start(fromLink()); }); // #fuentes and the like change nothing
    setInterval(render, 3e4);
    document.addEventListener('visibilitychange', render);
  }
  const json = async (file) => {
    const r = await fetch(`data/${file}`, { cache: 'no-cache' });
    if (!r.ok) throw new Error(`${file}: ${r.status}`);
    return r.json();
  };
  // Before the first good check there is only a date: count from its start and show no time.
  const lastCheck = () => json('last_check.json').then((c) => ({ t: local(new Date(c.checked_at)), hour: true }))
    .catch(() => json('meta.json').then((m) => ({ t: dayNum(m.updated) * DAY, hour: false })))
    .then((c) => Number.isFinite(c.t) ? c : null).catch(() => null);
  async function load() {
    try {
      [data, checked] = await Promise.all([json('turns.json'), lastCheck()]);
    } catch (e) {
      console.error('turns.json', e);
      $('cm-note').replaceChildren('No se pudo cargar el horario. ', comapa('Revísalo en COMAPA'), '.');
      return;
    }
    wire();
    render();
    start(fromLink() ?? saved.get());
    if (!sel && $('cm-q').value) typed(); // typed while it was loading
  }
  load();
  return { get current() { return sel; } };
})();
