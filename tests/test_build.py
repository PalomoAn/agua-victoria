import csv
import json
import sys
from datetime import date
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parents[1]))
import build


def row(colonia, horario, sector="S"):
    return {"colonia": colonia, "sector": sector, "horario": horario, "scraped_at": "2027-01-02T05:17:00-06:00"}


def test_hours_and_names():
    assert build.hours("06:00-10:00") == (6, 10)
    assert build.hours("11:00-00:00") == (11, 24)
    assert build.pretty("CAMINO REAL A TULA, COLONIA") == "Camino Real a Tula, colonia"


def test_weekly_numbers():
    days = {d: [row("A, COLONIA", "08:00-22:00")] + ([row("B, COLONIA", "06:00-10:00")] if d % 2 else []) for d in range(2, 16)}
    a, b = build.build(days, sorted(days))
    assert (a["days_per_week"], a["hours_per_week"]) == (7.0, 98.0)
    assert (b["days_per_week"], b["hours_per_week"]) == (3.5, 14.0)
    assert b["slots"] == "3,5,7,9,11,13,15@6-10"


def test_average_uses_whole_weeks():
    # Tuesdays only (Dec 2026), without the 1st: still once a week
    days = {d: [row("X, COLONIA", "00:00-24:00")] + ([row("A, COLONIA", "06:00-10:00")] if d % 7 == 1 else []) for d in range(2, 31)}
    a = next(r for r in build.build(days, sorted(days)) if r["colonia_raw"].startswith("A"))
    assert (a["days_per_week"], a["hours_per_week"]) == (1.0, 4.0)


def test_sectors_taking_turns_are_separate_rows():
    # Like Alta Vista S-3: one sector every 4 days from the 2nd, another every 4 days from the 4th
    days = {d: [row("X, COLONIA", "00:00-24:00")] for d in range(2, 30)}
    for d in days:
        if d % 4 == 2:
            days[d].append(row("S-3, COLONIA", "04:00-09:00", "CASA MORADA"))
        if d % 4 == 0:
            days[d].append(row("S-3, COLONIA", "04:00-09:00", "MICROS AZULES"))
    s3 = [r for r in build.build(days, sorted(days)) if r["colonia_raw"] == "S-3, COLONIA"]
    assert [r["sector"] for r in s3] == ["CASA MORADA", "MICROS AZULES"]
    assert [(r["days_per_week"], r["hours_per_week"]) for r in s3] == [(1.8, 8.8), (1.8, 8.8)]
    assert [r["name"] for r in s3] == ["S-3, colonia (Casa Morada)", "S-3, colonia (Micros Azules)"]


def test_half_loaded_days_are_left_out():
    days = {d: [row(f"C{i}", "06:00-10:00") for i in range(40)] for d in range(2, 31)}
    days[31] = days[2][:10]
    assert build.good_days(days) == list(range(2, 31))


def write(root, month, last):
    (root / "2027").mkdir(parents=True, exist_ok=True)
    for d in range(2, last + 1):
        with (root / "2027" / f"2027-{month:02d}-{d:02d}.csv").open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, ["query_date", "colonia", "sector", "horario", "scraped_at"])
            w.writeheader()
            w.writerow({"query_date": f"2027-{month:02d}-{d:02d}", **row("A, COLONIA", "08:00-22:00")})


def write_days(root, month, rows_for):
    """One CSV per day of 2027-month, from the 2nd to the 28th; rows_for(day) gives that day's rows."""
    (root / "2027").mkdir(parents=True, exist_ok=True)
    for d in range(2, 29):
        with (root / "2027" / f"2027-{month:02d}-{d:02d}.csv").open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, ["query_date", "colonia", "sector", "horario", "scraped_at"])
            w.writeheader()
            for r in rows_for(d):
                w.writerow({"query_date": f"2027-{month:02d}-{d:02d}", **r})


def test_unreadable_schedules_are_dropped_not_guessed():
    days = {2: [row("A, COLONIA", "01:00-"), row("B, COLONIA", "06:00-10:00"), row("C, COLONIA", "06:00-10:00 / 18:00-")]}
    assert build.drop_unreadable(days) == 2
    assert [r["colonia"] for r in days[2]] == ["B, COLONIA"]


