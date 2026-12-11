"""Apply the timezone from config.yaml to this process.

The digest prints local times (header, calendar, sunrise), so it should use the
configured timezone rather than whatever the host machine happens to be set to.
"""
import os
import time


def apply(config: dict) -> None:
    tz = (config.get("schedule") or {}).get("timezone")
    if tz:
        os.environ["TZ"] = tz
        time.tzset()
