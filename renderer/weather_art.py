"""Weather pictures as dot bitmaps for ESC/P bit-image graphics (see layout._bands)."""
import math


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


_COMPASS = ["N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE",
            "S", "SSW", "SW", "WSW", "W", "WNW", "NW", "NNW"]


def _bitmap(width: int, height: int, inside) -> list[list[bool]]:
    """Sample inside(x, y) over -1..1 (x right, y down)."""
    return [[inside((c + 0.5) / width * 2 - 1, (r + 0.5) / height * 2 - 1)
             for c in range(width)] for r in range(height)]


def wind_bitmap(wind_dir: str, width: int, height: int) -> list[list[bool]] | None:
    """Compass arrow matching the direction label: "N" points up, "E" points right.

    Returns None if the direction isn't one of the 16 compass points.
    """
    if wind_dir not in _COMPASS:
        return None
    angle = math.radians(_COMPASS.index(wind_dir) * 22.5)
    dx, dy = math.sin(angle), -math.cos(angle)

    def inside(x, y):
        along, across = x * dx + y * dy, abs(x * dy - y * dx)
        shaft = -0.95 <= along <= 0.2 and across <= 0.1
        head = 0.1 <= along <= 0.95 and across <= 0.5 * (0.95 - along) / 0.85
        return shaft or head

    return _bitmap(width, height, inside)


def calm_bitmap(width: int, height: int) -> list[list[bool]]:
    """Still air: three flat, level lines."""
    def inside(x, y):
        return any(abs(y - line) <= 0.045 and abs(x) <= half
                   for line, half in ((-0.33, 0.55), (0, 0.85), (0.33, 0.55)))

    return _bitmap(width, height, inside)


def compass_bitmap(width: int, height: int) -> list[list[bool]]:
    """Compass dial with an N but no needle: wind without a known direction."""
    def near(x, y, x1, y1, x2, y2):   # distance to a line segment
        dx, dy = x2 - x1, y2 - y1
        t = max(0, min(1, ((x - x1) * dx + (y - y1) * dy) / (dx * dx + dy * dy)))
        return math.hypot(x - x1 - t * dx, y - y1 - t * dy)

    strokes = [(-4, -10, -4, -20), (4, -10, 4, -20), (-4, -20, 4, -10)]   # the letter N
    for k in range(8):
        if k != 6:   # no tick at the top, where the N is
            cos, sin = math.cos(k * math.pi / 4), math.sin(k * math.pi / 4)
            start = 21 if k % 2 else 18
            strokes.append((start * cos, start * sin, 24 * cos, 24 * sin))

    def inside(x, y):
        d = math.hypot(x, y)
        return 24.3 <= d <= 26 or d <= 2.2 or any(near(x, y, *s) <= 1 for s in strokes)

    return [[inside((c + 0.5) / width * 60 - 30, (r + 0.5) / height * 60 - 30)
             for c in range(width)] for r in range(height)]


def sun_path_bitmap(width: int, height: int) -> list[list[bool]]:
    """Daylight: a tiny solid sun at the top of its dotted path over the horizon.

    Deliberately unlike the "sunny" picture, so it doesn't read as a forecast.
    """
    W, H = 90, 44            # drawing units, 1 unit = 1/72"; x is centred, y runs down
    SUN_Y, HORIZON = 12, 39
    RX, RY = 34, 26          # radii of the path, centred just above the horizon line
    dots = [(RX * math.cos(math.radians(a)), HORIZON - 1 - RY * math.sin(math.radians(a)))
            for a in range(0, 181, 9)]

    def inside(x, y):
        x, y = x * W / 2, (y + 1) * H / 2
        if abs(y - HORIZON) <= 1:
            return abs(x) <= 44
        d = math.hypot(x, y - SUN_Y)
        if d <= 5:
            return True
        # Distance from the nearest of the eight ray axes.
        off = (math.atan2(y - SUN_Y, x) + math.pi / 8) % (math.pi / 4) - math.pi / 8
        if 7 <= d <= 11 and abs(d * math.sin(off)) <= 0.8:
            return True
        return abs(x) > 14 and y < HORIZON and any(math.hypot(x - i, y - j) <= 1.1 for i, j in dots)

    return _bitmap(width, height, inside)


# --- Condition pictures -------------------------------------------------------
# Drawn in a space CANVAS_W x CANVAS_H units, 1 unit = 1/72", origin top centre.
# A picture is a list of layers, front first. A layer maps (x, y, c, r) -- position
# in units and dot column/row -- to True (ink), False (paper) or None (see through).

CANVAS_W, CANVAS_H = 90, 60


def _light(c, r):
    return c % 4 == (2 if r % 2 else 0)   # same grey as the moon's shadow


def _dark(c, r):
    return c % 4 == r % 2 * 2 or (r % 2 == 0 and c % 4 == 2)


