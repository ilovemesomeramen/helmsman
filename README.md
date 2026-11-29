# FB2 Trainer – structured exam data

Practice exams for the Austrian **Befähigungsausweis Fahrtbereich 2 (FB2)**.
The FB2 theory exam has three parts, and all three are covered:

| Part | What | Here |
|---|---|---|
| Fragenkatalog | 74 multiple-choice questions | official pool of 1412 questions, sampled by the official quotas |
| Kartenarbeit | 16 + 4 (Segeln) chart tasks on chart MK 16 | 20 official OeSV sets + a generator for new sets |
| Gezeitenarbeit | 4 tide tasks with tide calendar "Punta Verde Mai 2019" | 20 official tasks + generator |

(Optional extra, not covered: Pyrotechnik. The practical exam is separate.)

The folder has three layers:

* the data, built from the official sources;
* reference generators and graders (standard-library Python);
* a local learning app (FastAPI + React, see "The app" below), currently
  covering the Fragenkatalog.

```
sources/                    original documents (never edited)
  kartenarbeit/             OeSV KA201-KA220 (with solutions), Deviationstabelle, Arbeitsblätter
  osm/                      OpenStreetMap coastline download (for land/water checks)
data/
  questions.json            all 1412 questions                   <- scripts/build.py
  groups.json               variant families + clusters           <- scripts/build.py
  images/                   figures of the 60 image questions    <- scripts/build.py
  chapters.json             chapter (Sachgebiet) metadata         (hand-written)
  exam_blueprints.json      question exam: quotas, pass rules     (hand-written)
  overrides.json            curated corrections                   (hand-written)
  charts/
    official_sets.json      the 20 official chart+tide sets, inputs + official answers
    chart_data.json         deviation table, moon phases, 39 landmarks, 17 light descriptions
    tide_curve.json         digitized tide calendar (8840 samples, 64 HW / 62 LW)
    coastline.json          simplified OSM coastline
    chart_blueprint.json    chart/tide exam: profiles, pass rules, tolerances, generator ranges (hand-written)
scripts/
  build.py, validate.py, exam.py          question pool (see below)
  charts/
    parse_official.py       KA PDFs -> official_sets.json
    build_chart_data.py     -> chart_data.json
    digitize_tides.py       tide calendar image -> tide_curve.json
    coastline.py            build / land-water tests
    nav.py, tides.py        solvers (rwK/MgK/deviation, fixes, current, wind triangle, beating; tides)
    verify_official.py      solver vs. the 20 official answer keys (residual report)
    chart_exam.py           generate / export official / print / grade chart+tide exams
    validate_charts.py      end-to-end checks (official keys + hundreds of generated exams)
```

## The app

A local learning app for the Fragenkatalog (chart work and tides follow):
dashboard, practice exams (start → exam → review → results) and practice by
chapter with spaced repetition.

One command, one terminal:

```sh
uv run run.py          # use the app → http://127.0.0.1:8000
uv run run.py dev      # develop      → http://127.0.0.1:5173 (hot reload)
```

`uv run run.py` installs the frontend dependencies on first start and
rebuilds the frontend whenever its sources changed, then serves the app.
Options:
* `--open` opens the browser.
* `--port 9000` changes the backend port.
* `--build` / `--no-build` force or skip the frontend build.

`uv run run.py dev` starts the backend with auto-reload and the Vite dev
server, which proxies `/api` and `/images` to the backend. Ctrl+C stops both.
On Linux, Vite also stops by itself if the launcher is killed.

Tests: `uv run pytest` (backend, uses a temporary database) and
`pnpm --dir frontend build` (type check + production build).

**Your progress** lives in `var/progress.db` (SQLite, git-ignored). Override
the location with `FB2_DB=/path/to/file.db`. The server only listens on
127.0.0.1.

**Architecture**

