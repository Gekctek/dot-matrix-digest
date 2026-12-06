from sources import gcal, gtasks


def fetch(config: dict) -> list[dict]:
    """Merge calendar events and tasks into a single sorted list."""
    items = []

    if config.get("calendar", {}).get("enabled", True):
        try:
            items += gcal.fetch(config.get("calendar", {}))
        except Exception as e:
            items.append({"type": "error", "source": "calendar", "title": f"Calendar unavailable: {e}"})

    if config.get("tasks", {}).get("enabled", True):
        try:
            items += gtasks.fetch(config.get("tasks", {}))
        except Exception as e:
            items.append({"type": "error", "source": "tasks", "title": f"Tasks unavailable: {e}"})

    # sort: timed events first (by time), then all-day events, then tasks
    def sort_key(item):
        if item["type"] == "event":
            if item.get("allday"):
                return (1, "")
            return (0, item["time"].strftime("%H:%M") if item.get("time") else "")
        if item["type"] == "task":
            if item.get("overdue"):
                return (0, "00:00")  # surface overdue tasks at top
            return (2, item.get("title", ""))
        return (3, "")

    items.sort(key=sort_key)
    return items
