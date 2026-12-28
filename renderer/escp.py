# ESC/P command helpers for Epson LX-350

RESET       = b"\x1b\x40"
BOLD_ON     = b"\x1b\x45"
BOLD_OFF    = b"\x1b\x46"
CONDENSED_ON  = b"\x0f"
CONDENSED_OFF = b"\x12"
DOUBLE_WIDTH_ON  = b"\x1b\x57\x01"
DOUBLE_WIDTH_OFF = b"\x1b\x57\x00"
FORM_FEED   = b"\x0c"
# Page setup: 11-inch pages starting at the current line, never printing on the last 3
# lines so long content skips the perforation. FORM_FEED then goes to the next page top.
PAGE_SETUP  = b"\x1bC\x00\x0b" + b"\x1bN\x03"
LINE_FEED   = b"\x0a"
CR          = b"\x0d"

# --- Bit-image graphics (9-pin ESC/P) ---------------------------------------
# A text line is 1/6" = 36/216". Graphics print in 8-dot bands at 1/72" pitch
# (8/72" = 24/216"), so one text line holds 12 dot rows: an 8-row band plus a
# 4-row band, separated by micro line feeds.

GRAPHICS_DPI_X = 120   # ESC * mode 1: double density
GRAPHICS_DPI_Y = 72
DOTS_PER_TEXT_LINE = 12


def bit_image(columns: bytes, mode: int = 1) -> bytes:
    """ESC * m nL nH d1..dk -- one 8-pin band; each byte is a column, MSB = top pin."""
    n = len(columns)
    return b"\x1b*" + bytes([mode, n % 256, n // 256]) + columns


def height(data: bytes) -> int:
    """How many text lines the paper advances while printing `data`, rounded up."""
    feed = i = 0
    while i < len(data):
        if data[i:i + 2] == b"\x1b*":     # skip the picture's bytes, which can look like anything
            i += 5 + data[i + 3] + 256 * data[i + 4]
        elif data[i:i + 2] == b"\x1bJ":
            feed += data[i + 2]
            i += 3
        else:
            feed += 36 if data[i] == 0x0A else 0
            i += 1
    return -(-feed // 36)


def micro_feed(n216: int) -> bytes:
    """Carriage return, then advance the paper n/216 inch without a full line feed."""
    return CR + b"\x1bJ" + bytes([n216])

# Print left-to-right only while graphics bands are interleaved, so the 8-row and
# 4-row passes line up exactly (bidirectional printing can offset them slightly).
UNIDIRECTIONAL_ON  = b"\x1bU\x01"
UNIDIRECTIONAL_OFF = b"\x1bU\x00"
