"""Turn the scraped days in data/ into what the page reads: site/data/calendar.csv, meta.json,
colonia_months.csv and turns.json.

If there isn't enough of a month yet, the calendar already in site/data stays as it is.
turns.json is written every time.
"""
import calendar as cal
import csv
import json
import re
import statistics
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path

DATA, OUT = Path("data"), Path("site/data")
MIN_DAYS = 14  # good days needed before a month replaces the one on the page
COLUMNS = ["id", "name", "colonia_raw", "sector", "horario", "days_per_week", "hours_per_week", "slots", "calendar_read"]
SMALL = {"de", "del", "la", "las", "los", "el", "y", "a"}
SPAN = re.compile(r"\d\d:\d\d-\d\d:\d\d")


def hours(text):
    """'11:00-00:00' -> (11.0, 24.0)"""
    start, end = (int(t[:2]) + int(t[3:5]) / 60 for t in text.replace(" ", "").split("-"))
    return start, end if end > start else 24.0


def pretty(raw):
    """'EL MIRADOR, COLONIA' -> 'El Mirador, colonia'"""
    name, sep, kind = raw.title().rpartition(", ")
    words = (name if sep else raw.title()).split(" ")
    words = [w.lower() if i and w.lower() in SMALL and not words[i - 1].endswith(",") else w for i, w in enumerate(words)]
    return " ".join(words) + (sep + kind.lower() if sep else "")


def read_month(year, month, root=DATA):
    days = {}
    for p in sorted((root / f"{year}").glob(f"{year}-{month:02d}-*.csv")):
        with p.open(encoding="utf-8") as f:
            days[date.fromisoformat(p.stem).day] = list(csv.DictReader(f))
    return days


def readable(horario):
    """False for a schedule with a time missing, like '01:00-'. Nothing is guessed."""
    return all(SPAN.fullmatch(p.replace(" ", "")) for p in horario.split("/") if "-" in p)


def drop_unreadable(days):
    """Remove rows whose schedule can't be read. Returns how many went."""
    dropped = 0
    for d, rows in days.items():
        keep = [r for r in rows if readable(r["horario"])]
        dropped += len(rows) - len(keep)
        days[d] = keep
    return dropped


def good_days(days):
    """Days that aren't half loaded: COMAPA often publishes the last ones incomplete."""
    if not days:
        return []
    usual = statistics.median(len(r) for r in days.values())
    return sorted(d for d, r in days.items() if len(r) >= usual * 0.6)


def whole_weeks(good):
    """The first 28 days in a row, so every weekday counts the same. Otherwise a missing day skews the average."""
    for i in range(len(good) - 27):
        if good[i + 27] - good[i] == 27:
            return good[i:i + 28]
    return good


def split_colonias(days, good):
    """Colonias listed under more than one sector this month. Each sector gets its own row,
    even when they take turns on different days, so their hours aren't added together."""
    seen = defaultdict(set)
    for d in good:
        for r in days[d]:
            seen[r["colonia"]].add(r["sector"])
    return {c for c, s in seen.items() if len(s) > 1}


def build(days, good):
    twice = split_colonias(days, good)
    found = defaultdict(lambda: defaultdict(set))  # colonia -> (start, end) -> days
    sectors, texts = defaultdict(Counter), defaultdict(Counter)
    for d in good:
        for r in days[d]:
            key = (r["colonia"], r["sector"] if r["colonia"] in twice else "")
            for part in r["horario"].split("/"):
                if "-" in part:
                    found[key][hours(part)].add(d)
                    texts[key][part.strip()] += 1
            sectors[key][r["sector"]] += 1
    rows, sample = [], set(whole_weeks(good))
    for key in sorted(found):
        spans = found[key]
        served = set().union(*spans.values()) & sample
        total = sum((e - s) * len(ds & sample) for (s, e), ds in spans.items())
        rows.append({
            "id": len(rows) + 1,
            "name": pretty(key[0]) + (f" ({pretty(key[1])})" if key[1] else ""),
            "colonia_raw": key[0],
            "sector": sectors[key].most_common(1)[0][0],
            "horario": " / ".join(t for t, _ in texts[key].most_common()),
            "days_per_week": round(len(served) * 7 / len(sample), 1),
            "hours_per_week": round(total * 7 / len(sample), 1),
            "slots": "|".join(f"{','.join(map(str, sorted(ds)))}@{s:g}-{e:g}" for (s, e), ds in sorted(spans.items())),
            "calendar_read": "scraped",
        })
    return rows


def history(root=DATA):
    """Hours per week for each colonia, one column per month with enough good days.
    A colonia missing from a month gets a blank, not a zero. Its line follows colonia_raw,
    so a sector change between months doesn't break it; a colonia split by sector inside
    a month (see split_colonias) gets one line per sector."""
    months = sorted({(int(p.stem[:4]), int(p.stem[5:7])) for p in root.glob("*/*.csv")})
    lines, names, cols, dropped = defaultdict(dict), {}, [], 0
    for year, month in months:
        days = read_month(year, month, root)
        dropped += drop_unreadable(days)
        good = good_days(days)
        if len(good) < MIN_DAYS:
            continue
        col, twice = f"{year}-{month:02d}", split_colonias(days, good)
        cols.append(col)
        for r in build(days, good):
            key = (r["colonia_raw"], r["sector"] if r["colonia_raw"] in twice else "")
            lines[key][col] = r["hours_per_week"]
            names[key] = r["name"]
    rows = [{"colonia_raw": c, "sector": s, "name": names[(c, s)], **lines[(c, s)]} for c, s in sorted(lines)]
    return cols, rows, dropped


