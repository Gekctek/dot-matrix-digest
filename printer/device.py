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
        with open(self.device, "wb") as f:
            f.write(self._prepare(data))

    def _prepare(self, data: bytes) -> bytes:
        """Transliterate text to the printer's charset, passing graphics through untouched.

        Layout code produces UTF-8 text mixed with ESC/P commands. Commands are ASCII
        and survive the round trip, but ESC * bit-image data is arbitrary binary, so it
        is copied verbatim.
        """
        out = bytearray()
        i = 0
        while i < len(data):
            j = data.find(b"\x1b*", i)
            if j < 0 or j + 5 > len(data):
                j = len(data)
            out += self._text(data[i:j])
            if j == len(data):
                break
            n = data[j + 3] + 256 * data[j + 4]
            end = j + 5 + n            # 8-pin modes: one byte per column
            out += data[j:end]
            i = end
        return bytes(out)

    def _text(self, chunk: bytes) -> bytes:
        text = to_ascii(chunk.decode("utf-8", errors="replace"))
        return text.encode(self.encoding, errors="replace")

    def print_text(self, text: str):
        self.write(text.encode("utf-8"))

    def feed(self, lines: int = 3):
        self.write(b"\n" * lines)

    def reset(self):
        self.write(b"\x1b\x40")  # ESC @ — initialize printer
