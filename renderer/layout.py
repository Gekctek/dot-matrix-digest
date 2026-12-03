import textwrap
from datetime import datetime
from renderer import escp, weather_art


COLS = 80


def divider(char: str = "-") -> bytes:
    return (char * COLS + "\n").encode()


def header(title: str, date: datetime = None) -> bytes:
    date = date or datetime.now()
    date_str = date.strftime("%A, %B %d, %Y  %I:%M %p")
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


def weather_section(data: dict) -> bytes:
    if "error" in data:
        return section("Weather", [f"Unavailable: {data['error']}"])

    icon_lines = weather_art.get(data.get("condition_key", "cloudy"))
    icon_width = 14

    uv = data.get("uv_index")
    uv_str = f"UV: {uv} ({_uv_label(uv)})" if uv is not None else ""

    detail_lines = [
        f"{data.get('description', '')}",
        f"Now:  {data.get('temp', '?')}F (Feels {data.get('feels_like', '?')}F)   Wind: {data.get('wind_dir', '')} {data.get('wind_speed', '?')} mph",
        f"High: {data.get('temp_high', '?')}F                       {uv_str}",
        f"Low:  {data.get('temp_low', '?')}F                        Precip: {data.get('precip_chance', '?')}%",
        f"Humid: {data.get('humidity', '?')}%  Vis: {data.get('visibility', '?')} mi  Pressure: {data.get('pressure', '?')} inHg",
        f"Sunrise: {data.get('sunrise', '?')}   Sunset: {data.get('sunset', '?')}   Moon: {data.get('moon', '?')}",
    ]

    out = bytearray()
    out += b"\n"
    out += escp.BOLD_ON
    out += b"[ WEATHER ]\n"
    out += escp.BOLD_OFF
    out += divider()

    for i in range(max(len(icon_lines), len(detail_lines))):
        icon_part = icon_lines[i] if i < len(icon_lines) else " " * icon_width
        detail_part = detail_lines[i] if i < len(detail_lines) else ""
        line = f"  {icon_part}  {detail_part}"
        out += line.encode()
        out += b"\n"

    return bytes(out)


def agenda_section(items: list[dict]) -> bytes:
    out = bytearray()
    out += b"\n"
    out += escp.BOLD_ON
    out += b"[ TODAY ]\n"
    out += escp.BOLD_OFF
    out += divider()

    if not items:
        out += b"  Nothing scheduled.\n"
        return bytes(out)

    for item in items:
        if item["type"] == "event":
            if item.get("allday"):
                prefix = "  [ALL DAY]  "
            else:
                t = item["time"]
                prefix = f"  {t.strftime('%I:%M %p').lstrip('0'):>8}  " if t else "            "
            loc = f"  ({item['location']})" if item.get("location") else ""
            line = textwrap.fill(
                f"{item['title']}{loc}",
                width=COLS - len(prefix),
                initial_indent=prefix,
                subsequent_indent=" " * len(prefix),
            )
            out += line.encode()
            out += b"\n"

        elif item["type"] == "task":
            marker = "  [!] " if item.get("overdue") else "  [ ] "
            due = ""
            if item.get("overdue") and item.get("due"):
                due = f"  (due {item['due'].strftime('%b %d')})"
            line = textwrap.fill(
                f"{item['title']}{due}",
                width=COLS - len(marker),
                initial_indent=marker,
                subsequent_indent=" " * len(marker),
            )
            out += line.encode()
            out += b"\n"

        elif item["type"] == "error":
            out += f"  {item['title']}\n".encode()

    return bytes(out)


def sudoku_section(puzzle: list[list[int]], difficulty: str = "medium") -> bytes:
    out = bytearray()
    out += b"\n"
    out += escp.BOLD_ON
    out += f"[ SUDOKU ]  Difficulty: {difficulty.capitalize()}\n".encode()
    out += escp.BOLD_OFF
    out += divider()

    sep = "  +-------+-------+-------+\n"
    out += sep.encode()
    for r in range(9):
        row = puzzle[r]
        def fmt(c): return str(row[c]) if row[c] != 0 else "."
        line = (
            f"  | {fmt(0)} {fmt(1)} {fmt(2)}"
            f" | {fmt(3)} {fmt(4)} {fmt(5)}"
            f" | {fmt(6)} {fmt(7)} {fmt(8)} |\n"
        )
        out += line.encode()
        if r in (2, 5, 8):
            out += sep.encode()

    out += b"  Each row, column, and 3x3 box must contain 1-9 exactly once.\n"
    return bytes(out)


