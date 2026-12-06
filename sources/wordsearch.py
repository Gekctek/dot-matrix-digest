import random
import string

# Themed word lists — one is picked randomly each day
THEMES = {
    "Space":    ["ASTEROID", "NEBULA", "COMET", "GALAXY", "ORBIT", "PULSAR", "QUASAR", "MOON", "NOVA", "SATURN"],
    "Weather":  ["THUNDER", "BLIZZARD", "CYCLONE", "DRIZZLE", "FROST", "HAIL", "SQUALL", "SLEET", "HUMID", "GUST"],
    "Ocean":    ["CURRENT", "TRENCH", "CORAL", "KELP", "TIDAL", "DRIFT", "SHARK", "WHALE", "BUOY", "DEPTH"],
    "Geology":  ["MAGMA", "BASALT", "GRANITE", "SHALE", "QUARTZ", "FOSSIL", "MANTLE", "CRUST", "FAULT", "RIFT"],
    "Cooking":  ["SIMMER", "BLANCH", "SAUTE", "BRAISE", "MINCE", "JULIENNE", "ZEST", "BASTE", "GLAZE", "WHISK"],
    "Aviation": ["AILERON", "THRUST", "RUDDER", "STRUT", "FLAP", "PITCH", "TAXIWAY", "HANGAR", "BEACON", "STALL"],
}

DIRECTIONS = [
    (0, 1), (0, -1), (1, 0), (-1, 0),
    (1, 1), (1, -1), (-1, 1), (-1, -1),
]

SIZE = 13


def _place(grid, word, row, col, dr, dc) -> bool:
    cells = []
    for i, ch in enumerate(word):
        r, c = row + dr * i, col + dc * i
        if not (0 <= r < SIZE and 0 <= c < SIZE):
            return False
        if grid[r][c] not in ('.', ch):
            return False
        cells.append((r, c, ch))
    for r, c, ch in cells:
        grid[r][c] = ch
    return True


def generate(seed: int = None) -> dict:
    rng = random.Random(seed)
    theme, words = rng.choice(list(THEMES.items()))
    words = [w for w in words if len(w) <= SIZE]
    rng.shuffle(words)
    words = words[:10]

    grid = [['.' ] * SIZE for _ in range(SIZE)]

    placed = []
    for word in words:
        dirs = DIRECTIONS[:]
        rng.shuffle(dirs)
        success = False
        for dr, dc in dirs:
            positions = [(r, c) for r in range(SIZE) for c in range(SIZE)]
            rng.shuffle(positions)
            for row, col in positions:
                if _place(grid, word, row, col, dr, dc):
                    placed.append(word)
                    success = True
                    break
            if success:
                break

    # fill blanks with random letters
    for r in range(SIZE):
        for c in range(SIZE):
            if grid[r][c] == '.':
                grid[r][c] = rng.choice(string.ascii_uppercase)

    return {"theme": theme, "grid": grid, "words": sorted(placed)}
