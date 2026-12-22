# Agua Victoria

[![Tests](https://github.com/PalomoAn/agua-victoria/actions/workflows/tests.yml/badge.svg)](https://github.com/PalomoAn/agua-victoria/actions/workflows/tests.yml)

**Live: https://palomoan.github.io/agua-victoria/**

<img src="docs/phone.png" width="300" alt="The page on a phone: El Mirador's next turn is tomorrow, Tuesday 22, from 6:00 to 10:00, with the three turns after it">
<img src="docs/desktop.png" width="560" alt="The same page on a computer, with the month charts of El Mirador and El Palmar side by side">

Pick your colonia in Ciudad Victoria and the page tells you when the water is scheduled to come on next, and whether your tank will last until then. A scraper reads the city's rationing calendar (tandeo) three times a day to keep it current.

Independent project, not run by COMAPA. These are scheduled hours, not proof that water arrived.

## How it works

```
COMAPA's calendar -> scrape.py -> data/YYYY/*.csv -> build.py -> site/data/ -> GitHub Pages
```

A GitHub Action does all of it three times a day, in case GitHub delays or skips a run. If the scraper fails, the page stays up with the last good data and the run goes red.

## Run it on your computer

```bash
pip install -r requirements.txt pytest
playwright install chromium
pytest
python scrape.py --from 2026-12-14 --to 2026-12-16
python build.py
python -m http.server -d site
```

## Good to know

- **What updates daily:** the answer at the top ("¿Cuándo me toca el agua?"), the month chart, the tank calculator, the colonia ranking and the search. **What doesn't:** the map, the comparison by date, the dam, supply, marginalisation and rain sections. Those are a snapshot from December 2026.
- The page changes month once COMAPA has loaded at least 14 good days of it. Until then it keeps the old one, and says which.
- "Revisado por última vez" is the last complete check of this month, kept in `site/data/last_check.json`. A failed run doesn't move it, and after 48 hours the page shows a warning.
- From the 28th on, the scraper also tries days 2 to 7 of the next month. If those fail, the run still counts.
- **A missing day is not a day without water.** `site/data/turns.json` gives each one a reason (`first`, `no_list`, `partial`, `unread`) and the page says it. The reasons for days we asked for and didn't get are in `data/missing.json`.
- **Sharing a colonia:** `#colonia=EL MIRADOR, COLONIA&sector=MIRADOR`. The address bar has the link after you choose one. The analytics script only sends the path, so it never sees the colonia.
- **Analytics:** GoatCounter, no cookies. Besides the visit, it counts two events once per visit: `eligio-colonia` (picked one in the search at the top) and `uso-tinaco` (changed something in the tank calculator). Neither says which colonia or what was typed.
- **No 1st of the month.** The date code on COMAPA's page can't ask for it.
- The scraper uses the page like a visitor would. The API behind it needs a key that belongs to COMAPA's site, so this doesn't call it directly.
- A day is never saved if the row count doesn't match the page's own heading.
- A colonia listed under two sectors in one month gets one row per sector. If COMAPA ever moved a colonia to another sector mid-month, it would show as two rows with part of the hours each. From November 2025 to December 2026 that never happened.
- GitHub can run scheduled jobs late, and its servers might be blocked by COMAPA. If so, run `scrape.py` elsewhere and push `data/`.

## Files

| Path | What |
|---|---|
| `scrape.py` | Reads COMAPA's calendar, one CSV per day |
| `build.py` | Turns a month of days into one row per colonia, and the coming days into `turns.json` |
| `site/index.html`, `site/app.js` | The page and its charts |
| `site/turno.js` | "¿Cuándo me toca el agua?": the search and the answer |
| `site/visitas.js` | The two GoatCounter events |
| `site/style.css` | All the page's CSS |
| `site/dash.js` | Loads the data files and redraws |
| `tests/` | Run against a local copy of COMAPA's page behaviour, not the real site. `test_turno.py` opens the page with a fixed clock |

## Set it up

1. Create a **public** repo called `agua-victoria` and push these files to `main`. (Pages needs a paid plan for private repos.)
2. Settings > Pages > Source: **GitHub Actions**. Do this before the first run, or the deploy step fails.
3. Actions > Update calendar and page > **Run workflow**, without the backfill box. This tests the scraper on the rest of this month.
4. Check a few rows in `data/` against COMAPA's page. Then run it again with the backfill box ticked (30 to 45 minutes).

The page will be at `https://<user>.github.io/agua-victoria/`. For your own domain: Settings > Pages > Custom domain, plus a CNAME record pointing to `<user>.github.io`.

## Credits

Dam levels: CONAGUA through [conagua-presas](https://github.com/lapanquecita/conagua-presas) (MIT). Postal code areas: [mexico-geojson](https://github.com/open-mexico/mexico-geojson) (MIT). Marginalisation index: CONAPO 2020. Supply: state cost-benefit study for the second aqueduct line. Fonts: Pirata One and Barlow (SIL Open Font License). Charts: D3 (ISC).

## License

The code is under the [MIT license](LICENSE). That covers the code only, not:

- the elMyutant name and logos
- the third-party files, which keep their own licenses: see [THIRD_PARTY.md](THIRD_PARTY.md)
- the data, which comes from COMAPA, CONAGUA, CONAPO and the other sources listed on the page and in Credits
