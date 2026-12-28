import textwrap
from datetime import datetime
from printer.device import to_ascii
from renderer import escp, sudoku_art, weather_art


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


def front_page(top: bytes, bottom: bytes, build_middle) -> bytes:
    """Page 1: `top`, then `bottom` pinned to the foot of the sheet, and the rest between.

    build_middle(lines) gets the number of lines left over and must not use more.
    """
    room = PAGE_LINES - escp.height(top) - escp.height(bottom)
    middle = build_middle(room)
    return top + middle + b"\n" * (room - escp.height(middle)) + bottom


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


def _wind_word(kmh: int) -> str:
    """Plain word for a wind speed, following the Beaufort scale."""
    for limit, word in ((20, "Light"), (39, "Breezy"), (62, "Strong"), (89, "Gale")):
        if kmh < limit:
            return word
    return "Storm"


def _air_word(dew_point: float) -> str:
    """How the air feels. Dew point tells this; relative humidity mostly tracks temperature."""
    for limit, word in ((10, "Dry"), (16, "Comfortable"), (21, "Humid")):
        if dew_point < limit:
            return word
    return "Muggy"


def _weather_readings(data: dict) -> list[str]:
    """Up to four short lines (19 characters at most) that say what the weather means."""
    lines = []
    if data.get("feels_low") is not None:
        low, high = data["feels_low"], data["feels_high"]
        lines.append("Feels: " + (f"{low}C" if low == high else _temp_range(low, high)))

    precip = data.get("precip")
    if precip:
        if precip["chance"] < 20:
            lines.append("Precip: None likely")
        elif precip["amount"] >= 1:
            lines.append(f"{precip['type']}: {precip['chance']}%, {precip['amount']} {precip['unit']}")
        else:
            lines.append(f"{precip['type']}: {precip['chance']}% at {precip['time']}")

    if data.get("dew_point") is not None:
        lines.append(f"Air: {_air_word(data['dew_point'])}")

    # Visibility only matters when it's poor, and then it matters more than pressure.
    if data.get("visibility") is not None and data["visibility"] < 5:
        lines.append(f"Visibility: {data['visibility']} km")
    elif data.get("pressure_change") is not None:
        change = data["pressure_change"]   # hPa over the next 24 hours
        lines.append("Pressure: " + ("Rising" if change >= 3 else "Falling" if change <= -3 else "Steady"))
    return lines


def weather_section(data: dict) -> bytes:
    """Five columns: condition, wind, sun, moon, readings in words.

    A column is a list of lines; each line is either text or an (upper, lower) pair of
    graphics bands from _bands(). All the text is bold so it is as dark as the pictures.
    """
    if "error" in data:
        return section("Weather", [f"Unavailable: {data['error']}"])

    # 2 + ICON 16 + 1 + WIND 10 + 1 + SUN 15 + 1 + MOON 11 + 4 + DATA 19 = 80
    ICON, WIND, SUN, MOON, DATA = 16, 10, 15, 11, 19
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
    elif speed is not None:
        wind_dir = f"{wind_dir} {_wind_word(speed)}"
    wind = [wind_dir]
    wind += _bands(arrow, WIND)
    wind.append(f"{speed if speed is not None else '?'} km/h")

    # UV, sun path, sunrise-sunset, day length.
    uv = data.get("uv_index")
    sun = [f"UV {uv} {_uv_label(uv)}" if uv is not None else ""]
    sun_h = _graphic_dots(SUN_LINES)[1]
    sun_w = 150  # 1.25 inches
    margin = 2  # dots above and below, so it doesn't touch the text
    empty = [[False] * sun_w] * margin
    sun += _bands(empty + weather_art.sun_path_bitmap(sun_w, sun_h - 2 * margin) + empty, SUN)
    sun += _sun_range(data.get("sunrise", "?"), data.get("sunset", "?"))

    # Readings, one every other line.
    details = []
    for reading in _weather_readings(data):
        details += [reading, ""]
    details = details[:-1]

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
    out += b"\n"   # no title or rule: it sits right under the page header's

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


def _fit(blocks: list[list], room: int) -> list:
    """Join blocks of lines, dropping from the end what doesn't fit and saying how many."""
    if sum(map(len, blocks)) <= room:
        return [line for block in blocks for line in block]
    lines = []
    for i, block in enumerate(blocks):
        if len(lines) + len(block) > room - 1:   # the last line is for the count
            return lines + [[(f"+{len(blocks) - i} more", False)]]
        lines += block
    return lines


