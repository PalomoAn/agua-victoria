"""Archive COMAPA Victoria's water calendar, one CSV per day.

  python scrape.py                      # today and the rest of the month (Ciudad Victoria time)
  python scrape.py --backfill           # every missing day since 2025-11-02
  python scrape.py --from 2026-05-01 --to 2026-05-31
"""
import argparse
import csv
import json
import re
import sys
import time
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib.parse import unquote
from zoneinfo import ZoneInfo

from playwright.sync_api import Error as PWError
from playwright.sync_api import sync_playwright

URL = "https://tandeo.comapavictoria.gob.mx/"
ENDPOINT = "solicitafechasectorcolonia"
FIRST_DAY = date(2025, 11, 2)  # earliest list on the site, checked 2026-12-21
TZ = ZoneInfo("America/Monterrey")
LAST_CHECK = Path("site/data/last_check.json")  # the page's "Revisado por última vez"
COLUMNS = ["query_date", "colonia", "sector", "horario", "scraped_at"]
HOURS = re.compile(r"^\d{2}:\d{2}-\d{2}:\d{2}( ?/ ?\d{2}:\d{2}-\d{2}:\d{2})*$")


class ScrapeError(Exception):
    """The page did not look the way we expect. Nothing gets saved."""


def skip_impossible_day(route):
    """On the 1st the page asks for a day like December 32. Ask for the 31st: we only need the form to show up."""
    url = route.request.url
    try:
        asked_date(url)
    except ValueError:
        url = re.sub(r"(\d+)(?=$|\?)", lambda m: str(int(m[1]) - 1), url, count=1)
    route.continue_(url=url)


def open_list(page, url):
    page.goto(url, wait_until="domcontentloaded")
    ours = re.compile(ENDPOINT)
    page.route(ours, skip_impossible_day)  # only while opening: fetch_day must see the page's real request
    try:
        with page.expect_response(lambda r: ENDPOINT in r.url):
            page.get_by_role("button", name="COLONIAS CON SERVICIO HOY").click()
        page.locator("#TxtFecha").wait_for()
    finally:
        page.unroute(ours)


def asked_date(url):
    """The date the page really requested, taken from its own request."""
    y, m, d = unquote(url).split(ENDPOINT + "/")[1].split("?")[0].split("/")
    return date(int(y), int(m), int(d))


def fetch_day(page, day):
    """Rows for one day, or None when the site has no list for it."""
    page.evaluate("document.querySelectorAll('#GridHoy tbody tr').forEach(r => r.dataset.old = '1')")
    page.locator("#TxtFecha").fill(day.isoformat())
    with page.expect_response(lambda r: ENDPOINT in r.url) as got:
        page.get_by_role("button", name="BUSCAR FECHA").click()
    response = got.value

    # The page builds the date itself and gets it wrong outside Mexico's time zone.
    try:
        asked = asked_date(response.url)
    except (ValueError, IndexError):
        asked = None
    if asked != day:
        raise ScrapeError(f"{day}: the page asked for {unquote(response.url)[-10:]} instead")
    if response.status in (401, 403, 429) or response.status >= 500:
        raise ScrapeError(f"{day}: the site answered {response.status}")

    # Either new rows replace the old ones, or the page hides the form (no list).
    page.wait_for_function(
        """() => {
          const shown = s => !!document.querySelector(s)?.offsetParent;
          return !shown('#TxtFecha')
            || (shown('#GridHoy tbody tr') && !document.querySelector('#GridHoy tr[data-old]'));
        }"""
    )
    if not page.locator("#TxtFecha").is_visible():
        return None

    heading, rows = page.evaluate(
        """() => [
          [...document.querySelectorAll('h1,h2,h3')].filter(e => e.offsetParent)
            .map(e => e.textContent.trim()).find(t => /^\\d+\\s+colonias?$/i.test(t)) ?? '',
          [...document.querySelectorAll('#GridHoy tbody tr')]
            .map(tr => [...tr.cells].map(c => c.textContent.trim().replace(/\\s+/g, ' ')))
        ]"""
    )
    if not heading or int(heading.split()[0]) != len(rows):
        raise ScrapeError(f"{day}: heading says {heading!r}, table has {len(rows)} rows")
    bad = [r for r in rows if len(r) != 3 or not r[0] or not HOURS.match(r[2].replace(" ", ""))]
    if len(bad) > len(rows) * 0.05:
        raise ScrapeError(f"{day}: {len(bad)} rows without valid hours, e.g. {bad[0]}")
    return rows


def path_for(out, day):
    return out / f"{day:%Y}" / f"{day.isoformat()}.csv"


