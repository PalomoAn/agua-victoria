"""The answer at the top of the page, in a real browser with a fixed clock.

The schedule is made up but copies COMAPA's shapes from December 2026: the 31st half loaded, no 1st,
a colonia under two sectors and a shift split at midnight.
"""
import csv
import json
import shutil
import sys
import threading
from datetime import date, datetime
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest
from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT))
import build

PALMAR, MIRADOR, COLINAS = "EL PALMAR, COLONIA", "EL MIRADOR, COLONIA", "COLINAS DEL MIRADOR, FRACCIONAMIENTO"
S3, MORADA, AZULES = "ALTA VISTA S-3, COLONIA", "ALVARO OBREGON CASA MORADA", "ALVARO OBREGON MICROS AZULES"
FIRST = "Del día 1 no tenemos datos: el sitio de COMAPA no deja consultarlo."
NO_LIST = "COMAPA todavía no publica ese día."
UNREAD = "No tenemos el horario de ese día. Revísalo en COMAPA."
NO_JANUARY = {f"2027-01-{d:02d}": "no_list" for d in range(2, 8)}


def rows_for(d):
    if d == 31:  # half loaded
        return [(PALMAR, "3+500", "08:00-22:00"), (MIRADOR, "MIRADOR", "06:00-10:00")]
    rows = [(f"RELLENO {i}, COLONIA", "NORMAL", "06:00-16:00") for i in range(20)]
    rows += [(PALMAR, "3+500", "08:00-22:00"), ("CORRIDA, COLONIA", "POZOS", "00:00-24:00")]
    rows += [(MIRADOR, "MIRADOR", "06:00-10:00")] * (d in (20, 22, 24, 26, 29))
    rows += [(COLINAS, "TAMATAN 3", "22:00-24:00")] * (d in (20, 23, 26, 29))
    rows += [(COLINAS, "TAMATAN 3", "00:00-08:00")] * (d in (21, 24, 27, 30))
    rows += [(S3, MORADA, "04:00-09:00")] * (2 * (d in (22, 26, 30)))  # COMAPA lists it twice
    rows += [(S3, AZULES, "04:00-09:00")] * (d in (20, 24, 28))
    rows += [("CAÑÓN ROTO, COLONIA", "NORMAL", "01:00-" if d == 22 else "01:00-09:00")]
    return rows


ThreadingHTTPServer.request_queue_size = 128  # the default, 5, refuses connections when the machine is busy


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *_): pass


@pytest.fixture(scope="module")
def browser():
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        yield b
        b.close()