def market_section(data: dict) -> bytes:
    out = bytearray()
    out += b"\n"
    out += escp.BOLD_ON
    out += b"[ MARKETS ]  (prev. close)\n"
    out += escp.BOLD_OFF
    out += divider()

    def fmt_row(name, symbol, close, change, pct):
        arrow = "+" if change >= 0 else "-"
        return f"  {name:<12} {symbol:<6}  {close:>10,.2f}   {arrow}{abs(change):>8,.2f}  ({arrow}{abs(pct):.2f}%)"

    for row in data.get("indices", []):
        out += fmt_row(row["name"], row["symbol"], row["close"], row["change"], row["pct"]).encode()
        out += b"\n"

    if data.get("watchlist"):
        out += b"\n"
        for row in data["watchlist"]:
            out += fmt_row(row["name"], row["symbol"], row["close"], row["change"], row["pct"]).encode()
            out += b"\n"

    return bytes(out)


def puzzles_section(puzzle: list[list[int]], sudoku_difficulty: str, ws: dict) -> bytes:
    """Render sudoku (left) and word search (right) side by side in 80 cols."""
    # Sudoku: 29 chars wide, word search: ~29 chars, gap: ~2
    LEFT = 29   # sudoku column width (chars)
    GAP  = 2
    # RIGHT = COLS - LEFT - GAP = 49, but grid is 12*2-1=23 wide + 2 indent = 25

    sudoku_lines = []
    sep = "+-------+-------+-------+"
    sudoku_lines.append(f"[ SUDOKU ] {sudoku_difficulty.capitalize()}")
    sudoku_lines.append("-" * LEFT)
    sudoku_lines.append(sep)
    for r in range(9):
        row = puzzle[r]
        def fmt(c): return str(row[c]) if row[c] != 0 else "."
        sudoku_lines.append(
            f"| {fmt(0)} {fmt(1)} {fmt(2)}"
            f" | {fmt(3)} {fmt(4)} {fmt(5)}"
            f" | {fmt(6)} {fmt(7)} {fmt(8)} |"
        )
        if r in (2, 5, 8):
            sudoku_lines.append(sep)

    grid = ws["grid"]
    words = ws["words"]
    theme = ws["theme"]

    ws_lines = []
    ws_lines.append(f"[ WORD SEARCH ] {theme}")
    ws_lines.append("-" * (COLS - LEFT - GAP))
    for row in grid:
        ws_lines.append(" ".join(row))

    # word list in two sub-columns
    mid = (len(words) + 1) // 2
    left_words  = words[:mid]
    right_words = words[mid:]
    col_w = (COLS - LEFT - GAP - 2) // 2
    for i in range(max(len(left_words), len(right_words))):
        lw = f"[ ] {left_words[i]}"  if i < len(left_words)  else ""
        rw = f"[ ] {right_words[i]}" if i < len(right_words) else ""
        ws_lines.append(f"{lw:<{col_w}}  {rw}")

    out = bytearray()
    out += b"\n"
    for i in range(max(len(sudoku_lines), len(ws_lines))):
        left_part  = sudoku_lines[i] if i < len(sudoku_lines) else ""
        right_part = ws_lines[i]     if i < len(ws_lines)     else ""
        line = f"{left_part:<{LEFT}}{' ' * GAP}{right_part}"
        out += line.encode()
        out += b"\n"
    return bytes(out)


def error_page(errors: list[tuple[str, str]]) -> bytes:
    """Full-page error report to print instead of (or after) the digest."""
    out = bytearray()
    out += divider("!")
    out += escp.BOLD_ON
    out += b"  *** DIGEST ERROR REPORT ***\n"
    out += escp.BOLD_OFF
    out += f"  {datetime.now().strftime('%A, %B %d, %Y  %I:%M %p')}\n".encode()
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
