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