def save(out, day, rows):
    p = path_for(out, day)
    if p.exists():  # same schedule as last time: keep the file, so Git history only shows real changes
        with p.open(encoding="utf-8") as f:
            if [r[1:4] for r in list(csv.reader(f))[1:]] == sorted(rows):
                return
    p.parent.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(TZ).isoformat(timespec="seconds")
    tmp = p.with_suffix(".tmp")
    with tmp.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(COLUMNS)
        w.writerows([day.isoformat(), *r, stamp] for r in sorted(rows))
    tmp.replace(p)


def note_missing(out, saved, empty, failed):
    """Why a day has no CSV: COMAPA had no list, or we couldn't read it. The page says which."""
    p = out / "missing.json"
    old = json.loads(p.read_text()) if p.exists() else {}
    new = {**old, **{d.isoformat(): "no_list" for d in empty}, **{d.isoformat(): "unread" for d in failed}}
    for d in saved:
        new.pop(d.isoformat(), None)
    if new != old:
        out.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(new, indent=1, sort_keys=True) + "\n", newline="\n")


def run(days, out, url=URL, delay=3.0):
    saved, empty, failed = [], [], []
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(locale="es-MX", timezone_id="America/Monterrey")  # the page needs this zone
        page.set_default_timeout(30_000)
        ready = False
        for day in days:
            for attempt in (1, 2, 3):
                try:
                    if not ready:
                        open_list(page, url)
                        ready = True
                    rows = fetch_day(page, day)
                    if rows is None:
                        empty.append(day)
                        ready = False  # the form is gone, so reload before the next day
                        print(f"{day}  no list")
                    else:
                        save(out, day, rows)
                        saved.append(day)
                        print(f"{day}  {len(rows)} rows")
                    break
                except (ScrapeError, PWError) as e:
                    ready = False
                    print(f"{day}  attempt {attempt} failed: {str(e).splitlines()[0]}", file=sys.stderr)
                    time.sleep(delay * attempt)
            else:
                failed.append(day)
                if len(failed) >= 5 and not saved:
                    print("Five days failed and none worked, stopping.", file=sys.stderr)
                    break
            time.sleep(delay)
        browser.close()
    print(f"saved {len(saved)}, empty {len(empty)}, failed {len(failed)}")
    return saved, empty, failed


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--backfill", action="store_true", help="all missing days since the first one")
    ap.add_argument("--from", dest="start", type=date.fromisoformat)
    ap.add_argument("--to", dest="end", type=date.fromisoformat)
    ap.add_argument("--out", type=Path, default=Path("data"))
    ap.add_argument("--delay", type=float, default=3.0, help="seconds between days, be polite")
    ap.add_argument("--force", action="store_true", help="download days already saved")
    ap.add_argument("--url", default=URL, help=argparse.SUPPRESS)
    a = ap.parse_args()

    today = datetime.now(TZ).date()
    start = a.start or (FIRST_DAY if a.backfill else today)
    month_end = (today.replace(day=28) + timedelta(4)).replace(day=1) - timedelta(1)
    end = a.end or (start if a.start else month_end)
    if a.backfill:
        end = month_end
    if start > end:
        ap.error("--from is after --to")
    days = [start + timedelta(n) for n in range((end - start).days + 1)]
    # The page's own date code can't ask for the 1st of a month, so those days don't exist here.
    skipped = [d for d in days if d.day == 1]
    days = [d for d in days if d.day != 1]
    if skipped:
        print(f"skipping {len(skipped)} first-of-month days, the site can't show them")
    if not a.force:
        # today and later are always read again: COMAPA can still change them
        days = [d for d in days if d >= today or not path_for(a.out, d).exists()]
    # Near the end of the month, also look for the start of the next one. Extra: it can't fail the job.
    extra = []
    if not a.start and not a.end and today.day >= 28:
        extra = [month_end + timedelta(n) for n in range(2, 8)]
    saved, empty, failed = run(days + extra, a.out, a.url, a.delay)
    note_missing(a.out, saved, empty, failed)
    saved, failed = ([d for d in ds if d not in extra] for ds in (saved, failed))
    # Only a complete check of this month counts, even if no schedule changed. On the 1st, today isn't in the
    # list of days to ask for, so the rest of the month decides.
    if not a.start and not a.end and saved and not failed and today not in empty:
        stamp = datetime.now(TZ).isoformat(timespec="seconds")
        LAST_CHECK.write_text(json.dumps({"checked_at": stamp}) + "\n", newline="\n")
    # An empty today means the site broke or stopped publishing: make the job go red.
    sys.exit(1 if failed or today in empty else 0)


if __name__ == "__main__":
    main()
