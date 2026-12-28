# dot-matrix-digest — Project Context for Claude

## What this is

A Python service that prints a personalized morning digest on an Epson LX-350 dot matrix printer. Runs on a Raspberry Pi (or any Linux box), fires at a scheduled time each morning, and exposes an HTTP endpoint to retrigger manually.

## Architecture

- **`main.py`** — entry point for the long-running service. Owns the scheduler, alert watcher, HTTP trigger server, and self-update logic.
- **`digest.py`** — builds and prints one digest. Called by `main.py` on schedule and by the HTTP trigger. Can also be run directly for one-shot testing.
- **`sources/`** — one module per data source. Each exposes a `fetch(config)` function returning structured data.
- **`renderer/`** — converts structured data to ESC/P bytes. `layout.py` has one function per section. `escp.py` has raw command constants. `weather_art.py` has the dot-bitmap generators for the condition pictures, wind (arrow, calm, unknown direction), sun and moon.
- **`printer/device.py`** — thin wrapper that writes bytes to the printer device path.
- **`ai/`** — optional Anthropic Claude integration. `client.py` returns a no-op client if no API key is set, so all callers work without checking.
- **`alerts/watcher.py`** — background thread that polls RSS feeds for keywords and fires a callback to print immediately.
- **`tzsetup.py`** — applies `schedule.timezone` to the process.
- **`auth/google.py`** — shared OAuth2 helper for Google Calendar and Tasks APIs.

## Key conventions

- **Printer output is bytes throughout.** All `layout.*` functions return `bytes`. The printer's `write()` method takes `bytes`, `print_text()` takes `str` and encodes it.
- **All sections are fault-isolated in `digest.py`.** The `section_safe()` helper catches exceptions per section, records them, and prints an inline error notice so the rest of the digest still comes out. A full error report prints on its own page after the digest.
- **Config is `config.yaml` with `config.local.yaml` merged on top** (`settings.load()`, which also applies the timezone). `config.yaml` is committed: never put a key in it. Secrets go in the gitignored `config.local.yaml`.
- **AI is always optional.** `ai/client.py` returns an `AIClient` whose `.enabled` is `False` when no key is set. The news page falls back to plain headlines and alerts print as they are, including when a request fails.
- **Printer columns = 80.** All layout functions assume 80-column output. `COLS = 80` is defined in `layout.py`.

## Page layout

Two 11" sheets: page 1 is the header, Weather, Today and Markets + Sudoku; page 2 is only news.

- **The news page** (`sources/news.py` gathers, `ai/editor.py` picks and writes, `layout.news_page` fits) pools every source; all areas compete and each story is labelled with its area. The AI scores each story (importance + effect on the reader, 0-10 each) and the code adds `news.weights` by area and sorts; the scores are logged. The top 6 are written in full, usually one more than fits; the layout prints stories in order while there is room and fills the rest with "Also today" headlines, up to `PAGE_LINES`. `news_state.json` (gitignored) holds the last week's printed stories and the current page, which reprints reuse for 3 hours.

- **Everything printed goes through `layout.pages()`**, including alerts and error pages. It sets the page length and ends with a form feed, so the paper always stops at the top of a sheet. Never end a job with loose line feeds: the next job takes wherever the paper stopped as its page top.
- Content longer than a sheet runs on to another one, skipping the last 3 lines at the perforation (`escp.PAGE_SETUP`).

- **Weather** has five columns: condition, wind, sun, moon, readings in words. Each is 7 text lines tall (text, picture, text) so tops and bottoms line up. Column widths are at the top of `weather_section` and must total 80.
- **The wind arrow points toward the compass direction on its label** (N is up), i.e. where the wind comes from. Under 2 km/h it shows "Calm" with still lines; with no known direction, "Variable" with an empty compass.
- **Page 1 is assembled by `layout.front_page`**: header and weather at the top, Markets + Sudoku pinned to the foot, and Today in between, cut to the lines available with a "+N more" note.
- **Today** uses `_two_columns` (two 37-character halves). **Markets + Sudoku** uses `_side_by_side`: the grid is a bitmap from `renderer/sudoku_art.py`, struck twice so its lines are solid, with the market lines sharing passes with it. Markets and sudoku share one section, but a markets failure still prints the sudoku.
- **`sudoku_section` and `sudoku_large`** are standalone puzzles that the digest itself doesn't use.
- **`docs/preview.png`** is a sample render for the README; replace it when the layout changes noticeably. Use made-up calendar and task entries, never real ones.

