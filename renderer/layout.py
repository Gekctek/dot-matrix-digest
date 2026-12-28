import textwrap
from datetime import datetime
from printer.device import to_ascii
from renderer import escp, weather_art


COLS = 80


def divider(char: str = "-") -> bytes:
    return (char * COLS + "\n").encode()


def pages(*contents: bytes) -> bytes:
    """Lay out each non-empty item on its own sheet, ending at the top of a fresh one.

    Everything we print goes through this, so the paper always stops on a page boundary
    and the next job starts lined up with the perforations. Trailing newlines are dropped so
    a full sheet can't roll over by itself and then get fed past a blank one. The carriage
    return makes the last line print like any other, not as part of the form feed.
    """
    return escp.PAGE_SETUP + b"".join(
        bytes(c).rstrip(b"\n") + escp.CR + escp.FORM_FEED for c in contents if c)


def header(title: str, date: datetime = None) -> bytes:
    date = date or datetime.now()
    date_str = date.strftime("%A, %B %d, %Y  %H:%M")
    # The blank line takes up any slack in the paper, which can otherwise swallow part of
    # the first line feed and print the date over the title.
    out = bytearray(b"\n")
    out += escp.BOLD_ON
    out += escp.DOUBLE_WIDTH_ON
    out += title.center(COLS // 2).encode()
    out += b"\n"
    out += escp.DOUBLE_WIDTH_OFF
    out += escp.BOLD_OFF
    out += _centered(date_str, COLS)
    out += b"\n"
    out += divider("=")
    return bytes(out)


def section(title: str, items: list[str]) -> bytes:
    out = bytearray()
    out += b"\n"
    out += escp.BOLD_ON
    out += f"[ {title.upper()} ]\n".encode()
    out += escp.BOLD_OFF
    out += divider()
    for item in items:
        wrapped = textwrap.fill(item, width=COLS - 2, initial_indent="  ", subsequent_indent="    ")
        out += wrapped.encode()
        out += b"\n"
    return bytes(out)


PAGE_LINES = 62  # 66 on an 11-inch sheet, less the 3-line bottom margin and one spare


def news_page(news: dict) -> tuple[bytes, list[dict]]:
    """One sheet of news. Returns the page and the stories that were printed in full.

    `news` is what sources.news.build() returns. Stories print in order while they fit;
    whatever is left over joins the runners-up in "Also today", which fills the remainder.
    """
    ALSO_LINES = 7   # kept free for "Also today": blank line, heading and at least 5 headlines
    TAG = max(len(s) for s in ("LOCAL", "STATE", "NATIONAL", "SCIENCE", "WORLD")) + 2

    note = textwrap.wrap(to_ascii(news.get("note", "")), COLS - 2)
    room = PAGE_LINES - 3 - (len(note) + 1 if note else 0)
    if news["also"]:
        room -= ALSO_LINES

    lines, printed, left_over = [], [], []
    for story in news["stories"]:
        block = [[(line, True)] for line in
                 textwrap.wrap(to_ascii(f"[{story['scope']}] {story['headline']}"), COLS)]
        body = to_ascii(f"{story['body']} ({story['source']})".strip())
        block += [[("  " + line, False)] for line in textwrap.wrap(body, COLS - 2)]
        if lines:
            block.insert(0, [])
        if len(lines) + len(block) <= room:
            lines += block
            printed.append(story)
        else:
            left_over.append(story)

    if news["also"]:
        room += ALSO_LINES
        spare = room - len(lines) - 2
        lines += [[], [("Also today", True)]]
        for story in (left_over + news["also"])[:spare]:
            # The AI has already shortened these (editor.HEADLINE_CHARS); this is a safety net.
            headline = textwrap.shorten(to_ascii(story["headline"]), COLS - 2 - TAG, placeholder="")
            lines.append([(f"  {story['scope']:<{TAG}}{headline}", False)])

    if note:
        lines += [[]] + [[("  " + line, False)] for line in note]

    out = bytearray(b"\n" + escp.BOLD_ON + b"[ NEWS ]\n" + escp.BOLD_OFF + divider())
    for line in lines:
        out += _segs(line) + b"\n"
    return bytes(out), printed


def _segs(parts: list[tuple[str, bool]]) -> bytes:
    """Encode (text, bold) pieces, emitting ESC/P bold codes only where bold changes."""
    out = bytearray()
    bold = False
    for text, b in parts:
        if not text:
            continue
        if b != bold:
            out += escp.BOLD_ON if b else escp.BOLD_OFF
            bold = b
        out += text.encode()
    if bold:
        out += escp.BOLD_OFF
    return bytes(out)


def _centered(text: str, width: int, bold: bool = False) -> bytes:
    """Text centred in `width` characters, to the half character.

    Odd leftovers can't be split with spaces, so a blank half-character graphic goes on
    each side. Pictures are centred to the dot, and this keeps their labels in line.
    """
    left = width - len(text)
    half = escp.bit_image(bytes(escp.GRAPHICS_DPI_X // 20)) if left % 2 else b""
    pad = b" " * (left // 2)
    return pad + half + _segs([(text, bold)]) + half + pad


HALF = 37  # half-page column width: 2 + 37 + 4 + 37 = 80
GAP = 4


def _two_columns(left: list, right: list) -> bytes:
    """Join two lists of segment-lines (see _segs) side by side across the page."""
    def width(parts):
        return sum(len(t) for t, _ in parts)

    out = bytearray()
    for i in range(max(len(left), len(right))):
        l = left[i] if i < len(left) else []
        r = right[i] if i < len(right) else []
        line = [("  ", False)] + l + [(" " * (HALF - width(l) + GAP), False)] + r
        out += _segs(line).rstrip() + b"\n"
    return bytes(out)


def _graphic_dots(text_lines: int) -> tuple[int, int]:
    """(width, height) in printer dots of a square graphic `text_lines` lines tall."""
    rows = text_lines * escp.DOTS_PER_TEXT_LINE
    return round(rows / escp.GRAPHICS_DPI_Y * escp.GRAPHICS_DPI_X), rows


def _bands(bitmap: list[list[bool]], col_chars: int) -> list[tuple[bytes, bytes]]:
    """Split a bitmap into ESC/P (8-row, 4-row) bands, one pair per text line.

    Each band exactly fills a column `col_chars` characters wide (10 cpi), so whatever
    follows it on the line stays aligned. The inked part is what gets centred, not the
    canvas, so a lopsided drawing still sits in the middle of the column.
    """
    total = col_chars * escp.GRAPHICS_DPI_X // 10
    inked = [c for c in range(len(bitmap[0])) if any(row[c] for row in bitmap)] or [0]
    bitmap = [row[inked[0]:inked[-1] + 1] for row in bitmap]
    width = len(bitmap[0])
    pad = (total - width) // 2

    def band(top: int, height: int) -> bytes:
        cols = bytearray(total)
        for c in range(width):
            for k in range(height):
                if bitmap[top + k][c]:
                    cols[pad + c] |= 0x80 >> k
        return escp.bit_image(bytes(cols))

    return [(band(t, 8), band(t + 8, 4)) for t in range(0, len(bitmap), escp.DOTS_PER_TEXT_LINE)]


def _temp_range(low: int, high: int) -> str:
    """'30-35C', or '-8 to -3C' when a minus sign would make the dash ambiguous."""
    return f"{low} to {high}C" if low < 0 or high < 0 else f"{low}-{high}C"


def _sun_range(sunrise: str, sunset: str) -> list[str]:
    """['07:58-16:59', '(9h 01m)']; no day length if either time is missing."""
    text = f"{sunrise}-{sunset}"
    try:
        length = datetime.strptime(sunset, "%H:%M") - datetime.strptime(sunrise, "%H:%M")
    except ValueError:
        return [text]
    minutes = length.seconds // 60
    return [text, f"({minutes // 60}h {minutes % 60:02d}m)"]


def weather_section(data: dict) -> bytes:
    """Five columns: condition, wind, sun, moon, labelled readings.

    A column is a list of lines; each line is either text or an (upper, lower) pair of
    graphics bands from _bands(). All the text is bold so it is as dark as the pictures.
    """
    if "error" in data:
        return section("Weather", [f"Unavailable: {data['error']}"])

    # 2 + ICON 16 + 1 + WIND 10 + 1 + SUN 15 + 1 + MOON 12 + 4 + DATA 18 = 80
    ICON, WIND, SUN, MOON, DATA = 16, 10, 15, 12, 18
    # Every column is 7 lines tall so their tops and bottoms line up: a line of text, a
    # picture and a line of text (the sun has a shorter picture and two lines under it).
    PICTURE_LINES, SUN_LINES = 5, 4

    # Condition name (wrapped if long), picture, low-high temperature.
    picture_w, picture_h = _graphic_dots(PICTURE_LINES)
    condition = textwrap.wrap(data.get("description", "").strip(), ICON) or [""]
    condition += _bands(weather_art.condition_bitmap(
        data.get("condition_key", "cloudy"), picture_h, picture_w / weather_art.CANVAS_H), ICON)
    if data.get("temp_low") is not None and data.get("temp_high") is not None:
        condition.append(_temp_range(data["temp_low"], data["temp_high"]))

    # Direction the wind comes from, compass arrow pointing to it, speed. Below 2 km/h
    # (Beaufort 0) there is no meaningful direction, so show still lines instead.
    speed = data.get("wind_speed")
    wind_dir = data.get("wind_dir", "")
    arrow = weather_art.wind_bitmap(wind_dir, picture_w, picture_h)
    if speed is not None and speed < 2:
        wind_dir, arrow = "Calm", weather_art.calm_bitmap(picture_w, picture_h)
    elif arrow is None:
        wind_dir, arrow = "Variable", weather_art.compass_bitmap(picture_w, picture_h)
    wind = [wind_dir]
    wind += _bands(arrow, WIND)
    wind.append(f"{speed if speed is not None else '?'} km/h")

    # UV, sun, sunrise-sunset, day length.
    uv = data.get("uv_index")
    sun = [f"UV {uv} {_uv_label(uv)}" if uv is not None else ""]
    sun_w, sun_h = _graphic_dots(SUN_LINES)
    margin = 2  # dots above and below, so the rays don't touch the text
    empty = [[False] * sun_w] * margin
    sun += _bands(empty + weather_art.sun_bitmap(sun_w, sun_h - 2 * margin) + empty, SUN)
    sun += _sun_range(data.get("sunrise", "?"), data.get("sunset", "?"))

    # Labelled readings, one every other line.
    readings = [("Humidity", f"{data.get('humidity', '?')}%")]
    if data.get("precip_chance") is not None:
        readings.append(("Precip", f"{data['precip_chance']}%"))
    readings += [("Pressure", f"{data.get('pressure', '?')} hPa"),
                 ("Visibility", f"{data.get('visibility', '?')} km")]

    details = []
    for reading in readings:
        details += [": ".join(reading), ""]
    details.pop()

    # Phase name split around the moon: "Waning" above, "Gibbous" below.
    above, _, below = data.get("moon", "").partition(" ")
    moon = [above]
    if data.get("moon_fraction") is not None:
        margin = 5  # dots above and below, so the disc is no bigger than its neighbours
        disc_h = picture_h - 2 * margin
        disc_w = round(disc_h * escp.GRAPHICS_DPI_X / escp.GRAPHICS_DPI_Y)
        empty = [[False] * disc_w] * margin
        moon += _bands(empty + weather_art.moon_bitmap(data["moon_fraction"], disc_w, disc_h) + empty, MOON)
    else:
        moon += [""] * PICTURE_LINES
    moon.append(below)

    columns = [(2, condition, ICON), (1, wind, WIND), (1, sun, SUN), (1, moon, MOON),
               (4, details, DATA)]

    out = bytearray()
    out += b"\n"
    out += escp.BOLD_ON
    out += b"[ WEATHER ]\n"
    out += escp.BOLD_OFF
    out += divider()

    # Every line advances exactly 36/216" (one text line). Lines with graphics print in
    # two passes: text + top 8 dot rows, then the bottom 4 dot rows.
    out += escp.UNIDIRECTIONAL_ON
    height = max(len(lines) for _, lines, _ in columns)
    # Centre anything shorter, e.g. when a long condition name wraps.
    columns = [(gap, [""] * ((height - len(lines)) // 2) + lines, width)
               for gap, lines, width in columns]
    for i in range(height):
        upper, lower = bytearray(), bytearray()
        has_graphics = False
        for gap, lines, width in columns:
            upper += b" " * gap
            lower += b" " * gap
            cell = lines[i] if i < len(lines) else ""
            if isinstance(cell, tuple):
                has_graphics = True
                upper += cell[0]
                lower += cell[1]
                continue
            if width == DATA:   # the readings line up on the left
                upper += _segs([(cell.ljust(width), True)])
            else:
                upper += _centered(cell, width, bold=True)
            lower += b" " * width
        if has_graphics:
            out += upper + escp.micro_feed(24) + lower + escp.micro_feed(12)
        else:
            out += upper.rstrip() + b"\n"
    out += escp.UNIDIRECTIONAL_OFF

    return bytes(out)


def agenda_section(items: list[dict]) -> bytes:
    """Calendar events (left) and tasks (right) side by side."""
    def wrap(text, prefix):
        lines = textwrap.wrap(text, HALF - len(prefix)) or [""]
        return [[(prefix if i == 0 else " " * len(prefix), False), (line, False)]
                for i, line in enumerate(lines)]

    events = [[("Calendar", True)]]
    tasks = [[("Tasks", True)]]

    # Name and time only, 24-hour clock. Google Tasks has no due *time* (the API only
    # stores the date), so tasks show "Today" -- or "Overdue" if they slipped.
    SLOT = 9  # "All day" / "Overdue" + 2 spaces
    for item in items:
        if item["type"] == "event":
            if item.get("allday"):
                when = "All day"
            elif item.get("time"):
                when = item["time"].strftime("%H:%M")
            else:
                when = ""
            events += wrap(item["title"], f"{when:<{SLOT}}")

        elif item["type"] == "task":
            when = "Overdue" if item.get("overdue") else "Today"
            tasks += wrap(item["title"], f"{when:<{SLOT}}")

        elif item["type"] == "error":
            target = tasks if item.get("source") == "tasks" else events
            target += wrap(item["title"], "")

    if len(events) == 1:
        events.append([("Nothing scheduled.", False)])
    if len(tasks) == 1:
        tasks.append([("Nothing due.", False)])

    out = bytearray()
    out += b"\n"
    out += escp.BOLD_ON
    out += b"[ TODAY ]\n"
    out += escp.BOLD_OFF
    out += divider()
    out += _two_columns(events, tasks)
    return bytes(out)


def _sudoku_lines(puzzle: list[list[int]], difficulty: str) -> list[list[tuple[str, bool]]]:
    """Sudoku as (text, bold) lines: a plain grid whose 3x3 box borders print in bold."""
    def rule(box_line):
        parts = []
        for c in range(9):
            parts += [("+", box_line or c % 3 == 0), ("---", box_line)]
        return parts + [("+", True)]

    lines = [[(f"[ SUDOKU ] {difficulty.capitalize()}", True)], [("-" * HALF, False)]]
    for r in range(9):
        lines.append(rule(r % 3 == 0))
        parts = []
        for c, v in enumerate(puzzle[r]):
            parts += [("|", c % 3 == 0), (f" {v} " if v else "   ", False)]
        lines.append(parts + [("|", True)])
    lines.append(rule(True))
    return lines


def sudoku_section(puzzle: list[list[int]], difficulty: str = "medium") -> bytes:
    """Standalone sudoku in the same style as the digest."""
    out = bytearray(b"\n")
    for line in _sudoku_lines(puzzle, difficulty):
        out += _segs(line) + b"\n"
    return bytes(out)


def sudoku_large(puzzle: list[list[int]], difficulty: str = "medium", indent: int = 3) -> bytes:
    """A big standalone sudoku: 6x4-character cells (0.6" wide by 0.67" tall at 10 cpi, 6 lpi)
    with double-width bold digits. 64 columns wide plus indent, so it fits narrow paper too."""
    pad = " " * indent

    def rule(box_line):
        parts = [(pad, False)]
        for c in range(9):
            parts += [("+", box_line or c % 3 == 0), ("------", box_line)]
        return _segs(parts + [("+", True)]) + b"\n"

    def spacer():
        parts = [(pad, False)]
        for c in range(9):
            parts += [("|", c % 3 == 0), ("      ", False)]
        return _segs(parts + [("|", True)]) + b"\n"

    def digits(row):
        out = bytearray(pad.encode())
        for c, v in enumerate(row):
            out += _segs([("|", c % 3 == 0)])
            if v:
                # A double-width character fills two columns: 2 + 2 + 2 = 6.
                out += b"  " + escp.BOLD_ON + escp.DOUBLE_WIDTH_ON + str(v).encode()
                out += escp.DOUBLE_WIDTH_OFF + escp.BOLD_OFF + b"  "
            else:
                out += b"      "
        return bytes(out) + _segs([("|", True)]) + b"\n"

    out = bytearray(b"\n")
    out += _segs([(pad, False), (f"[ SUDOKU ] {difficulty.capitalize()}", True)]) + b"\n\n"
    for r in range(9):
        out += rule(r % 3 == 0)
        out += spacer() + digits(puzzle[r]) + spacer()
    out += rule(True)
    return bytes(out)


def _market_lines(data: dict) -> list[list[tuple[str, bool]]]:
    """Markets as half-page (HALF wide) lines, double-spaced to sit beside the sudoku."""
    PRICE_END = 16  # name and right-aligned price; then three 7-wide % columns

    def pct(v):
        if v is None:
            return f"{'n/a':>7}"
        return f"{v:>+7.2f}" if abs(v) < 99.995 else f"{v:>+7.0f}"

    def fmt_row(row):
        # Cents are dropped from 1,000 up so the columns fit.
        price = f"{row['close']:,.0f}" if row["close"] >= 1000 else f"{row['close']:,.2f}"
        name = row["name"][:PRICE_END - len(price) - 1]
        return [(name, True), (f"{price:>{PRICE_END - len(name)}}"
                               f"{pct(row['pct'])}{pct(row['week_pct'])}{pct(row['month_pct'])}", False)]

    lines = [[("[ MARKETS ]", True)], [("-" * HALF, False)],
             [(f"{'Price':>{PRICE_END}}{'Day%':>7}{'Week%':>7}{'Month%':>7}", True)]]
    rows = data.get("indices", []) + data.get("watchlist", [])
    for row in rows:
        lines += [fmt_row(row), []]
    if not rows:
        lines.append([("No market data.", False)])
    return lines


def markets_sudoku_section(markets: dict | None, puzzle: list[list[int]] | None,
                           difficulty: str = "medium") -> bytes:
    """Markets (left) and sudoku (right) side by side. Pass None to leave either out.

    `markets` may be {"error": message}, so a failed fetch still prints the sudoku.
    """
    columns = []
    if markets is not None:
        if "error" in markets:
            columns.append([[("[ MARKETS -- ERROR ]", True)], [("-" * HALF, False)]]
                           + [[(t, False)] for t in textwrap.wrap(markets["error"], HALF)])
        else:
            columns.append(_market_lines(markets))
    if puzzle is not None:
        columns.append(_sudoku_lines(puzzle, difficulty))
    if not columns:
        return b""
    return b"\n" + _two_columns(columns[0], columns[1] if len(columns) > 1 else [])


def error_page(errors: list[tuple[str, str]]) -> bytes:
    """Full-page error report to print instead of (or after) the digest."""
    out = bytearray()
    out += divider("!")
    out += escp.BOLD_ON
    out += b"  *** DIGEST ERROR REPORT ***\n"
    out += escp.BOLD_OFF
    out += f"  {datetime.now().strftime('%A, %B %d, %Y  %H:%M')}\n".encode()
    out += divider("!")
    for section, msg in errors:
        out += b"\n"
        out += escp.BOLD_ON
        out += f"  [{section}]\n".encode()
        out += escp.BOLD_OFF
        wrapped = textwrap.fill(str(msg), width=COLS - 4, initial_indent="    ", subsequent_indent="    ")
        out += wrapped.encode()
        out += b"\n"
    out += b"\n"
    out += divider("!")
    return pages(out)


def alert_banner(message: str) -> bytes:
    out = bytearray()
    out += divider("*")
    out += escp.BOLD_ON
    out += b"  *** BREAKING ALERT ***\n"
    out += escp.BOLD_OFF
    wrapped = textwrap.fill(message, width=COLS - 2, initial_indent="  ", subsequent_indent="  ")
    out += wrapped.encode()
    out += b"\n"
    out += divider("*")
    return pages(out)


def _uv_label(uv: int) -> str:
    if uv is None: return ""
    if uv <= 2:  return "Low"
    if uv <= 5:  return "Moderate"
    if uv <= 7:  return "High"
    if uv <= 10: return "Very High"
    return "Extreme"
