import csv
import json
import sys
import threading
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
        if (y, m) < (2025, 11) or d > 31:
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


@pytest.mark.parametrize("args, result, recorded", [
    ([], "ok", True),
    ([], "failed", False),
    ([], "today empty", False),
    (["--from", "2026-03-05", "--to", "2026-03-06"], "ok", False),
])
def test_only_a_complete_check_is_recorded(tmp_path, monkeypatch, args, result, recorded):
    today = scrape.datetime.now(scrape.TZ).date()
    outcome = {"ok": ([today], [], []), "failed": ([today], [], [today]), "today empty": ([date(2026, 3, 5)], [today], [])}[result]
    monkeypatch.setattr(scrape, "run", lambda *_: outcome)
    monkeypatch.setattr(sys, "argv", ["scrape.py", "--out", str(tmp_path), *args])
    with pytest.raises(SystemExit):
        scrape.main()
    f = tmp_path / "checked.txt"
    assert f.exists() is recorded
    if recorded:
        assert f.read_text().strip() == today.isoformat()


def test_missing_days_keep_their_reason(tmp_path):
    d = [date(2027, 1, n) for n in range(2, 6)]
    scrape.note_missing(tmp_path, [], d[:2], [d[2]])
    scrape.note_missing(tmp_path, [d[0]], [], [d[1]])
    assert json.loads((tmp_path / "missing.json").read_text()) == {"2027-01-03": "unread", "2027-01-04": "unread"}
