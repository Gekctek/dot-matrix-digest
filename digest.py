"""Print the morning digest on demand."""
import traceback
import yaml
from sources import weather, news, sudoku, market, wordsearch, agenda
from renderer import layout
from printer.device import Printer
from ai import client as ai_client
from ai import filter as ai_filter
from ai import summarize as ai_summarize


def run(config_path: str = "config.yaml"):
    with open(config_path) as f:
        config = yaml.safe_load(f)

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

    if config.get("agenda", {}).get("enabled", True):
        section_safe("Today", lambda: layout.agenda_section(agenda.fetch(config.get("agenda", {}))))

    section_safe("Weather", lambda: layout.weather_section(weather.fetch(config.get("weather", {}))))

    def build_news():
        result = bytearray()
        news_sections = news.fetch(config.get("news", {}))
        for source_name, headlines in news_sections.items():
            if ai_conf.get("filter_news", True):
                headlines = ai_filter.filter_headlines(ai, headlines)
            else:
                headlines = headlines[:3]
            items = headlines
            if ai_conf.get("summarize_news", False):
                summary = ai_summarize.summarize_headlines(ai, headlines)
                if summary:
                    items = [summary] + headlines
            result += layout.section(source_name, items)
        return bytes(result)

    section_safe("News", build_news)

    if config.get("markets", {}).get("enabled", True):
        section_safe("Markets", lambda: layout.market_section(market.fetch(config.get("markets", {}))))

    if config.get("sudoku", {}).get("enabled", True):
        def build_puzzles():
            difficulty = config.get("sudoku", {}).get("difficulty", "medium")
            puzzle, _ = sudoku.generate(difficulty)
            ws = wordsearch.generate()
            return layout.puzzles_section(puzzle, difficulty, ws)
        section_safe("Puzzles", build_puzzles)

    out += layout.footer()

    printer.reset()
    printer.print_text(bytes(out).decode("ascii", errors="replace"))
    printer.feed(4)

    if errors:
        printer.write(layout.error_page(errors))


if __name__ == "__main__":
    run()
