# Helmsman

> [!WARNING]
> **This is AI slop.** Almost all of this code was generated with an AI
> assistant and has not been properly reviewed, cleaned up or fleshed out.
> It's a personal learning tool, not a finished product: expect rough edges
> and bugs.

Sailing learning tools. For now: a local learning app for the theory exam of
the Austrian **Befähigungsausweis Fahrtbereich 2 (FB2)**, with practice exams,
practice by chapter with spaced repetition, the full question catalogue,
statistics, and a "Lichter & Signale" module.

## Requirements

- [uv](https://docs.astral.sh/uv/) (installs Python ≥ 3.11 and the backend
  dependencies for you)
- [Node.js](https://nodejs.org) 22.12 or newer, plus
  [pnpm](https://pnpm.io) (npm works too)

## Run it

```sh
git clone https://github.com/ilovemesomeramen/helmsman.git
cd helmsman
uv run run.py --open
```

The first start installs the frontend dependencies and builds the frontend,
then serves the app on http://127.0.0.1:8000.

Options:

| Command | What it does |
|---|---|
| `uv run run.py` | serve the app on http://127.0.0.1:8000 |
| `uv run run.py dev` | development mode with hot reload on http://127.0.0.1:5173 |
| `--open` | open the browser |
| `--port 9000` | use a different backend port |
| `--build` / `--no-build` | always / never rebuild the frontend |

Your progress is saved locally in `var/progress.db` (git-ignored). To use a
different file, set `FB2_DB=/path/to/file.db`. The server only listens on
127.0.0.1.

## Tests

```sh
uv run pytest            # backend
pnpm --dir frontend test # frontend
```

The scripts in `scripts/` rebuild `data/` from the official ÖSV documents.
Those documents aren't in this repository, so the scripts won't run from a
fresh clone. The app doesn't need them.

## Sources

The questions and exam material come from publicly available documents. This
is a non-commercial project.

- **Questions** (`data/questions.json`, `data/images/`): ÖSV
  [Fragensammlung FB 2](https://www.segelverband.at/fileadmin/user_upload/oesv-web/Dokumente-Website/Dokumente_-_Ausbildung/Dokumente_-_Pruefungswesen_Seefahrt/OeSV_Fragensammlung_FB1_bis_FB4/oesv_fragensammlung_fb2_1_0.pdf),
  version v01a-FB2+_230206, © Österreichischer Segel-Verband, linked from
  [segelverband.at › Vor der Prüfung](https://www.segelverband.at/ausbildung/seefahrt/vor-der-pruefung/).
- **Chart and tide exercises** (`data/charts/`): ÖSV practice sets KA201–KA220
  with solutions, the ÖSV deviation table and work sheets, from the same page.
- **Exam format** (`data/exam_blueprints.json`): JachtVO Anlage 10, BGBl. II
  Nr. 365/2020, and the ÖSV sheet
  [Theorieprüfung gemäß JachtVO](https://segelverband.at/fileadmin/user_upload/oesv-web/Dokumente-Website/Dokumente_-_Ausbildung/Dokumente_-_Pruefungswesen_Seefahrt/Unterlagen_Pruefung_Seefahrt/07_oesv_thp_jachtvo.pdf).
- **Lights & signals** (`data/lights/`): every item cites its own source. They
  are mainly the [KVR](https://www.gesetze-im-internet.de/seestro_1972/) and
  [SeeSchStrO Anlage I](https://www.gesetze-im-internet.de/seeschstro_1971/anlage_i.html)
  (snapshots in `sources/kvr/` and `sources/seeschstro/`), the International
  Code of Signals, NGA Pub. 102 (`sources/ics/`),
  [IALA R1001](https://www.iala.int/) and R0110, and NOAA U.S. Chart No. 1.
- **Coastline** (`data/charts/coastline.json`, `sources/osm/`): © OpenStreetMap
  contributors, [ODbL](https://www.openstreetmap.org/copyright).

## License

The code is © 2026 Lukas Erlbacher, licensed under the
[GNU General Public License v3.0](LICENSE).

The GPL covers only this project's own work. Third-party material keeps its
own terms:

- ÖSV questions, figures and chart exercises (`data/questions.json`,
  `data/images/`, `data/charts/official_sets.json`) remain © Österreichischer
  Segel-Verband. They are included for non-commercial learning only, and
  commercial use is not permitted.
- Coastline data (`data/charts/coastline.json`, `sources/osm/`) is © OpenStreetMap
  contributors under the [ODbL](https://opendatacommons.org/licenses/odbl/).
- Law texts and NGA Pub. 102 in `sources/` are official or public-domain texts.
