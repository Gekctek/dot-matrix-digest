# dot-matrix-digest

A self-hosted morning digest that prints automatically on an Epson LX-350 dot matrix printer via Raspberry Pi. Tear it off with your coffee.

![Sample digest](docs/preview.png)

*Rendered from the printer data with sample content.*

## What it prints

Two 11" sheets: weather, agenda, markets and sudoku on the first, news on the second.

- **Weather** — condition, low-high, wind, UV, sunrise-sunset with day length, moon phase, "feels like" range, rain or snow chance with time or amount, how humid the air feels, and the pressure trend (or visibility when it is poor). Metric, with pictures printed as dot graphics
- **Today** — Google Calendar events and US holidays, with the next 3 days under "Coming up" (left) and Google Tasks due today or overdue (right)
- **News** — a full page of the stories that matter to you, picked and written up by Claude from local, state, national, world and science sources, each labelled with its area. Runners-up are listed under "Also today". Without an API key it prints plain headlines
- **Markets** — S&P 500, Dow, Nasdaq + personal watchlist incl. crypto (price, day %, week %, month %), beside the sudoku
- **Sudoku** — freshly generated puzzle, configurable difficulty
- **Breaking alerts** — watches RSS feeds for keywords, prints immediately when triggered (off by default)

## Requirements

- Python 3.10+
- Epson LX-350 (or any ESC/P dot matrix printer) connected via USB
- Raspberry Pi or any Linux machine
- Google account (Calendar + Tasks — optional but recommended)
- Anthropic API key (optional — enables the AI news page and alert condensing)
- OpenWeatherMap API key (optional — falls back to wttr.in which needs no key)

## Quick Start

```bash
git clone https://github.com/Gekctek/dot-matrix-digest.git
cd dot-matrix-digest
python3 -m venv venv
venv/bin/pip install -r requirements.txt
nano config.local.yaml      # your settings and API key; overrides config.yaml
venv/bin/python digest.py   # one-shot test print
```

To run it every morning on a Raspberry Pi, follow [SETUP.md](SETUP.md). It also covers the Google login and API key.

## Usage

**One-shot print:**
```bash
python digest.py
```

**Long-running service** (scheduled morning print + alert watcher + HTTP trigger):
```bash
python main.py
```

**Retrigger a print** from any device on the same network:
```
http://digest.local:8080/print
```

## Configuration

All settings live in `config.yaml`. Key sections:

```yaml
printer:
  device: /dev/usb/lp0
  columns: 80

schedule:
  morning_time: "07:00"
  timezone: "America/Detroit"   # all printed times and the schedule use this

weather:
  provider: wttr.in        # or openweathermap
  location: ""             # city or lat,lon; blank = detect from your IP

news:
  interests: |             # plain English: what you want, and what you never want
    I live in Midland, Michigan. Never include sports...
  sources:
    - name: Bridge Michigan
      scope: state         # local | state | national | world | science
      url: "https://bridgemi.com/feed/"

markets:
  watchlist:
    - symbol: BTC-USD
      name: Bitcoin

sudoku:
  difficulty: medium       # easy | medium | hard

ai:
  model: claude-sonnet-5-5   # the API key goes in config.local.yaml, see below

agenda:
  calendar:
    enabled: true
  tasks:
    enabled: true
```

## Project Structure

```
dot-matrix-digest/
├── main.py              # long-running service (scheduler + alerts + HTTP trigger)
├── digest.py            # one-shot morning print
├── config.yaml          # all settings
├── config.local.yaml    # your private overrides, e.g. the API key (not committed)
├── settings.py          # loads both config files
├── tzsetup.py           # applies schedule.timezone to the process
├── requirements.txt
├── ai/
│   ├── client.py        # Anthropic API wrapper (no-op if no key)
│   ├── editor.py        # picks and writes the news page
│   └── summarize.py     # condenses alerts
├── alerts/
│   └── watcher.py       # background RSS keyword watcher
├── auth/
│   └── google.py        # OAuth2 helper for Calendar + Tasks
├── deploy/
│   └── dot-matrix-digest.service  # systemd unit file
├── docs/
│   └── preview.png      # sample digest image
├── printer/
│   └── device.py        # writes ESC/P bytes to printer device
├── renderer/
│   ├── escp.py          # ESC/P command constants
│   ├── layout.py        # all section renderers
│   └── weather_art.py   # weather pictures (dot graphics)
└── sources/
    ├── agenda.py        # merges calendar + tasks
    ├── gcal.py          # Google Calendar
    ├── gtasks.py        # Google Tasks
    ├── market.py        # stock/index/crypto prices via yfinance
    ├── news.py          # gathers all news sources and builds the page
    ├── ourmidland.py    # Midland Daily News homepage scraper
    ├── sudoku.py        # puzzle generator
    └── weather.py       # weather fetcher
```

## AI Features

`config.yaml` is committed, so put your [Anthropic API key](https://platform.claude.com) in `config.local.yaml`, which is gitignored and overrides `config.yaml`:

```yaml
ai:
  api_key: "your key"
```

- **News page** — one request scores every headline worth printing, using `news.interests`, and `news.weights` adds points by area to set the order; a second writes them up from the full articles. Stories printed in the last week aren't repeated unless there's something new. Reprints within 3 hours reuse the same page
- **Alert condensing** — shortens breaking news alerts

Expect roughly 20,000 input and 4,000 output tokens per digest. If the AI is off or unavailable, the page falls back to unfiltered headlines (sports and entertainment sections are still left out).

## Error Handling

Sections that fail (API down, auth expired, network issue) print an inline error notice so the rest of the digest still comes through. A full error report with stack traces prints on its own page after the digest. The service never silently swallows failures.

## Pi Setup

See [SETUP.md](SETUP.md) for full step-by-step instructions covering:
- Flashing Raspberry Pi OS and SSH access
- Google OAuth one-time setup
- systemd service installation
- Printer permissions
- HTTP retrigger endpoint

## License

MIT
