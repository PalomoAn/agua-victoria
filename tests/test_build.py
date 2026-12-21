import csv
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


@pytest.mark.parametrize("last, replaced", [(5, False), (31, True)])
def test_page_changes_only_with_enough_days(tmp_path, monkeypatch, last, replaced):
    monkeypatch.setattr(build, "OUT", tmp_path)
    monkeypatch.setattr(build.read_month, "__defaults__", (tmp_path / "data",))
    write(tmp_path / "data", 1, last)
    build.main(date(2027, 1, 2))
    assert (tmp_path / "calendar.csv").exists() is replaced
    if replaced:
        assert '"skip": [1]' in (tmp_path / "meta.json").read_text()
