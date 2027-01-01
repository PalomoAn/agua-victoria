import csv
import json
import sys
import threading
from calendar import monthrange
from datetime import date
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import unquote

import pytest

sys.path.insert(0, str(Path(__file__).parents[1]))
import scrape


class Site(BaseHTTPRequestHandler):
    def log_message(self, *_): pass

    def reply(self, code, body, kind):
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if "solicitafecha" not in self.path:
            return self.reply(200, (Path(__file__).parent / "mock.html").read_bytes(), "text/html; charset=utf-8")
        y, m, d = map(int, unquote(self.path).split("colonia/")[1].split("/"))
        if (y, m, d) == (2026, 2, 4):
            return self.reply(500, b"{}", "application/json")
        if (y, m) < (2025, 11) or d > monthrange(y, m)[1]:
            return self.reply(404, b"{}", "application/json")
        # April 6 and 7 are identical on purpose
        n = 6 if (m, d) == (4, 7) else d
        rows = [[f"COLONIA {i} Ñ, COLONIA", f"SECTOR {i % 4}", f"0{n % 9}:00-16:00"] for i in range(20 + n)]
        count = 99 if (y, m, d) == (2026, 2, 3) else len(rows)
        self.reply(200, json.dumps({"count": count, "rows": rows}).encode(), "application/json")


@pytest.fixture(scope="module")
def site():
    s = HTTPServer(("127.0.0.1", 0), Site)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{s.server_port}/"
    s.shutdown()


def go(tmp_path, site, *days):
    return scrape.run([date.fromisoformat(d) for d in days], tmp_path, site, delay=0)


def test_saves_the_right_day(tmp_path, site):
    days = ("2025-11-02", "2026-03-05", "2026-05-31", "2026-04-06", "2026-04-07")
    saved, empty, failed = go(tmp_path, site, *days)
    assert len(saved) == 5 and not empty and not failed
    for d, n in zip(days, (22, 25, 51, 26, 26)):
        rows = list(csv.DictReader((tmp_path / d[:4] / f"{d}.csv").open(encoding="utf-8")))
        assert len(rows) == n and rows[0]["query_date"] == d and "Ñ" in rows[0]["colonia"]


def test_empty_day_then_recovers(tmp_path, site):
    saved, empty, failed = go(tmp_path, site, "2025-10-31", "2026-03-05")
    assert empty == [date(2025, 10, 31)] and saved == [date(2026, 3, 5)] and not failed


@pytest.mark.parametrize("today", ["2027-01-01", "2026-03-01", "2026-10-01"])
def test_opens_on_the_1st(tmp_path, site, today):
    """The page asks for December 32 when it opens on January 1, and hides the form."""
    day = today[:-1] + "2"
    saved, empty, failed = go(tmp_path, site + "?hoy=" + today, day)
    assert saved == [date.fromisoformat(day)] and not empty and not failed


@pytest.mark.parametrize("bad", ["2026-02-03", "2026-02-04", "2026-05-01"])
def test_never_saves_a_doubtful_day(tmp_path, site, bad):
    saved, _, failed = go(tmp_path, site, bad)
    assert not saved and failed and not list(tmp_path.rglob("*.csv"))


def test_unchanged_day_is_not_rewritten(tmp_path, site):
    go(tmp_path, site, "2026-03-05")
    f = tmp_path / "2026" / "2026-03-05.csv"
    before = f.read_bytes().replace(b"-06:00", b"-05:00")  # a different stamp
    f.write_bytes(before)
    go(tmp_path, site, "2026-03-05")
    assert f.read_bytes() == before


def main_on(monkeypatch, tmp_path, now, answer, *args):
    """Run main() with the clock at `now`. `answer(day)` is saved, empty or failed. Returns exit code and days asked."""
    class Clock(scrape.datetime):
        @classmethod
        def now(cls, tz=None):
            return cls.fromisoformat(now + "-06:00")

    asked = []

    def run(days, *_):
        asked.extend(days)
        return tuple([d for d in days if answer(d) == kind] for kind in ("saved", "empty", "failed"))
    monkeypatch.setattr(scrape, "datetime", Clock)
    monkeypatch.setattr(scrape, "run", run)
    monkeypatch.setattr(scrape, "LAST_CHECK", tmp_path / "last_check.json")
    monkeypatch.setattr(sys, "argv", ["scrape.py", "--out", str(tmp_path), *args])
    with pytest.raises(SystemExit) as done:
        scrape.main()
    return done.value.code, asked


@pytest.mark.parametrize("args, bad, code, recorded", [
    ([], None, 0, True),
    ([], (22, "failed"), 1, False),
    ([], (21, "empty"), 1, False),
    (["--from", "2026-12-21", "--to", "2026-12-22"], None, 0, False),
])
def test_only_a_complete_check_is_recorded(tmp_path, monkeypatch, args, bad, code, recorded):
    f = tmp_path / "last_check.json"
    f.write_text("before")
    got, _ = main_on(monkeypatch, tmp_path, "2026-12-21T05:20:13",
                     lambda d: bad[1] if bad and d.day == bad[0] else "saved", *args)
    assert got == code
    assert f.read_text() == ('{"checked_at": "2026-12-21T05:20:13-06:00"}\n' if recorded else "before")


@pytest.mark.parametrize("answer, code, recorded", [("saved", 0, True), ("failed", 1, False), ("empty", 0, False)])
def test_january_1(tmp_path, monkeypatch, answer, code, recorded):
    """The 1st can't be asked for, and that doesn't spoil a good run. With no January list at all nothing was
    checked: a broken site looks the same, so the date stays."""
    got, asked = main_on(monkeypatch, tmp_path, "2027-01-01T05:20:00", lambda d: answer)
    assert asked == [date(2027, 1, d) for d in range(2, 32)]
    assert got == code and (tmp_path / "last_check.json").exists() is recorded


@pytest.mark.parametrize("next_month", ["saved", "empty", "failed"])
def test_next_month_never_fails_the_run(tmp_path, monkeypatch, next_month):
    got, asked = main_on(monkeypatch, tmp_path, "2026-12-28T05:20:00", lambda d: next_month if d.year == 2027 else "saved")
    assert asked == [date(2026, 12, d) for d in range(28, 32)] + [date(2027, 1, d) for d in range(2, 8)]
    assert got == 0 and (tmp_path / "last_check.json").exists()
    why = {"empty": "no_list", "failed": "unread"}.get(next_month)
    missing = tmp_path / "missing.json"
    assert (json.loads(missing.read_text()) if missing.exists() else {}) == (
        {f"2027-01-0{d}": why for d in range(2, 8)} if why else {})


def test_next_month_alone_is_not_a_check(tmp_path, monkeypatch):
    got, _ = main_on(monkeypatch, tmp_path, "2026-12-28T05:20:00", lambda d: "saved" if d.year == 2027 else "failed")
    assert got == 1 and not (tmp_path / "last_check.json").exists()


def test_a_dead_connection_is_a_failed_day_not_a_crash(tmp_path):
    saved, _, failed = scrape.run([date(2026, 3, 5)], tmp_path, "http://127.0.0.1:9/", delay=0)
    assert not saved and failed == [date(2026, 3, 5)]


def test_missing_days_keep_their_reason(tmp_path):
    d = [date(2027, 1, n) for n in range(2, 6)]
    scrape.note_missing(tmp_path, [], d[:2], [d[2]])
    scrape.note_missing(tmp_path, [d[0]], [], [d[1]])
    assert json.loads((tmp_path / "missing.json").read_text()) == {"2027-01-03": "unread", "2027-01-04": "unread"}