```
backend/fb2app/
  main.py      FastAPI routes; serves the built frontend with SPA fallback
  content.py   questions, groups, blueprints; loads scripts/exam.py in place (cached)
  srs.py       spaced-repetition rules (pure, unit-tested)
  db.py        SQLite: exams, cards (one per question family), attempts
  config.py    paths, DB location, clock (injectable for tests)
backend/tests/ pytest suite (fixed clock, temporary DB)
frontend/src/
  api.ts       typed API client
  styles.css   design tokens ("Logbuch") and components
  pages/       Dashboard, ExamIntro, ExamRunner, ExamResults, Practice, History
  components/  Shell (sidebar), Question (options, figure), Sparkline, icons
```

**Exams.** The server owns the answer key and the clock. Questions reach the
browser without their key, answers are saved on every click, a reload resumes
the exam, and it is submitted automatically when the time is up. Grading uses
the reference grader `scripts/exam.py` (all four options must be right, 75 %
overall, 50 % per chapter). Starting a new exam ends an open one without
grading.

**Spaced repetition** (`backend/fb2app/srs.py`). The unit of learning is a
question *family*, i.e. all rewordings of one question. A family that comes
due is asked with a random variant.

| Event | Effect |
|---|---|
| Practice: right and "sicher" | one level up (1–5), next review after 1 / 3 / 7 / 14 / 30 days |
| Practice: right but unsure / guessed | level stays, back in 2 days |
| Practice or exam: wrong | level 1, back tomorrow; already-seen families of the same cluster also come back tomorrow |
| Exam: right | no promotion (no confidence information); a new family enters level 1 |
| Exam: unanswered | no change |

"Sicher beherrscht" on the dashboard means level ≥ 3. A practice round never
contains two questions from the same cluster, and the blocking source error
D010271 is never asked.

**Keyboard.**
* Exam: `a`–`d` ticks an option, `←`/`→` moves between questions, `f` flags.
* Practice: `a`–`d` ticks, `s`/`u`/`g` sets confidence (sicher, unsicher,
  geraten), `Enter` checks the answer and moves on.

The ÖSV question collection may not be used commercially. Keep this
repository private: don't push it to a public remote.

## Commands

```sh
# question pool
uv run scripts/build.py                     # rebuild data/ from the PDF (~12 s)
uv run scripts/validate.py                  # must print "0 errors"
uv run scripts/exam.py generate --profile fb2_motor_segel --seed 7 --out exam.json
uv run scripts/exam.py print exam.json      # readable exam + answer key
uv run scripts/exam.py grade exam.json answers.json

# chart work + tides
uv run scripts/charts/chart_exam.py generate --profile ka_fb2_motor_segel --seed 7 --out ka.json
uv run scripts/charts/chart_exam.py official KA201 --out ka201.json   # an official set as exam
uv run scripts/charts/chart_exam.py print ka.json [--no-key]
uv run scripts/charts/chart_exam.py grade ka.json answers.json
uv run scripts/charts/validate_charts.py   # must print "0 errors"

# rebuild chart data from sources (in this order)
uv run scripts/charts/parse_official.py && uv run scripts/charts/build_chart_data.py \
  && uv run scripts/charts/digitize_tides.py && uv run scripts/charts/coastline.py build \
  && uv run scripts/charts/verify_official.py
```

`answers.json` for the question exam maps question id to the ticked
**original** option keys, e.g. `{"A010201A": ["b"], "C040502": ["b", "c"]}`.

## Part 1: Fragenkatalog (multiple choice)

### The official exam (what the sampler reproduces)

Source: JachtVO Anlage 10 as amended by BGBl. II Nr. 365/2020 (the PDF here is
a LexisNexis mirror of the BGBl text), which agrees with the OeSV sheet
*Theorieprüfung gemäß JachtVO* (2021). The earlier BGBl. II Nr. 205/2020 had
different quotas and is superseded. I did not check the current consolidated
version on RIS; if the OeSV changes its exam format, edit
`data/exam_blueprints.json`.

| Sachgebiet | A | B | C | D | E | F | M | S | Total | Time |
|---|---|---|---|---|---|---|---|---|---|---|
| `fb2_motor_segel` | 10 | 4 | 8 | 4 | 12 | 10 | 12 | 14 | **74** | 1½ h |
| `fb2_motor` | 10 | 4 | 8 | 4 | 12 | 10 | 12 | – | **60** | 1¼ h |
| `fb2_segel_erweiterung` | – | – | – | – | – | – | – | 14 | **14** | ¼ h |