def test_history(tmp_path):
    base = [row("X, COLONIA", "00:00-24:00")]
    # Jan: A daily 6-10, one broken row. Feb: A changes sector, B gone. Mar: too few days. Apr: A and B again.
    write_days(tmp_path, 1, lambda d: base + [row("A, COLONIA", "06:00-10:00", "NORTE"), row("B, COLONIA", "08:00-10:00")]
               + ([row("C, COLONIA", "01:00-")] if d == 5 else []))
    write_days(tmp_path, 2, lambda d: base + [row("A, COLONIA", "06:00-10:00", "SUR")])
    (tmp_path / "2027" / "2027-03-02.csv").write_text((tmp_path / "2027" / "2027-02-02.csv").read_text(encoding="utf-8"), encoding="utf-8")
    write_days(tmp_path, 4, lambda d: base + [row("A, COLONIA", "06:00-10:00"), row("B, COLONIA", "08:00-10:00")]
               + [row("S-3, COLONIA", "04:00-09:00", "CASA MORADA" if d % 2 else "MICROS AZULES")])
    cols, rows, dropped = build.history(tmp_path)
    assert cols == ["2027-01", "2027-02", "2027-04"]  # March has one day: a gap, not a column of zeros
    assert dropped == 1
    by = {(r["colonia_raw"], r["sector"]): r for r in rows}
    assert [by[("A, COLONIA", "")].get(c) for c in cols] == [28.0, 28.0, 28.0]  # one line across the sector change
    assert [by[("B, COLONIA", "")].get(c) for c in cols] == [14.0, None, 14.0]  # missing in Feb: blank
    assert ("C, COLONIA", "") not in by
    assert {k for k in by if k[0] == "S-3, COLONIA"} == {("S-3, COLONIA", "CASA MORADA"), ("S-3, COLONIA", "MICROS AZULES")}


@pytest.mark.parametrize("last, replaced", [(5, False), (31, True)])
def test_page_changes_only_with_enough_days(tmp_path, monkeypatch, last, replaced):
    monkeypatch.setattr(build, "OUT", tmp_path)
    write(tmp_path / "data", 1, last)
    build.main(date(2027, 1, 2), tmp_path / "data")
    assert (tmp_path / "calendar.csv").exists() is replaced
    if replaced:
        assert '"skip": [1]' in (tmp_path / "meta.json").read_text()


def test_updated_is_the_last_check_not_the_last_change(tmp_path, monkeypatch):
    monkeypatch.setattr(build, "OUT", tmp_path)
    data, meta = tmp_path / "data", lambda: json.loads((tmp_path / "meta.json").read_text())
    write(data, 1, 31)  # every row was scraped on Jan 2
    build.main(date(2027, 1, 20), data)
    assert meta()["updated"] == "2027-01-02"  # no check recorded yet
    check = tmp_path / "last_check.json"
    check.write_text('{"checked_at": "2027-01-20T05:20:13-06:00"}')
    build.main(date(2027, 1, 20), data)
    assert meta()["updated"] == "2027-01-20"
    check.write_text('{"checked_at": "2027-02-03T05:20:13-06:00"}')
    build.main(date(2027, 2, 3), data)  # February isn't loaded: January stays, the check date moves
    assert (meta()["month"], meta()["updated"]) == ("2027-01", "2027-02-03")


def test_turns_say_why_a_day_is_missing(tmp_path):
    """A new month with two half-loaded days must not look complete."""
    def day(d, names, month="2026-12", horario="06:00-10:00"):
        p = tmp_path / month[:4] / f"{month}-{d:02d}.csv"
        p.parent.mkdir(exist_ok=True)
        lines = [f'{month}-{d:02d},"{n}",{"S" if month == "2026-12" else "OTRO"},{horario},x' for n in names]
        p.write_text("\n".join(["query_date,colonia,sector,horario,scraped_at", *lines]), encoding="utf-8")
    names = [f"C{i}, COLONIA" for i in range(10)]
    for d in range(2, 32):
        day(d, names)
    day(30, names, horario="01:00-")
    day(2, names[:3], "2027-01")
    day(3, names[:3], "2027-01")
    (tmp_path / "missing.json").write_text('{"2027-01-04": "no_list", "2027-01-05": "unread"}')
    out = build.turns(date(2026, 12, 30), tmp_path)
    assert out["days"] == [["2026-12-29", "ok"], ["2026-12-30", "ok"], ["2026-12-31", "ok"], ["2027-01-01", "first"],
                           ["2027-01-02", "partial"], ["2027-01-03", "partial"], ["2027-01-04", "no_list"],
                           ["2027-01-05", "unread"], ["2027-01-06", "unread"], ["2027-01-07", "unread"]]
    assert len(out["colonias"]) == 10  # a new sector in January is still the same colonia
    assert out["colonias"][0]["turns"] == [[360, 600, [0, 2, 4, 5]]] and out["colonias"][0]["unread"] == [1]
