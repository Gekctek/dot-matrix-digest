import math

# ASCII weather icons. Every line is exactly WIDTH chars so the details column lines up.
WIDTH = 13

ICONS = {
    "sunny": [
        "    \\   /    ",
        "     .-.     ",
        "  - (   ) -  ",
        "     `-'     ",
        "    /   \\    ",
    ],
    "partly_cloudy": [
        "   \\  /      ",
        " _ /\"\".-.    ",
        "   \\_(   ).  ",
        "   /(___(__) ",
        "             ",
    ],
    "cloudy": [
        "             ",
        "     .--.    ",
        "  .-(    ).  ",
        " (___.__)__) ",
        "             ",
    ],
    # Overcast uses the cloud drawing printed in bold (see BOLD_ICONS) -- darker sky.
    "overcast": [
        "             ",
        "     .--.    ",
        "  .-(    ).  ",
        " (___.__)__) ",
        "             ",
    ],
    "rain": [
        "     .--.    ",
        "  .-(    ).  ",
        " (___.__)__) ",
        "  ' ' ' '    ",
        " ' ' ' '     ",
    ],
    "sleet": [
        "     .--.    ",
        "  .-(    ).  ",
        " (___.__)__) ",
        "  * ' * '    ",
        " ' * ' *     ",
    ],
    "snow": [
        "     .--.    ",
        "  .-(    ).  ",
        " (___.__)__) ",
        "  *  *  *    ",
        " *  *  *     ",
    ],
    "thunderstorm": [
        "     .--.    ",
        "  .-(    ).  ",
        " (___.__)__) ",
        "    _/ _/    ",
        "    /  /     ",
    ],
    "fog": [
        "             ",
        " _ - _ - _ - ",
        "  _ - _ - _  ",
        " _ - _ - _ - ",
        "             ",
    ],
}

ICONS["default"] = ICONS["cloudy"]

BOLD_ICONS = {"overcast", "thunderstorm"}


def get(condition_key: str) -> list[str]:
    return ICONS.get(condition_key, ICONS["default"])


def is_bold(condition_key: str) -> bool:
    return condition_key in BOLD_ICONS


def moon_bitmap(fraction: float, width: int, height: int) -> list[list[bool]]:
    """Moon at `fraction` of its cycle (0 new, 0.5 full) as a dot bitmap, seen from
    the northern hemisphere: thin solid outline, light dotted shadow, blank lit side.

    width/height are in printer dots; pass them so the disc comes out round at the
    printer's dpi (e.g. 120 x 72 dots for a 1-inch moon at 120 x 72 dpi).
    """
    rx, ry = width / 2, height / 2
    k = math.cos(2 * math.pi * fraction)
    waxing = fraction < 0.5
    ring = 2.5 / ry   # outline thickness, ~2.5 dots
    bitmap = []
    for r in range(height):
        y = (r + 0.5 - ry) / ry
        row = []
        for c in range(width):
            x = (c + 0.5 - rx) / rx
            d = math.hypot(x, y)
            if d > 1:
                row.append(False)
                continue
            if d > 1 - ring:
                row.append(True)              # outline
                continue
            terminator = k * math.sqrt(max(0.0, 1 - y * y))
            lit = x > terminator if waxing else x < -terminator
            # Shadow: sparse staggered dots read as a light grey on paper.
            row.append(not lit and c % 4 == (2 if r % 2 else 0))
        bitmap.append(row)
    return bitmap