## Printer details

- **Model:** Epson LX-350
- **Protocol:** ESC/P (not ESC/POS — these are different)
- **Connection:** USB → `/dev/usb/lp0`
- **Encoding:** ASCII text. One exception: the pictures in the weather section are ESC * bit-image graphics (`layout._bands`), interleaved with the text using ESC J micro feeds (8-dot + 4-dot band per 1/6" text line) and unidirectional printing.
- **`Printer.write` passes ESC * graphics data through verbatim** and transliterates everything else to ASCII. Any new graphics must use ESC * with an 8-pin mode (one byte per column) or that parser needs extending.
- Writing directly to the device path is intentional — no CUPS, no lpr.

## Data sources and their APIs

| Source | Module | API | Key needed |
|--------|--------|-----|------------|
| Weather | `sources/weather.py` | wttr.in (default) or OpenWeatherMap | No / Optional |
| News | `sources/news.py` | RSS plus article pages | No |
| Local news | `sources/ourmidland.py` | Midland Daily News homepage scrape (`type: ourmidland` source; site blocks its RSS) | No |
| Markets | `sources/market.py` | Yahoo Finance via yfinance | No |
| Calendar | `sources/gcal.py` | Google Calendar API v3 | OAuth2 token |
| Tasks | `sources/gtasks.py` | Google Tasks API v1 | OAuth2 token |
| Sudoku | `sources/sudoku.py` | Generated locally | No |
| News editor | `ai/editor.py` | Anthropic Claude API, structured outputs, two requests per page | Optional |

## Google OAuth

- Credentials file: `credentials.json` (downloaded from Google Cloud Console, gitignored)
- Token file: `token.json` (generated by `python -m auth.google`, gitignored)
- Scopes: `calendar.readonly` + `tasks.readonly`
- Token auto-refreshes on expiry. If refresh fails, the section prints an error inline.
- One-time auth must be done on a machine with a browser, then `token.json` is copied to the Pi.

## Self-update

`main.py` runs `git fetch` + `git pull` + `pip install` before each morning digest. HTTP-triggered prints do the same.

After a successful update the process replaces itself (`os.execv`, same PID) with `main.py --print-now`, which loads the new code and prints the digest without checking for updates again. Before that, the new version must pass an import check. If installing or importing fails, `git reset --keep` returns to the previous commit, an error page prints, and the digest prints with the old code.

## HTTP trigger

A minimal `http.server`-based server listens on port 8080 (configurable). `GET /print` triggers a digest reprint in a background thread. A lock prevents double-printing if hit multiple times rapidly.

## Deployment

- Runs as a `systemd` service on the Pi — unit file at `deploy/dot-matrix-digest.service`
- Service user: `pi`, working directory: `/home/pi/dot-matrix-digest`
- Python venv at `venv/` inside the project directory
- Full setup instructions in `SETUP.md`

## What not to change without care

- The `section_safe()` pattern in `digest.py` — all new sections should go through it
- The bytes pipeline in `layout.py` — don't mix str and bytes returns
- `auth/google.py` scopes — adding scopes requires re-authorizing (new browser flow)
- The graphics timing in `weather_section` — each graphics line must advance exactly 36/216" (24 + 12) or the following text lines drift
- The printer reset sequence (`ESC @`) at the start of each print — LX-350 needs this or formatting carries over from the previous job

## Time

`tzsetup.apply(config)` sets the process timezone from `schedule.timezone`, so printed times and the schedule ignore the host clock's zone. All printed times are 24-hour.

## Units

Everything is metric: Celsius, km/h, km, hPa.
