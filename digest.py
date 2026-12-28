"""Print the morning digest on demand."""
import traceback
import settings
from sources import weather, news, sudoku, market, agenda
from renderer import layout
from printer.device import Printer
from ai import client as ai_client


def run(config_path: str = "config.yaml"):
    config = settings.load(config_path)

    printer = Printer(
        device=config["printer"]["device"],
        columns=config["printer"].get("columns", 80),
        encoding=config["printer"].get("encoding", "ascii"),
    )

    ai = ai_client.from_config(config)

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

    # Page 1: everything but the news.
    out += layout.header("MORNING DIGEST")

    section_safe("Weather", lambda: layout.weather_section(weather.fetch(config.get("weather", {}))))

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

    top, out = out, bytearray()
    section_safe("Markets / Sudoku", build_markets_sudoku)
    bottom, out = out, bytearray()

    # Markets and sudoku sit at the foot of the page; the agenda gets whatever is between.
    def build_agenda(lines):
        nonlocal out
        if config.get("agenda", {}).get("enabled", True):
            section_safe("Today", lambda: layout.agenda_section(agenda.fetch(config.get("agenda", {})), lines))
        middle, out = bytes(out), bytearray()
        return middle

    front_page = layout.front_page(bytes(top), bytes(bottom), build_agenda)

    # Page 2: news only.
    printed_stories = []

    def build_news():
        page, stories = layout.news_page(news.build(config.get("news", {}), ai))
        printed_stories.extend(stories)
        return page

    section_safe("News", build_news)

    printer.reset()
    printer.write(layout.pages(front_page, out))

    if ai.enabled and printed_stories:
        news.remember(printed_stories)

    if errors:
        printer.write(layout.error_page(errors))


if __name__ == "__main__":
    run()
