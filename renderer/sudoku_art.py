"""Sudoku grid as a dot bitmap for ESC/P bit-image graphics (see layout._side_by_side)."""

# Medium-weight digits 1-9, 18 rows of 20 dots each: one hex number per row, leftmost dot highest.
DIGIT_W, DIGIT_H = 20, 18
_DIGITS = [[int(row, 16) for row in digit.split()] for digit in (
    "1ff00 fff00 fff00 e1f00 01f00 01f00 01f00 01f00 01f00 01f00 01f00 01f00 01f00 01f00 01f00 7fffe 7fffe 7fffe",  # 1
    "0ffc0 ffff0 ffffc e00fc 0007e 0003e 0007e 000fc 001f8 003f0 00fc0 01f80 07e00 1fc00 3f000 ffffe ffffe ffffe",  # 2
    "1ffc0 7fff8 7fffc 0007e 0003e 0003e 0007e 07ff8 07ff0 07ffc 0007e 0001f 0001f 0001f c007e ffffe ffff8 3ffc0",  # 3
    "003f0 003f0 007f0 00ff0 01ef0 03cf0 078f0 0f0f0 1e0f0 3c0f0 780f0 fffff fffff fffff 000f0 000f0 000f0 000f0",  # 4
    "7fffc 7fffc 7fffc 7c000 7c000 7c000 7ffe0 7fff8 7c3fc 0007e 0003f 0001f 0001f 0003f c007e ffffc ffff8 3ffc0",  # 5
    "01ff8 07ffc 1fffc 3f000 7e000 7c000 f9fe0 ffff8 ffffe fe03e fc01f fc01f 7c01f 7c01f 3e03e 1fffc 0fff8 03fe0",  # 6
    "fffff fffff ffffe 0007e 000fc 000f8 001f8 001f0 003e0 007e0 007c0 00f80 01f80 01f00 03f00 07e00 07c00 0fc00",  # 7
    "07fe0 1fff8 3fffc 7c03e 7c03e 7c03e 7e07e 3fffc 0fff0 3fffc 7c03e f801f f801f f801f fc03f 7fffe 3fffc 07fe0",  # 8
    "07fc0 1fff0 3fffc 7c07c f803e f803e f803f f803f 7c07f 7ffff 1ffff 07f9f 0003e 0003e 000fc 3fff8 3ffe0 1ff80",  # 9
)]

# Dots at 120 x 72 dpi, chosen so cells and lines come out square on paper.
CELL_W, CELL_H = 45, 27
THIN_W, THIN_H = 1, 1       # between cells
THICK_W, THICK_H = 4, 2     # around the 3x3 boxes


def _tracks(cell: int, thin: int, thick: int) -> tuple[list[int], list[bool]]:
    """Along one axis: where each of the 9 cells starts, and which dots are line."""
    starts, line = [], []
    for i in range(9):
        line += [True] * (thin if i % 3 else thick)
        starts.append(len(line))
        line += [False] * cell
    return starts, line + [True] * thick


def grid_bitmap(puzzle: list[list[int]]) -> list[list[bool]]:
    """The whole puzzle, about 3.6 inches square. Zeros are empty cells."""
    lefts, line_cols = _tracks(CELL_W, THIN_W, THICK_W)
    tops, line_rows = _tracks(CELL_H, THIN_H, THICK_H)
    bitmap = [[row_line or col_line for col_line in line_cols] for row_line in line_rows]
    for top, row in zip(tops, puzzle):
        for left, value in zip(lefts, row):
            if not value:
                continue
            y0, x0 = top + (CELL_H - DIGIT_H) // 2, left + (CELL_W - DIGIT_W) // 2
            for r, bits in enumerate(_DIGITS[value - 1]):
                for c in range(DIGIT_W):
                    if bits >> (DIGIT_W - 1 - c) & 1:
                        bitmap[y0 + r][x0 + c] = True
    return bitmap