* Each question has 4 options, **1 to 4 of them correct**.
* A question counts only if **every option is marked correctly**.
* Passed with **≥ 75 % overall and ≥ 50 % in every Sachgebiet**.
* Kartenarbeit (14 + 4 tasks) and Gezeitenarbeit (4 tasks) are separate exam
  parts and are **not** in this pool. The OeSV publishes them as separate PDFs
  (ka201–ka220).

## Data model

### Question id hierarchy

The official code encodes the whole hierarchy, e.g. `A010201B`:

| Field | Example | Meaning |
|---|---|---|
| `chapter` | `A` | Sachgebiet (A–F general, M motor, S sail) |
| `section` | `A01` | section within the chapter |
| `topic` | `A0102` | topic (here: Radeffekt) |
| `family` | `A010201` | **variant family**: the question without its variant letter |
| `variant` | `B` | rewording letter, `null` if the question has no variants |

### `questions.json`

```jsonc
{
  "id": "A010201B",            // official code, stable primary key
  "number": 5,                 // running number in the PDF
  "chapter": "A", "section": "A01", "topic": "A0102",
  "family": "A010201", "variant": "B",
  "cluster": "A010201",        // sibling cluster (see below)
  "question": "Welche Wirkung hat der Radeffekt?",
  "options": [ { "key": "a", "text": "…", "correct": false }, … ],   // always a-d
  "correct": ["b", "d"],
  "images": ["images/A020402.png"],   // paths relative to data/, usually empty
  "shuffle": true,             // false if the option order must be kept (figure labels 1-4)
  "fixes": [],                 // corrections applied from overrides.json, with reasons
  "issues": [],                // known source problems; severity "blocking" = excluded from exams
  "source": { "pdf_page": 3, "printed_page": 1 }
}
```

### Grouping: why there are two levels

Many questions are near-identical, and an exam should not show the same
question twice. There are two kinds:

1. **Variant families** (official): `A010201A/B/C` are rewordings of one
   question. 1412 questions form **1287 families**. Hard rule: at most one per
   exam.
2. **Sibling clusters** (computed + curated): different families that are the
   same template with one parameter flipped, e.g. right- vs left-handed
   propeller, MEZ/MESZ/WEZ, light characters Q/VQ/Fl/LFl, "which anchor is
   shown" with five different pictures. They share almost the same answer
   options, so seeing one gives away the other. A link is computed when two
   families are in the same topic and either have an identical question text
   (for example the five "which cloud is shown" pictures) or option sets that
   are ≥ 85 % similar. Curated links and unlinks live in `overrides.json`.
   The result is **1154 clusters** (100 with more than one family). Default: at most one per
   exam.

`groups.json` lists every family and cluster, plus the edges that formed each
cluster (score and computed/curated) so you can trace them.

### Sampling algorithm (`exam.py::generate_exam`)

For each chapter of the profile:

1. Drop questions with a `blocking` issue.
2. Visit the **families** in random order; for each family pick one variant at random.
3. Accept it unless its cluster or topic has hit its cap
   (`max_per_cluster` 1, `max_per_topic` 3 by default, in `exam_blueprints.json`).
4. Stop when the chapter quota is reached. If the caps make that impossible,
   the topic cap and then the cluster cap are relaxed; this is reported in
   `relaxed_limits` and doesn't happen with the current data.

Because families, not questions, are visited uniformly, a question with three
rewordings is not three times as likely. Options are shuffled per question
unless `shuffle` is false. An exam stores only ids and `option_order`, the
original keys in display order, so it stays small and can be re-graded.
Exams are reproducible from `seed`.

## Provenance and corrections

