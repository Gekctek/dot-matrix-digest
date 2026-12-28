# dot-matrix-digest

A self-hosted morning digest that prints automatically on an Epson LX-350 dot matrix printer via Raspberry Pi. Tear it off with your coffee.

![Sample digest](docs/preview.png)

*Rendered from the printer data with sample content.*

## What it prints

- **Weather** — condition, low-high, wind direction and speed, UV, sunrise-sunset with day length, moon phase, humidity, precipitation chance, pressure and visibility. Metric, with pictures printed as dot graphics
- **Today** — Google Calendar events (left) and Google Tasks due today or overdue (right)
- **News** — top stories, one section per configured source: RSS feeds, plus a scraper for the Midland Daily News. Optional AI filtering
- **Markets** — S&P 500, Dow, Nasdaq + personal watchlist incl. crypto (price, day %, week %), beside the sudoku
- **Sudoku** — freshly generated puzzle, configurable difficulty
- **Breaking alerts** — watches RSS feeds for keywords, prints immediately when triggered

## Requirements

- Python 3.10+
- Epson LX-350 (or any ESC/P dot matrix printer) connected via USB
- Raspberry Pi or any Linux machine
- Google account (Calendar + Tasks — optional but recommended)
- Anthropic API key (optional — enables AI news filtering and alert summarization)
- OpenWeatherMap API key (optional — falls back to wttr.in which needs no key)

## Quick Start

```bash
git clone https://github.com/Gekctek/dot-matrix-digest.git
cd dot-matrix-digest
python3 -m venv venv
venv/bin/pip install -r requirements.txt
nano config.yaml            # edit with your settings
venv/bin/python digest.py   # one-shot test print
```

For full Raspberry Pi setup including Google OAuth, systemd service, and SSH-free operation, see [SETUP.md](SETUP.md).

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
  rss_feeds:
    - url: "https://feeds.bbci.co.uk/news/rss.xml"
      name: News
      max_items: 5
    - type: ourmidland       # Midland Daily News (homepage scrape)
      name: Local
      max_items: 5

markets:
  watchlist:
    - symbol: BTC-USD
      name: Bitcoin

sudoku:
  difficulty: medium       # easy | medium | hard

ai:
  api_key: ""              # Anthropic key — leave blank to disable
  filter_news: true
  summarize_alerts: true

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
├── tzsetup.py           # applies schedule.timezone to the process
├── requirements.txt
├── ai/
│   ├── client.py        # Anthropic API wrapper (no-op if no key)
│   ├── filter.py        # AI news filtering
│   └── summarize.py     # AI summarization for news + alerts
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
    ├── feeds.py         # raw RSS fetcher
    ├── gcal.py          # Google Calendar
    ├── gtasks.py        # Google Tasks
    ├── market.py        # stock/index/crypto prices via yfinance
    ├── news.py          # news aggregator
    ├── ourmidland.py    # Midland Daily News homepage scraper
    ├── sudoku.py        # puzzle generator
    └── weather.py       # weather fetcher
```

## AI Features

All AI features are optional. Set `ai.api_key` in `config.yaml` to an [Anthropic API key](https://console.anthropic.com) to enable:

- **News filtering** — picks the most newsworthy, distinct headlines from each feed
- **News summarization** — optional paragraph summary before headlines
- **Alert condensing** — shortens breaking news alerts to fit cleanly on the page

Without a key everything works normally — news prints the first 5 stories from each source, alerts print as-is.

## Error Handling

Sections that fail (API down, auth expired, network issue) print an inline error notice so the rest of the digest still comes through. A full error report with stack traces prints after the digest footer. The service never silently swallows failures.

## Pi Setup

See [SETUP.md](SETUP.md) for full step-by-step instructions covering:
- Flashing Raspberry Pi OS and SSH access
- Google OAuth one-time setup
- systemd service installation
- Printer permissions
- HTTP retrigger endpoint

## License

MIT
