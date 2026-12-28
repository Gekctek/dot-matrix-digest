"""Print the morning digest on demand."""
import traceback
import yaml
import tzsetup
from sources import weather, news, sudoku, market, agenda
from renderer import layout
from printer.device import Printer
from ai import client as ai_client
from ai import filter as ai_filter
from ai import summarize as ai_summarize


def run(config_path: str = "config.yaml"):
    with open(config_path) as f:
        config = yaml.safe_load(f)
    tzsetup.apply(config)

    printer = Printer(
        device=config["printer"]["device"],
        columns=config["printer"].get("columns", 80),
        encoding=config["printer"].get("encoding", "ascii"),
    )

    ai = ai_client.from_config(config)
    ai_conf = config.get("ai", {})

    errors = []
    out = bytearray()

    def section_safe(name, fn):
        """Run fn(), appending its output. On failure record error and add inline notice."""
        nonlocal out
        try:
            result = fn()
            if result:
                out += result
        except Exception as e:
            errors.append((name, traceback.format_exc()))
            print(f"[digest] ERROR in {name}: {e}")
            out += layout.section(f"{name} -- ERROR", [str(e)])

    out += layout.header("MORNING DIGEST")

    section_safe("Weather", lambda: layout.weather_section(weather.fetch(config.get("weather", {}))))

    if config.get("agenda", {}).get("enabled", True):
        section_safe("Today", lambda: layout.agenda_section(agenda.fetch(config.get("agenda", {}))))

    def build_news():
        result = bytearray()
        news_sections = news.fetch(config.get("news", {}))
        for source_name, headlines in news_sections.items():
            if ai_conf.get("filter_news", True):
                headlines = ai_filter.filter_headlines(ai, headlines)
            else:
                headlines = headlines[:3]
            summary = None
            if ai_conf.get("summarize_news", False):
                summary = ai_summarize.summarize_headlines(ai, headlines)
            result += layout.news_section(source_name, headlines, summary)
        return bytes(result)

    section_safe("News", build_news)

    def build_markets_sudoku():
        markets = puzzle = None
        difficulty = config.get("sudoku", {}).get("difficulty", "medium")
        if config.get("markets", {}).get("enabled", True):
            try:
                markets = market.fetch(config.get("markets", {}))
            except Exception as e:
                # They share a section, so don't let a market failure take the sudoku with it.
                errors.append(("Markets", traceback.format_exc()))
                print(f"[digest] ERROR in Markets: {e}")
                markets = {"error": str(e)}
        if config.get("sudoku", {}).get("enabled", True):
            puzzle, _ = sudoku.generate(difficulty)
        return layout.markets_sudoku_section(markets, puzzle, difficulty)

    section_safe("Markets / Sudoku", build_markets_sudoku)

    out += layout.footer()

    printer.reset()
    printer.write(bytes(out))
    printer.feed(4)

    if errors:
        printer.write(layout.error_page(errors))


if __name__ == "__main__":
    run()
