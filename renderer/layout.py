import textwrap
from datetime import datetime
from renderer import escp, weather_art


COLS = 80


def divider(char: str = "-") -> bytes:
    return (char * COLS + "\n").encode()


def header(title: str, date: datetime = None) -> bytes:
    date = date or datetime.now()
    date_str = date.strftime("%A, %B %d, %Y  %H:%M")
    out = bytearray()
    out += escp.BOLD_ON
    out += escp.DOUBLE_WIDTH_ON
    out += title.center(COLS // 2).encode()
    out += b"\n"
    out += escp.DOUBLE_WIDTH_OFF
    out += escp.BOLD_OFF
    out += date_str.center(COLS).encode()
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


def _bold_prefix(wrapped: str, prefix: str) -> bytes:
    """Encode wrapped text with the part matching `prefix` in bold.

    Matches by counting non-space characters so it survives textwrap's line breaks.
    """
    target = sum(1 for ch in prefix if not ch.isspace())
    start = len(wrapped) - len(wrapped.lstrip())  # skip the leading indent
    seen, end = 0, start
    while end < len(wrapped) and seen < target:
        if not wrapped[end].isspace():
            seen += 1
        end += 1
    return (wrapped[:start].encode() + escp.BOLD_ON + wrapped[start:end].encode()
            + escp.BOLD_OFF + wrapped[end:].encode())


def news_section(title: str, headlines: list[str], summary: str | None = None) -> bytes:
    """Like section(), but each headline's title (before ' -- ') prints in bold."""
    out = bytearray()
    out += b"\n"
    out += escp.BOLD_ON
    out += f"[ {title.upper()} ]\n".encode()
    out += escp.BOLD_OFF
    out += divider()
    if summary:
        out += textwrap.fill(summary, width=COLS - 2, initial_indent="  ", subsequent_indent="  ").encode()
        out += b"\n\n"
    for item in headlines:
        wrapped = textwrap.fill(item, width=COLS - 2, initial_indent="  ", subsequent_indent="    ")
        out += _bold_prefix(wrapped, item.split(" -- ", 1)[0])
        out += b"\n"
    return bytes(out)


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


def _field(label: str, value, width: int = 0) -> list[tuple[str, bool]]:
    """A bold 'Label:' then its value, padded to `width` visible chars if given."""
    value_text = f" {value}"
    if width:
        value_text = value_text.ljust(width - len(label) - 1)
    return [(f"{label}:", True), (value_text, False)]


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


def _moon_bands(fraction: float, text_lines: int, col_chars: int) -> list[tuple[bytes, bytes]]:
    """Render the moon as ESC/P graphics, split per text line into (8-row, 4-row) bands.

    The disc is as tall as `text_lines` lines (6 lines = 1 inch) and is centred in a
    column `col_chars` characters wide (10 cpi).
    """
    rows = text_lines * escp.DOTS_PER_TEXT_LINE
    inches = rows / escp.GRAPHICS_DPI_Y
    width = round(inches * escp.GRAPHICS_DPI_X)
    pad = round((col_chars / 10 - inches) / 2 * escp.GRAPHICS_DPI_X)
    bitmap = weather_art.moon_bitmap(fraction, width, rows)

    def band(top: int, height: int) -> bytes:
        cols = bytearray(pad)
        for c in range(width):
            byte = 0
            for k in range(height):
                if bitmap[top + k][c]:
                    byte |= 0x80 >> k
            cols.append(byte)
        return escp.bit_image(bytes(cols))

    return [(band(t, 8), band(t + 8, 4)) for t in range(0, rows, escp.DOTS_PER_TEXT_LINE)]


def weather_section(data: dict) -> bytes:
    if "error" in data:
        return section("Weather", [f"Unavailable: {data['error']}"])

    key = data.get("condition_key", "cloudy")
    icon_lines = weather_art.get(key)
    icon_bold = weather_art.is_bold(key)

    uv = data.get("uv_index")
    precip = data.get("precip_chance")
    # Columns: 2 + ICON_COL 16 + 2 + LEFT 23 + RIGHT 20 + 2 + MOON_COL 15 = 80
    ICON_COL, LEFT, RIGHT, MOON_COL = 16, 23, 20, 15

    def row(left, right=None):
        parts = _field(*left, width=LEFT)
        parts += _field(*right, width=RIGHT) if right else [(" " * RIGHT, False)]
        return parts

    detail_lines = [
        row(("Now", f"{data.get('temp', '?')}F (feels {data.get('feels_like', '?')}F)"),
            ("Wind", f"{data.get('wind_dir', '')} {data.get('wind_speed', '?')} mph")),
        row(("High", f"{data.get('temp_high', '?')}F"),
            ("UV", f"{uv} ({_uv_label(uv)})") if uv is not None else None),
        row(("Low", f"{data.get('temp_low', '?')}F"),
            ("Precip", f"{precip}%") if precip is not None else None),
        row(("Humidity", f"{data.get('humidity', '?')}%"),
            ("Pressure", f"{data.get('pressure', '?')} inHg")),
        row(("Sunrise", data.get("sunrise", "?")),
            ("Sunset", data.get("sunset", "?"))),
        row(("Visibility", f"{data.get('visibility', '?')} mi")),
    ]

    # Left column: condition name (bold, centred, wrapped if long) above the icon.
    desc = textwrap.wrap(data.get("description", "").strip(), ICON_COL) or [""]
    left_lines = [(d.center(ICON_COL), True) for d in desc]
    while icon_lines and not icon_lines[0].strip():
        icon_lines = icon_lines[1:]
    while icon_lines and not icon_lines[-1].strip():
        icon_lines = icon_lines[:-1]
    left_lines += [(line.center(ICON_COL), icon_bold) for line in icon_lines]

    # Right column: a 1-inch moon printed as bit-image graphics across the first
    # MOON_LINES text lines, with the phase name as text underneath.
    MOON_LINES = 6
    moon_bands = []
    if data.get("moon_fraction") is not None:
        moon_bands = _moon_bands(data["moon_fraction"], MOON_LINES, MOON_COL)
    moon_lines = [None] * len(moon_bands)
    if data.get("moon"):
        moon_lines.append((data["moon"].center(MOON_COL).rstrip(), True))

    out = bytearray()
    out += b"\n"
    out += escp.BOLD_ON
    out += b"[ WEATHER ]\n"
    out += escp.BOLD_OFF
    out += divider()

    blank_icon = (" " * ICON_COL, False)
    blank_detail = [(" " * (LEFT + RIGHT), False)]
    for i in range(max(len(left_lines), len(detail_lines), len(moon_lines))):
        left = left_lines[i] if i < len(left_lines) else blank_icon
        detail = detail_lines[i] if i < len(detail_lines) else blank_detail
        moon = moon_lines[i] if i < len(moon_lines) else None
        text = _segs([("  ", False), left, ("  ", False)] + detail + [("  ", False)])
        if i < len(moon_bands):
            # Text + top 8 dot rows, nudge down, bottom 4 rows, nudge to the next line.
            upper, lower = moon_bands[i]
            if i == 0:
                out += escp.UNIDIRECTIONAL_ON
            out += text + upper + escp.micro_feed(24)
            out += b" " * (2 + ICON_COL + 2 + LEFT + RIGHT + 2) + lower + escp.micro_feed(12)
            if i == len(moon_bands) - 1:
                out += escp.UNIDIRECTIONAL_OFF
        else:
            out += (text + (_segs([moon]) if moon else b"")).rstrip() + b"\n"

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
    """Standalone sudoku in the same style as the digest's puzzles section."""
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


def market_section(data: dict) -> bytes:
    out = bytearray()
    out += b"\n"
    out += escp.BOLD_ON
    out += b"[ MARKETS ]\n"
    out += escp.BOLD_OFF
    out += divider()

    def pct(v):
        return f"{v:+.2f}%" if v is not None else "n/a"

    NAME_W = 40  # name + dot leaders + right-aligned price

    def fmt_row(name, close, day_pct, week_pct):
        # Dot leaders run from the name to a right-aligned price so the eye follows the row.
        price = f"{close:,.2f}"
        leader = " " + "." * (NAME_W - len(name) - len(price) - 2) + " "
        return f"  {name}{leader}{price}   {pct(day_pct):>9}   {pct(week_pct):>9}"

    out += f"  {'Price':>{NAME_W}}   {'Day':>9}   {'Week':>9}\n".encode()

    for row in data.get("indices", []):
        out += fmt_row(row["name"], row["close"], row["pct"], row["week_pct"]).encode()
        out += b"\n"

    if data.get("watchlist"):
        out += b"\n"
        for row in data["watchlist"]:
            out += fmt_row(row["name"], row["close"], row["pct"], row["week_pct"]).encode()
            out += b"\n"

    return bytes(out)


def puzzles_section(puzzle: list[list[int]], sudoku_difficulty: str, ws: dict) -> bytes:
    """Sudoku (left) and word search (right) side by side, each half the page.

    The word list sits under the sudoku so both columns end at about the same line.
    """
    # HALF (37) = 9 sudoku cells * 4 + 1, and 13 word-search letters * 3 - 2
    def cell(text, bold=False):
        return [(text, bold)]

    left = _sudoku_lines(puzzle, sudoku_difficulty)

    # --- Word list under the sudoku, three columns ---
    words = ws["words"]
    left += [cell(""), cell("Word search words:", True), cell("")]
    per_col = (len(words) + 2) // 3
    for i in range(per_col):
        row = [words[j] for j in range(i, len(words), per_col)]
        left.append(cell("".join(f"{w:<13}" for w in row)))

    # --- Word search grid, a blank line between rows to keep it square on paper ---
    right = [cell(f"[ WORD SEARCH ] {ws['theme']}", True), cell("-" * HALF)]
    for i, grid_row in enumerate(ws["grid"]):
        if i:
            right.append(cell(""))
        right.append(cell("  ".join(grid_row)))

    return b"\n" + _two_columns(left, right)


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
    out += b"\n" * 4
    return bytes(out)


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
    return bytes(out)


def footer() -> bytes:
    out = bytearray()
    out += b"\n"
    out += divider("=")
    out += b"  END OF DIGEST\n"
    out += b"\n" * 4
    return bytes(out)


def _uv_label(uv: int) -> str:
    if uv is None: return ""
    if uv <= 2:  return "Low"
    if uv <= 5:  return "Moderate"
    if uv <= 7:  return "High"
    if uv <= 10: return "Very High"
    return "Extreme"
