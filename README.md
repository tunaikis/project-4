# Met Museum Islamic Art Data Pipeline

This project downloads the open collection data of The Metropolitan Museum of Art (503,713 rows,
54 columns), cleans it entirely with code in 17 steps, loads it into a SQLite database and shows
it on a web dashboard.

**dirty CSV → cleaning → Parquet → SQLite → web pages + Telegram notifications**

The web pages and code comments are in Turkish.

## Setup

Python 3.11 or newer is required.

```
python -m venv .venv
.venv\Scripts\activate          # Windows (macOS/Linux: source .venv/bin/activate)
pip install -r requirements.txt
```

## Usage

```
python run_pipeline.py          # download → clean → load → report
streamlit run app/Home.py       # web pages
python run_pipeline.py --update # get updates from the Met API and run the alert rules
python -m pytest                # tests
```

The first run downloads a 341 MB file; later runs skip the download. Cleaning needs a few GB of
free memory.

**If the download fails:** download `MetObjects.csv` manually from
<https://github.com/metmuseum/openaccess>, put it in the `data/raw/` folder and run the command
again.

## Telegram (optional)

Copy `.env.example` to `.env` and fill in `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID`. The `.env`
file is not committed to git. Without these settings, notifications appear only on the web page.

## Where are the grading criteria met?

| Criterion | Where |
|---|---|
| The whole pipeline runs with code, in one command | `run_pipeline.py` |
| Cleaning report | `CLEANING_REPORT.md` (generated automatically by `src/report.py`) |
| Graphical interface | `app/` (Streamlit, 6 pages) |
| Library functions instead of loops | `src/cleaning/parsers.py`, `src/cleaning/steps.py` |
| Variety of dirty data | 17 steps: Hijri dates, century expressions, fractional inches, broken artist IDs... |
| Visualization | `app/pages/4_Dashboard.py` (Plotly) |
| Bonus: pipeline web page | Ham Veri (Raw Data), Temizlik Adımları (Cleaning Steps) and Veritabanı (Database) pages |
| Bonus: Parquet | `src/clean.py` writes it; a separate script, `src/load.py`, reads only the columns and rows it needs |

The loops that remain in the code do not process data rows. They are for network requests (the API
returns one artwork per request), calling the step functions in order, and drawing interface cards.
Each one has a comment explaining it.

## Project structure

```
run_pipeline.py        runs everything in one command
db/schema.sql          database schema
src/
  config.py            paths and constants
  download.py          downloads the raw CSV
  explore.py           summarizes the raw data for exploration
  clean.py             Script 1: CSV → cleaning → Parquet + log
  load.py              Script 2: Parquet → SQLite
  report.py            generates the cleaning report
  update.py            Met API updates
  alerts.py            alert rules
  notifier.py          database + Telegram notifications
  cleaning/
    parsers.py         date, country, material and dimension parsers
    steps.py           the 17 cleaning steps
    logger.py          step logs
app/                   web pages
tests/                 pytest tests
data/                  raw data, Parquet and database (not committed to git)
```

A full run resets the database to the state of the CSV. Running `--update` afterwards fetches the
changes made since then. Rules, notifications and run history are kept.

## Team

This project is the joint work of a team of 5:

- [@tunaikis](https://github.com/tunaikis)
- [@duruzky](https://github.com/duruzky)
- [@emccelik-hue](https://github.com/emccelik-hue)
- [@elzixq](https://github.com/elzixq)
- [@celiknehir](https://github.com/celiknehir)

Because we worked on the same computer, we uploaded all files to GitHub from one account, in a
single upload. For this reason, the commit history does not show individual contributions. See
[contributions/](contributions/) for who did what.

Data: The Metropolitan Museum of Art Open Access, CC0.
