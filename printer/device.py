import unicodedata

# Common typographic characters from RSS feeds -> plain ASCII equivalents.
_ASCII_MAP = str.maketrans({
    "‘": "'", "’": "'", "‚": "'", "‛": "'",
    "“": '"', "”": '"', "„": '"', "‟": '"',
    "′": "'", "″": '"',
    "‐": "-", "‑": "-", "‒": "-", "–": "-",
    "—": "--", "―": "--", "−": "-",
    "…": "...", "•": "*", "·": "*",
    " ": " ", " ": " ", " ": " ", " ": " ",
    "​": "", "­": "",
    "°": " deg", "£": "GBP ", "€": "EUR ",
})


def to_ascii(text: str) -> str:
    """Replace typographic punctuation and strip accents so text survives an ASCII printer."""
    text = text.translate(_ASCII_MAP)
    text = unicodedata.normalize("NFKD", text)
    return "".join(ch for ch in text if not unicodedata.combining(ch))


class Printer:
    def __init__(self, device: str, columns: int = 80, encoding: str = "ascii"):
        self.device = device
        self.columns = columns
        self.encoding = encoding

    def write(self, data: bytes):
        # Layout code produces UTF-8 text mixed with ESC/P commands (all ASCII bytes),
        # so decode, transliterate, and re-encode for the printer's character set.
        text = to_ascii(data.decode("utf-8", errors="replace"))
        with open(self.device, "wb") as f:
            f.write(text.encode(self.encoding, errors="replace"))

    def print_text(self, text: str):
        self.write(text.encode("utf-8"))

    def feed(self, lines: int = 3):
        self.write(b"\n" * lines)

    def reset(self):
        self.write(b"\x1b\x40")  # ESC @ — initialize printer
