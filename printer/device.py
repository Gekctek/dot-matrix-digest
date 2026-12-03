class Printer:
    def __init__(self, device: str, columns: int = 80, encoding: str = "ascii"):
        self.device = device
        self.columns = columns
        self.encoding = encoding

    def write(self, data: bytes):
        with open(self.device, "wb") as f:
            f.write(data)

    def print_text(self, text: str):
        self.write(text.encode(self.encoding, errors="replace"))

    def feed(self, lines: int = 3):
        self.write(b"\n" * lines)

    def reset(self):
        self.write(b"\x1b\x40")  # ESC @ — initialize printer
