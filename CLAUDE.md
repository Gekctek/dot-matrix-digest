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
- **All sections are fault-isolated in `digest.py`.** The `section_safe()` helper catches exceptions per section, records them, and prints an inline error notice so the rest of the digest still comes out. A full error report prints after the footer.
- **Config is a single `config.yaml`.** No env vars, no `.env` files. `config.yaml` is committed, with blank API key fields: never commit a filled-in key. (`config.local.yaml` is gitignored, but nothing loads it.)
- **AI is always optional.** `ai/client.py` returns an `AIClient` whose `.enabled` is `False` when no key is set. All `ai/filter.py` and `ai/summarize.py` functions check this and return passthrough values.
- **Printer columns = 80.** All layout functions assume 80-column output. `COLS = 80` is defined in `layout.py`.

## Page layout

Order: header, Weather, Today, one section per news source, Markets + Sudoku, footer.

- **Weather** has five columns: condition, wind, sun, moon, labelled readings. Each is 7 text lines tall (text, picture, text) so tops and bottoms line up. Column widths are at the top of `weather_section` and must total 80.
- **The wind arrow points toward the compass direction on its label** (N is up), i.e. where the wind comes from. Under 2 km/h it shows "Calm" with still lines; with no known direction, "Variable" with an empty compass.
- **Today** and **Markets + Sudoku** use `_two_columns` (two 37-character halves). Markets and sudoku share one section, but a markets failure still prints the sudoku.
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
| News | `sources/news.py` + `sources/feeds.py` | RSS | No |
| Local news | `sources/ourmidland.py` | Midland Daily News homepage scrape (`type: ourmidland` feed entry; site blocks its RSS) | No |
| Markets | `sources/market.py` | Yahoo Finance via yfinance | No |
| Calendar | `sources/gcal.py` | Google Calendar API v3 | OAuth2 token |
| Tasks | `sources/gtasks.py` | Google Tasks API v1 | OAuth2 token |
| Sudoku | `sources/sudoku.py` | Generated locally | No |
| AI filtering | `ai/filter.py` | Anthropic Claude API | Optional |

## Google OAuth

- Credentials file: `credentials.json` (downloaded from Google Cloud Console, gitignored)
- Token file: `token.json` (generated by `python -m auth.google`, gitignored)
- Scopes: `calendar.readonly` + `tasks.readonly`
- Token auto-refreshes on expiry. If refresh fails, the section prints an error inline.
- One-time auth must be done on a machine with a browser, then `token.json` is copied to the Pi.

## Self-update

`main.py` runs `git fetch` + `git pull` + `pip install` before each morning digest. If the update fails it prints an error page but still runs the digest with the current code. Modules are already imported, so pulled code takes effect only after the service restarts.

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