def agenda_section(items: list[dict], max_lines: int = PAGE_LINES) -> bytes:
    """Calendar events (left) and tasks (right) side by side, in at most `max_lines` lines."""
    def wrap(text, prefix):
        lines = textwrap.wrap(text, HALF - len(prefix)) or [""]
        return [[(prefix if i == 0 else " " * len(prefix), False), (line, False)]
                for i, line in enumerate(lines)]

    # Each entry is a block of one or more lines that prints whole or not at all.
    events, tasks = [], []

    # Today's events, then the next few days' under "Coming up", in date order.
    today = datetime.now().date()
    coming_up = []

    # Name and time only, 24-hour clock. Google Tasks has no due *time* (the API only
    # stores the date), so tasks show "Today" -- or "Overdue" if they slipped.
    SLOT = 9        # "All day" / "Overdue" + 2 spaces
    DAY_SLOT = 11   # "Wed 14:30" + 2 spaces
    for item in items:
        if item["type"] == "event":
            if item["date"] > today:
                day = "Tomorrow" if (item["date"] - today).days == 1 else f"{item['date']:%a}"
                if item.get("time"):
                    day = f"{item['date']:%a} {item['time']:%H:%M}"
                coming_up.append(wrap(item["title"], f"{day:<{DAY_SLOT}}"))
                continue
            if item.get("allday"):
                when = "All day"
            elif item.get("time"):
                when = item["time"].strftime("%H:%M")
            else:
                when = ""
            events.append(wrap(item["title"], f"{when:<{SLOT}}"))

        elif item["type"] == "task":
            when = "Overdue" if item.get("overdue") else "Today"
            tasks.append(wrap(item["title"], f"{when:<{SLOT}}"))

        elif item["type"] == "error":
            target = tasks if item.get("source") == "tasks" else events
            target.append(wrap(item["title"], ""))

    events = events or [[[("Nothing scheduled today.", False)]]]
    tasks = tasks or [[[("Nothing due.", False)]]]
    if coming_up:   # the heading goes with the first entry, so it never prints alone
        coming_up[0] = [[], [("Coming up", True)]] + coming_up[0]

    room = max_lines - 3   # blank line, rule, column headings
    events = [[("Calendar", True)]] + _fit(events + coming_up, room)
    tasks = [[("Tasks", True)]] + _fit(tasks, room)

    out = bytearray()
    out += b"\n"
    out += divider()
    out += _two_columns(events, tasks)
    return bytes(out)


def _side_by_side(left: list, bitmap: list[list[bool]]) -> bytes:
    """Text lines (see _segs) in the left half, double-spaced, and a picture in the right.

    Two text lines hold exactly three 8-row bands, so each line of text shares a pass with
    the first band of three. Every band is struck twice, 1/216" apart, which closes the gaps
    between the pins: lines come out solid and black instead of dotted.
    """
    indent = 2 + HALF + GAP
    rows_per_line = 2 * escp.DOTS_PER_TEXT_LINE
    blank = [False] * len(bitmap[0])
    count = max(len(left), -(-len(bitmap) // rows_per_line))
    rows = bitmap + [blank] * (count * rows_per_line - len(bitmap))

    out = bytearray(escp.UNIDIRECTIONAL_ON)
    for top in range(0, len(rows), 8):
        columns = bytes(sum(0x80 >> k for k in range(8) if rows[top + k][c]) for c in range(len(blank)))
        line = []
        if top % rows_per_line == 0 and top // rows_per_line < len(left):
            line = left[top // rows_per_line]
        used = sum(len(t) for t, _ in line)
        out += b"  " + _segs(line) + b" " * (indent - 2 - used)
        if any(columns):
            out += escp.bit_image(columns) + escp.micro_feed(1)
            out += b" " * indent + escp.bit_image(columns) + escp.micro_feed(23)
        else:
            out += escp.micro_feed(24)
    return bytes(out + escp.UNIDIRECTIONAL_OFF)


def sudoku_section(puzzle: list[list[int]], difficulty: str = "medium") -> bytes:
    """Standalone sudoku in the same style as the digest."""
    return markets_sudoku_section(None, puzzle, difficulty)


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
    """Markets as half-page (HALF wide) lines: column headings, then one line per market."""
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

    lines = [[(f"{'Price':>{PRICE_END}}{'Day%':>7}{'Week%':>7}{'Month%':>7}", True)]]
    rows = data.get("indices", []) + data.get("watchlist", [])
    for row in rows:
        lines.append(fmt_row(row))
    if not rows:
        lines.append([("No market data.", False)])
    return lines


def markets_sudoku_section(markets: dict | None, puzzle: list[list[int]] | None,
                           difficulty: str = "medium") -> bytes:
    """Markets (left) and sudoku (right) side by side. Pass None to leave either out.

    `markets` may be {"error": message}, so a failed fetch still prints the sudoku.
    """
    rule = [("-" * HALF, False)]
    left, left_title, right_title = [], [], []
    if markets is not None:
        failed = "error" in markets
        left_title = [("[ MARKETS -- ERROR ]" if failed else "[ MARKETS ]", True)]
        left = ([[(t, False)] for t in textwrap.wrap(markets["error"], HALF)] if failed
                else _market_lines(markets))
    if puzzle is not None:
        right_title = [(f"[ SUDOKU ] {difficulty.capitalize()}", True)]
    if not left_title and not right_title:
        return b""

    out = b"\n" + _two_columns([left_title, rule if left_title else []],
                               [right_title, rule if right_title else []])
    if puzzle is None:
        return out + _two_columns([line for text in left for line in (text, [])], [])
    return out + _side_by_side(left, sudoku_art.grid_bitmap(puzzle))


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