@pytest.fixture
def visit(browser, tmp_path, monkeypatch):
    """Build the page as of the clock's day and open it on a 390px phone."""
    site, data, close = tmp_path / "site", tmp_path / "data", []
    shutil.copytree(ROOT / "site", site)
    (data / "2026").mkdir(parents=True)
    for d in range(2, 32):
        with (data / "2026" / f"2026-12-{d:02d}.csv").open("w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["query_date", "colonia", "sector", "horario", "scraped_at"])
            w.writerows([f"2026-12-{d:02d}", *r, "2026-12-20T05:20:00-06:00"] for r in rows_for(d))
    monkeypatch.setattr(build, "OUT", site / "data")
    server = ThreadingHTTPServer(("127.0.0.1", 0), partial(Quiet, directory=str(site)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_port}/"

    def go(now, colonia=None, sector="", missing=None, tz="America/Monterrey", link="", script=None, gone=(), checked=None):
        for d in gone:
            (data / "2026" / f"{d}.csv").unlink()
        (data / "missing.json").write_text(json.dumps(missing or {}))
        when = datetime.fromisoformat(now + "-06:00")
        stamp = {"checked_at": (checked or now[:10] + "T05:20:00") + "-06:00"}
        (site / "data" / "last_check.json").write_text(json.dumps(stamp))
        if checked == "never":
            (site / "data" / "last_check.json").unlink()
        build.main(when.date(), data)
        ctx = browser.new_context(viewport={"width": 390, "height": 844}, timezone_id=tz, locale="es-MX")
        close.append(ctx)
        ctx.set_default_timeout(8000)
        ctx.route(lambda u: not u.startswith(url), lambda r: r.abort())
        if colonia:
            ctx.add_init_script("if (!localStorage.colonia) localStorage.colonia = "
                                + json.dumps(json.dumps({"raw": colonia, "sector": sector})))
        if script:
            ctx.add_init_script(script)
        page = ctx.new_page()
        page.clock.set_fixed_time(when)
        page.goto(url + link)
        page.wait_for_function("dash.data('colonia_months').status !== 'loading' && document.querySelector('#pa').value")
        return page

    yield go
    for ctx in close:
        ctx.close()
    server.shutdown()


def big(page):
    return page.locator("#cm-big").inner_text().replace("\n", " ")


def after(page):
    return [t.replace("\n", " ") for t in page.locator("#cm-next li").all_inner_texts()]


def test_water_now(visit):
    page = visit("2026-12-21T09:15", PALMAR)
    assert big(page) == "Hay agua programada ahora, hasta las 22:00."
    assert after(page) == [f"{d} de 8:00 a 22:00" for d in ("Mañana, martes 22", "Miércoles 23", "Jueves 24")]
    assert page.get_by_text("Es el horario que publica COMAPA. No garantiza que llegue.").is_visible()


def test_later_today(visit):
    assert big(visit("2026-12-21T07:59", PALMAR)) == "Te toca hoy, lunes 21, de 8:00 a 22:00."


def test_a_turn_ends_on_the_minute(visit):
    assert big(visit("2026-12-21T22:00", PALMAR)) == "Te toca mañana, martes 22, de 8:00 a 22:00."


def test_tomorrow(visit):
    page = visit("2026-12-21T19:00", MIRADOR)
    assert big(page) == "Te toca mañana, martes 22, de 6:00 a 10:00."
    assert after(page) == ["Jueves 24 de 6:00 a 10:00", "Sábado 26 de 6:00 a 10:00", "Martes 29 de 6:00 a 10:00"]


@pytest.mark.parametrize("now, text", [
    ("2026-12-23T12:00", "Te toca hoy, miércoles 23, de 22:00 a 8:00 del jueves 24."),
    ("2026-12-23T23:00", "Hay agua programada ahora, hasta mañana, jueves 24, a las 8:00."),
    ("2026-12-24T01:00", "Hay agua programada ahora, hasta las 8:00."),
])
def test_across_midnight_is_one_turn(visit, now, text):
    page = visit(now, COLINAS)
    assert big(page) == text
    assert after(page)[0] == "Sábado 26 de 22:00 a 8:00 del domingo 27"


def test_round_the_clock_stops_where_the_data_stops(visit):
    page = visit("2026-12-29T12:00", "CORRIDA, COLONIA")
    assert big(page) == "Hay agua programada ahora, hasta mañana, miércoles 30, a la medianoche, por lo menos."
    assert after(page) == [f"Jueves 31 {NO_LIST}"]


def test_next_turn_could_fall_on_a_day_with_no_data(visit):
    page = visit("2026-12-30T10:00", S3, MORADA)  # the 31st is half loaded and doesn't list it
    assert big(page) == f"Hoy no hay más agua programada. Mañana, jueves 31 de diciembre. {NO_LIST}"


def test_a_missing_day_between_turns_is_shown(visit):
    page = visit("2026-12-21T19:00", MIRADOR, gone=["2026-12-23"], missing={"2026-12-23": "unread"})
    assert after(page)[:2] == [f"Miércoles 23 {UNREAD}", "Jueves 24 de 6:00 a 10:00"]
    assert page.locator("#cm-next a").first.get_attribute("href") == "https://tandeo.comapavictoria.gob.mx/"


def test_a_broken_row_is_not_a_day_without_water(visit):
    page = visit("2026-12-21T19:00", "CAÑÓN ROTO, COLONIA")
    assert big(page) == f"Hoy no hay más agua programada. Mañana, martes 22 de diciembre. {UNREAD}"
    assert after(page)[0] == "Miércoles 23 de 1:00 a 9:00"


def test_december_31_at_night(visit):
    page = visit("2026-12-31T20:00", PALMAR, missing=NO_JANUARY)
    assert big(page) == "Hay agua programada ahora, hasta las 22:00."
    assert after(page) == [f"Mañana, viernes 1 de enero {FIRST}", f"Sábado 2 de enero {NO_LIST}"]
    page = visit("2026-12-31T20:00", MIRADOR, missing=NO_JANUARY)
    assert big(page) == f"Hoy no hay más agua programada. Mañana, viernes 1 de enero. {FIRST}"
    assert after(page) == [f"Sábado 2 de enero {NO_LIST}"]


def test_nobody_drops_out_of_the_search_on_january_1(visit):
    page = visit("2027-01-01T09:00", missing=NO_JANUARY)  # the last list, the 31st, only has two colonias
    page.get_by_label("Escribe tu colonia").fill("alta vista")
    expect(page.locator("#cm-list button")).to_have_count(2)
    page.keyboard.press("Enter")
    page.keyboard.press("Enter")
    assert big(page) == f"Hoy, viernes 1 de enero. {FIRST}"


def test_january_1_without_a_january_list(visit):
    page = visit("2027-01-01T09:00", PALMAR, missing=NO_JANUARY, checked="2026-12-31T05:20:00")
    assert big(page) == f"Hoy, viernes 1 de enero. {FIRST}"
    assert after(page) == [f"Mañana, sábado 2 {NO_LIST}"]


@pytest.mark.parametrize("tz", ["Asia/Tokyo", "America/Los_Angeles"])
def test_visitor_in_another_time_zone(visit, tz):
    assert big(visit("2026-12-21T19:00", MIRADOR, tz=tz)) == "Te toca mañana, martes 22, de 6:00 a 10:00."
    assert big(visit("2026-12-21T09:15", PALMAR, tz=tz)) == "Hay agua programada ahora, hasta las 22:00."


def test_alta_vista_s3_asks_which_sector(visit):
    page = visit("2026-12-21T19:00")
    page.get_by_label("Escribe tu colonia").fill("ALTA vista s3")
    options = page.locator("#cm-list button")
    expect(options).to_have_count(2)
    assert [t.split("\n")[1] for t in options.all_inner_texts()] == [
        "Sector Alvaro Obregon Casa Morada. Le toca: mañana, sábado 26, miércoles 30",
        "Sector Alvaro Obregon Micros Azules. Le toca: jueves 24, lunes 28"]
    options.nth(1).click()
    assert big(page) == "Te toca el jueves 24, de 4:00 a 9:00."
    # The pickers follow, and so does a reload
    assert page.locator("#pa option:checked").inner_text() == "Alta Vista S-3, colonia (Alvaro Obregon Micros Azules)"
    assert page.locator("#tc").input_value() == page.locator("#hc").input_value() == page.locator("#pa").input_value()
    page.goto(page.url.split("#")[0])
    assert big(page) == "Te toca el jueves 24, de 4:00 a 9:00."


def test_search_ignores_accents_and_works_with_the_keyboard(visit):
    page = visit("2026-12-21T19:00")
    box = page.get_by_label("Escribe tu colonia")
    box.fill("canon")
    expect(page.locator("#cm-list button")).to_have_count(1)
    box.fill("MIRADÓR")
    expect(page.locator("#cm-list b")).to_have_text(["El Mirador, colonia", "Colinas del Mirador, fraccionamiento"])
    page.keyboard.press("ArrowDown")
    page.keyboard.press("ArrowDown")
    page.keyboard.press("ArrowUp")
    page.keyboard.press("Enter")
    assert page.locator("#cm-name").inner_text() == "El Mirador, colonia"
    page.keyboard.press("Tab")
    page.keyboard.press("Enter")  # Cambiar
    expect(box).to_be_focused()
    box.fill("zzz")
    expect(page.locator("#cm-note")).to_have_text("No encontramos esa colonia. Prueba con menos letras.")


def test_shared_link(visit):
    page = visit("2026-12-21T19:00", MIRADOR, link="#colonia=EL%20PALMAR%2C%20COLONIA&sector=ya%20cambi%C3%B3")
    assert page.locator("#cm-name").inner_text() == "El Palmar, colonia"  # sector changed: the name alone is enough
    assert "MIRADOR" in page.evaluate("localStorage.colonia")  # someone else's link doesn't replace mine
    page.evaluate("location.hash = 'fuentes'")
    assert page.locator("#cm-name").inner_text() == "El Palmar, colonia"
    page.evaluate("location.hash = 'colonia=ALTA VISTA S-3, COLONIA'")
    expect(page.locator("#cm-list button")).to_have_count(2)


def test_works_without_localstorage(visit):
    page = visit("2026-12-21T19:00", script="""Object.defineProperty(window, 'localStorage', {
        get() { throw new DOMException('blocked', 'SecurityError') } })""")
    page.get_by_label("Escribe tu colonia").fill("palmar")
    page.keyboard.press("Enter")
    assert big(page) == "Hay agua programada ahora, hasta las 22:00."
    assert "colonia=EL+PALMAR" in page.url


def test_answer_moves_on_while_the_page_is_open(visit):
    page = visit("2026-12-21T21:59", PALMAR)
    page.clock.set_fixed_time(datetime.fromisoformat("2026-12-21T22:01-06:00"))
    page.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
    assert big(page) == "Te toca mañana, martes 22, de 8:00 a 22:00."


def test_last_check_is_shown_in_victoria_time(visit):
    page = visit("2026-12-21T19:00", MIRADOR, tz="Asia/Tokyo")
    assert page.locator("#cm-checked").inner_text() == "Revisado por última vez: 21 de diciembre, 5:20 a. m."
    page = visit("2026-12-21T19:00", checked="2026-12-21T12:05:00")  # no colonia chosen yet
    assert page.locator("#cm-checked").inner_text() == "Revisado por última vez: 21 de diciembre, 12:05 p. m."


@pytest.mark.parametrize("now, late", [("2026-12-30T12:00", False), ("2026-12-30T12:01", True)])
def test_warning_after_48_hours(visit, now, late):
    page = visit(now, S3, MORADA, checked="2026-12-28T12:00:00")
    assert page.locator("#cm-stale").is_visible() is late
    # An old check can't say that COMAPA hasn't published the 31st
    assert big(page).endswith(UNREAD if late else NO_LIST)
    if late:
        assert page.locator("#cm-stale").inner_text() == (
            "Ojo: no hemos podido revisar el horario desde el 28 de diciembre. Puede haber cambiado. Revísalo en COMAPA.")


def test_the_1st_keeps_its_message_when_the_check_is_old(visit):
    page = visit("2027-01-01T09:00", PALMAR, missing=NO_JANUARY, checked="2026-12-29T05:20:00")
    assert big(page) == f"Hoy, viernes 1 de enero. {FIRST}"
    assert after(page) == [f"Mañana, sábado 2 {UNREAD}"]


def test_before_the_first_check_there_is_no_invented_time(visit):
    page = visit("2026-12-21T19:00", MIRADOR, checked="never")
    assert page.locator("#cm-checked").inner_text() == "Revisado por última vez: 20 de diciembre"


def test_fits_a_phone(visit):
    page = visit("2026-12-21T19:00", MIRADOR)
    assert page.evaluate("document.documentElement.scrollWidth") <= 390
    top = page.locator("#cm-big").bounding_box()
    assert top["y"] + top["height"] < 844  # no scrolling to read the answer


HITS = "window.hits = []; window.goatcounter = { count: (v) => hits.push(v) };"
PICKED = {"path": "eligio-colonia", "title": "eligio-colonia", "referrer": "", "event": True}
TANK = {"path": "uso-tinaco", "title": "uso-tinaco", "referrer": "", "event": True}


def pick(page, text):
    page.get_by_label("Escribe tu colonia").fill(text)
    page.locator("#cm-list button").first.click()


def test_events_are_sent_once_and_say_nothing_else(visit):
    page = visit("2026-12-21T19:00", script=HITS)
    pick(page, "palmar")
    page.click("#cm-change")
    pick(page, "el mirador")
    assert page.evaluate("hits") == [PICKED]
    page.fill("#tp", "7")
    page.select_option("#ts", "0")
    page.fill("#to", "4321")
    page.select_option("#tc", index=3)
    assert page.evaluate("hits") == [PICKED, TANK]


def test_a_saved_or_shared_colonia_is_not_a_pick(visit):
    assert visit("2026-12-21T19:00", MIRADOR, script=HITS).evaluate("hits") == []
    link = "#colonia=EL%20PALMAR%2C%20COLONIA&sector=3%2B500"
    assert visit("2026-12-21T19:00", script=HITS, link=link).evaluate("hits") == []


def test_an_event_waits_for_the_analytics_script(visit):
    page = visit("2026-12-21T19:00")  # the script hasn't loaded
    pick(page, "palmar")
    page.evaluate(HITS + "document.querySelector('script[data-goatcounter]').dispatchEvent(new Event('load'))")
    assert page.evaluate("hits") == [PICKED]