def _cloud(cx, cy, size, dark=False):
    """Puffy flat-bottomed cloud, shaded along its lower right. Spans about 56 x 36 units."""
    def edge(x, y):   # signed distance to the outline, negative inside
        x, y = (x - cx) / size, (y - cy) / size
        puffs = min(math.hypot(x + 17, y - 4) - 11, math.hypot(x + 3, y + 5) - 16,
                    math.hypot(x - 15, y - 2) - 13)
        base = max(abs(x + 1) - 16, abs(y - 7) - 8)
        return max(min(puffs, base), y - 15) * size

    def layer(x, y, c, r):
        d = edge(x, y)
        if d > 0:
            return None
        if d > -1.7:
            return True
        below = edge(x + 5, y + 6) > -1.7 or edge(x, y + 6) > -1.7
        shadow = edge(x + 4, y + 7) > 0 or (below and y > cy + 6 * size)
        if dark:
            return _dark(c, r) if shadow else _light(c, r)
        return shadow and _light(c, r)
    return layer


def _sun(cx, cy, radius):
    """Shaded disc with tapering rays, alternately long and short."""
    def layer(x, y, c, r):
        x, y = x - cx, y - cy
        d = math.hypot(x, y)
        if d <= radius:
            return d > radius - 1.7 or (math.hypot(x + 4, y + 4) > radius and _light(c, r))
        step = math.pi / 6
        n = round(math.atan2(y, x) / step)
        off = abs(d * math.sin(math.atan2(y, x) - n * step))
        start, end = radius * 1.25, radius * (1.7 if n % 2 else 2.1)
        if start <= d <= end and off <= radius * 0.17 * (end - d) / (end - start) + 0.4:
            return True
        return None
    return layer


def _drop(cx, cy):
    """Raindrop: round below, pointed above, about 5 x 10 units."""
    def layer(x, y, c, r):
        x, y = abs(x - cx), y - cy
        inside = math.hypot(x, y - 2) <= 2.6 if y > 2 else y >= -5 and x <= 2.6 * (y + 5) / 7
        return True if inside else None
    return layer


def _flake(cx, cy, radius=6):
    """Six-armed snowflake."""
    def layer(x, y, c, r):
        x, y = x - cx, y - cy
        d = math.hypot(x, y)
        if d > radius:
            return None
        a = (math.atan2(y, x) + math.pi / 2 + math.pi / 6) % (math.pi / 3) - math.pi / 6
        along, across = d * math.cos(a), abs(d * math.sin(a))
        barb = abs(along - across * 0.8 - radius * 0.55) <= 0.6 and across <= radius * 0.35
        return True if across <= 0.6 or barb else None
    return layer


def _bolt(cx, cy):
    """Lightning bolt, about 14 x 26 units, with a white margin to stand off the cloud."""
    points = [(3, -13), (-6, 2), (-1, 2), (-4, 13), (7, -3), (1.5, -3), (7, -13)]

    def inside(x, y):
        hit = False
        for (x1, y1), (x2, y2) in zip(points, points[1:] + points[:1]):
            if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
                hit = not hit
        return hit

    def layer(x, y, c, r):
        x, y = x - cx, y - cy
        if inside(x, y):
            return True
        margin = any(inside(x + dx, y + dy) for dx in (-2, 0, 2) for dy in (-2, 0, 2))
        return False if margin else None
    return layer


def _mist(y0, left, right, phase):
    """One wavy horizontal band."""
    def layer(x, y, c, r):
        if left <= x <= right and abs(y - y0 - 1.8 * math.sin(x / 5 + phase)) <= 1.1:
            return True
        return None
    return layer


PICTURES = {
    "sunny": [_sun(0, 30, 14)],
    "partly_cloudy": [_cloud(-7, 39, 0.95), _sun(17, 20, 9.5)],
    "cloudy": [_cloud(-9, 37, 0.95), _cloud(18, 22, 0.8)],
    "overcast": [_cloud(-9, 37, 0.95, dark=True), _cloud(18, 22, 0.8, dark=True)],
    "rain": [_cloud(0, 21, 0.95)] + [_drop(x, y) for x, y in
             ((-20, 45), (-10, 53), (0, 45), (10, 53), (20, 45))],
    "sleet": [_cloud(0, 21, 0.95), _drop(-20, 45), _flake(-10, 53, 5.5), _drop(0, 45),
              _flake(10, 53, 5.5), _drop(20, 45)],
    "snow": [_cloud(0, 21, 0.95), _flake(-20, 45), _flake(-7, 53), _flake(7, 45), _flake(20, 53)],
    "thunderstorm": [_bolt(0, 44), _cloud(0, 21, 0.95, dark=True)]
                    + [_drop(x, y) for x, y in ((-21, 45), (-12, 53), (13, 53), (21, 45))],
    "fog": [_cloud(0, 18, 0.8), _mist(38, -32, 14, 0), _mist(38, 20, 34, 0),
            _mist(46, -38, -22, 2), _mist(46, -16, 36, 2), _mist(54, -30, 22, 4)],
}


def condition_bitmap(key: str, height: int, dots_per_unit: float) -> list[list[bool]]:
    """Picture for a condition key, `height` dots tall (CANVAS_H units).

    dots_per_unit is the horizontal scale, i.e. how many dots wide one unit is.
    """
    layers = PICTURES.get(key, PICTURES["cloudy"])
    width = round(CANVAS_W * dots_per_unit)
    bitmap = []
    for r in range(height):
        y = (r + 0.5) * CANVAS_H / height
        row = []
        for c in range(width):
            x = (c + 0.5) / dots_per_unit - CANVAS_W / 2
            ink = next((v for v in (layer(x, y, c, r) for layer in layers) if v is not None), False)
            row.append(bool(ink))
        bitmap.append(row)
    return bitmap