| File | Origin |
|---|---|
| `oesv_fragensammlung_fb2_v01a_230206.pdf` | [OeSV Fragensammlung FB 2](https://www.segelverband.at/fileadmin/user_upload/oesv-web/Dokumente-Website/Dokumente_-_Ausbildung/Dokumente_-_Pruefungswesen_Seefahrt/OeSV_Fragensammlung_FB1_bis_FB4/oesv_fragensammlung_fb2_1_0.pdf), version v01a-FB2+_230206 (07.02.2023), linked from [segelverband.at › Vor der Prüfung](https://www.segelverband.at/ausbildung/seefahrt/vor-der-pruefung/) |
| `jachtvo_anlage10_pruefung_bgbl_ii_365_2020.pdf` | JachtVO Anlage 10 (exam requirements), BGBl. II Nr. 365/2020 |
| `jachtvo_anlage7_lernzielkatalog_bgbl_ii_365_2020.pdf` | JachtVO Anlage 7 (Lernzielkatalog), for reference |
| `oesv_theoriepruefung_jachtvo_2021.pdf` | [OeSV: Theorieprüfung gemäß JachtVO](https://segelverband.at/fileadmin/user_upload/oesv-web/Dokumente-Website/Dokumente_-_Ausbildung/Dokumente_-_Pruefungswesen_Seefahrt/Unterlagen_Pruefung_Seefahrt/07_oesv_thp_jachtvo.pdf) (12.01.2021) |
| `kartenarbeit/ka2xx_res*.pdf` | OeSV practice chart sets KA201–KA220 with solutions, plus `oesv_deviationstabelle_0.pdf` and `oesv_ka_fb2_arbeitsblaetter_.pdf` (moon phases 2019, tide calendar), all linked from the page above |
| `osm/coastline_overpass_2026-11-29.json` | OpenStreetMap `natural=coastline` via Overpass, © OpenStreetMap contributors, ODbL |
| `OeSV_FB2_Fragensammlung.apkg.zip` | The Anki deck originally in this folder (built from the same PDF); used only as a cross-check |

The PDF is the single source of truth. Against the Anki deck, all 1412 answer
keys match. Texts also match, with whitespace preserved; the only differences
are symbol glyphs and line-break hyphens, which the Anki deck lost. The Anki
deck's "Bild" tags are keyword guesses: 8 tagged questions have no figure
(checked on the rendered pages), and the 60 figures extracted from the PDF are
complete, since the PDF has no vector drawings. `overrides.json` holds everything that deviates from the PDF:

* **glyph_map**: the embedded font maps √, Ω and α to wrong code points.
* **text_fixes**: stray `@` signs in B030201; Latin `a` used for the angle α
  in S030203–S030206.
* **family_overrides**: C090203D is filed under the wrong code; it belongs to
  family C090202.
* **known_issues**:
  * D010271: options a and c are identical, but only a is marked correct. It
    is unanswerable, so it is excluded from exams.
  * D010249 and E030106: duplicate wrong options, harmless.
* **cluster_links / cluster_unlinks**: manual corrections to the sibling
  clusters (e.g. the paraphrase pair A010102/A010103, and the identical
  picture question C090203/C090410 filed under two topics).

If you spot more duplicates or errors while learning, add them to
`overrides.json` and run build + validate again.

The question collection is © OeSV ("kommerzielle Nutzung nicht gestattet").
Keep this project for personal study.

## Part 2 + 3: Kartenarbeit and Gezeitenarbeit

### How the official chart exam works

All chart work is done on one paper chart, **MK 16 Rogoznica–Split** (Croatian
chart, provided at the exam; not in this repo), with the OeSV deviation table
and INT 1. Every set has the same five tasks; only the numbers change
(positions, landmarks, variation, courses, speeds, times, wind, current, tide
data). The tasks correspond 1:1 to the Lernzielkatalog K.2.M.1-14,
K.2.S.1-4 and G.2.1-4 (JachtVO Anlage 7):

| Task | Questions | Content |
|---|---|---|
| Aufgabe 1 | A1.01-07 | rwK/MgK to a waypoint, Loggeort, Logstand, distance, ETE, ETA |
| Aufgabe 2 | A2.08-12 | fix from 2 hand-bearing-compass bearings, rwK from MgK, draw course, cocked hat from 3 bearings, describe a light |
| Aufgabe 3 | A3.13-14 | KdW with leeway, deviation check on a transit |
| Aufgabe 4 | A4.15-16 | current from a DR offset, KüG with known current |
| Aufgabe 5 (Segeln) | A5.17-20 | apparent wind, KdW after tacking, ETE/ETA and log after beating to windward |
| Gezeiten | G1.01-04 | age of tide, next HW/LW times and heights, earliest entry over a bar |

Pass rules (Anlage 10 / OeSV): Kartenarbeit at least 75 % of all items AND at
least 50 % of the sail items; it fails anyway if the plotted result would put
the yacht in serious danger, which can't be graded automatically. Gezeiten at
least 75 %. Each item counts only if it is complete (e.g. both ETE and ETA).
Anlage 10 counts 14 general chart tasks, while the OeSV sheets number 16;
grading here uses the 16 + 4 items of the sheets.

### How the answer keys are made (and checked)

A solver (`nav.py`, `tides.py`) computes every answer. It reproduces all 20
official answer keys within print rounding (`verify_official.py`):

* Courses ≤ 0.4°, positions ≤ 0.14 nm, distances/log ≤ 0.11 nm, times ≤ 1 min,
  current ≤ 1.1° / 0.05 kn, apparent wind ≤ 0.2° / 0.05 kn.
* Tides: age 20/20, heights 20/20, HW/LW times ≤ 3 min, entry times ≤ 3 min.
* Conventions confirmed by this check:
  * The deviation table is interpolated linearly: by MgK for MgK→rwK, by mwK
    for rwK→MgK.
  * Hand-bearing bearings use variation only.
  * Apparent wind uses the boat's track through the water (KdW).
  * Age of tide: Spring-/Nippzeit within 2 days of the moon phase shifted by
    the Springverspätung, otherwise Mittzeit.
* Known quirks of the official sets. Each exam grades against the official
  value and shows a note:
  * KA207: the transit marks are only 0.3 nm apart, so the printed coordinates
    can't reproduce the official deviation (5°).
  * KA203, KA205, KA208, KA213, KA217: the required depth over the bar equals
    the HW height exactly, so "at high water" is also accepted for G1.04.
    The generator avoids this case.

The tide calendar is a picture of a curve, so `digitize_tides.py` reads it
pixel by pixel. That gives 1 pixel ≈ 5 min, 6 mm. Two calibration parameters
are fitted:
* a height scale, from the fact that all printed HW/LW are multiples of 0.1 m;
* a time offset (−4.8 min), from the 40 official HW/LW times.

The validator also checks the curve's shape, because the 20 official tasks
never touch the strip joins at 9, 17 and 25 May. It requires HW and LW to
alternate strictly, 4–9 h apart, with no jumps or gaps. Generated tide tasks
start at least 30 min away from any HW/LW.

### Generated sets

`chart_exam.py generate` builds a new set from the same templates. It draws:
* a variation (2–6° E/W);
* positions on water, at least 0.3 nm from land, with every leg at least
  0.15 nm clear of land (checked against the OSM coastline);
* landmarks in line of sight, with cut angles of at least 30°;
* error triangles of 0.25–1.3 nm, like the official ones;
* transits whose marks are at least 1.5 nm apart;
* a windward target inside the beating cone;
* a tide date and draft that are clear of borderline cases (age-of-tide
  boundaries, required height equal to a HW peak).

All ranges are taken from the 20 official sets (`chart_blueprint.json` →
`generation`). The answer key is computed from the values **as printed**
(rounded), so it is exactly what a student can work out from the sheet.
Only landmarks that appear in the official sets are used, and only lights
whose characteristic is given in an official answer are asked about.

### Grading and tolerances

The OeSV publishes no tolerances. The ones in `chart_blueprint.json` are
derived: the official residuals above plus normal plotting accuracy, e.g.
courses ±2°, positions ±0.2 nm, times ±3 min, tide times ±10 min. Three items
are **self-check** ("draw the course", "interpret the three bearings",
"describe the light"): the exam shows a reference answer, and the user marks
the item right or wrong. Answers can be given as numbers or in sheet notation
("43°23,9' N / 015°57,3' E", "308°/1,2 kn", "1 h 31 min", "14.05. 19:40").

An exam JSON contains the printed sheet (`parts` → `tasks` → `given` /
`questions` with typed `answer` specs) and the raw `scenario` with all
coordinates, so a GUI can also plot positions and lines on a map.