def write_history(root=DATA):
    cols, rows, dropped = history(root)
    with (OUT / "colonia_months.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, ["colonia_raw", "sector", "name", *cols])
        w.writeheader()
        w.writerows(rows)
    print(f"history: {len(rows)} colonias, {len(cols)} months, skipped {dropped} rows with an unreadable schedule")


def turns(today, root=DATA):
    """Every colonia's shifts from yesterday on, for "¿Cuándo me toca?".

    Each day carries a status, so the page never takes a missing day for a day without water:
      ok       full list: a colonia that isn't in it has no water that day
      partial  half-loaded list: only the colonias in it are known
      first    the 1st of a month, COMAPA's page can't be asked for it
      no_list  we asked and COMAPA had no list (data/missing.json, written by scrape.py)
      unread   we asked and couldn't read it, or never asked
    A colonia's own "unread" days are the ones where its row has a time missing, like '01:00-'.
    """
    files = {date.fromisoformat(p.stem): p for p in root.glob("*/*.csv")}
    note = root / "missing.json"
    missing = {date.fromisoformat(d): why for d, why in json.loads(note.read_text()).items()} if note.exists() else {}
    start = today - timedelta(1)  # a shift can start last night
    next_month = (today.replace(day=28) + timedelta(4)).replace(day=1)
    window = [start]
    while window[-1] < max([next_month.replace(day=7), *files, *missing]):
        window.append(window[-1] + timedelta(1))

    def read(d):
        with files[d].open(encoding="utf-8") as f:
            return list(csv.DictReader(f))
    # Compared with recent weeks, not with its own month: the first days of a new one could all be half loaded.
    recent = sorted(d for d in files if d <= today)[-28:] or list(files)
    usual = statistics.median(len(read(d)) for d in recent) if recent else 0
    # One row per colonia, or one per sector if a month lists it under two. A sector change between months isn't a split.
    twice = set()
    for year, month in {(d.year, d.month) for d in [*window, *recent]}:
        days = read_month(year, month, root)
        twice |= split_colonias(days, days)

    status, found = [], {}

    def entry(r):
        key = (r["colonia"], r["sector"] if r["colonia"] in twice else "")
        return found.setdefault(key, {"sector": r["sector"], "turns": defaultdict(set), "unread": set()})
    # Everyone listed lately, so a half-loaded or missing list doesn't take a colonia out of the search.
    for d in reversed(recent):
        for r in read(d):
            entry(r)
    for i, d in enumerate(window):
        if d not in files:
            status.append([d.isoformat(), "first" if d.day == 1 else missing.get(d, "unread")])
            continue
        rows = read(d)
        status.append([d.isoformat(), "ok" if len(rows) >= usual * 0.6 else "partial"])
        for r in rows:
            c = entry(r)
            if not readable(r["horario"]):
                c["unread"].add(i)
                continue
            for part in r["horario"].split("/"):
                if "-" in part:
                    s, e = hours(part)
                    c["turns"][round(s * 60), round(e * 60)].add(i)
    colonias = []
    for (raw, _), c in sorted(found.items()):
        sector = c["sector"]
        row = {"raw": raw, "sector": sector, "name": pretty(raw), "sector_name": pretty(sector),
               "turns": [[s, e, sorted(ds)] for (s, e), ds in sorted(c["turns"].items())]}  # minutes, days by position
        colonias.append({**row, "unread": sorted(c["unread"])} if c["unread"] else row)
    return {"days": status, "colonias": colonias}


def write_turns(today, root=DATA):
    data = turns(today, root)
    (OUT / "turns.json").write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    gaps = [f"{d} {why}" for d, why in data["days"] if why != "ok"]
    print(f"turns: {len(data['colonias'])} colonias, days without a full list: {', '.join(gaps) or 'none'}")


def last_check(root=DATA):
    """Date of the last complete scrape, written by scrape.py. None before the first one."""
    p = root / "checked.txt"
    return date.fromisoformat(p.read_text().strip()).isoformat() if p.exists() else None


def main(today=None, root=DATA):
    today = today or date.today()
    year, month = today.year, today.month
    write_history(root)
    write_turns(today, root)
    days = read_month(year, month, root)
    drop_unreadable(days)
    good = good_days(days)
    if len(good) < MIN_DAYS:
        print(f"only {len(good)} good days for {year}-{month:02d}, keeping the calendar already on the page")
        old = OUT / "meta.json"
        if old.exists() and last_check(root):
            old.write_text(json.dumps({**json.loads(old.read_text()), "updated": last_check(root)}))
        return
    rows = build(days, good)
    size = cal.monthrange(year, month)[1]
    with (OUT / "calendar.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, COLUMNS)
        w.writeheader()
        w.writerows(rows)
    stamps = [r["scraped_at"] for d in days.values() for r in d]
    updated = last_check(root) or datetime.fromisoformat(max(stamps)).date().isoformat()
    meta = {"month": f"{year}-{month:02d}", "days": size,
            "skip": [d for d in range(1, size + 1) if d not in good], "updated": updated, "source": "scraper"}
    (OUT / "meta.json").write_text(json.dumps(meta))
    print(f"{len(rows)} colonias, {len(good)} of {size} days")


if __name__ == "__main__":
    main()
