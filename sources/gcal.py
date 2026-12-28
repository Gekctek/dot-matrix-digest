from datetime import date, datetime, timedelta
from googleapiclient.discovery import build
from auth.google import get_credentials


def fetch(config: dict) -> list[dict]:
    """Today's events and those in the next `upcoming_days` days, as a list of dicts.

    Each has a "date"; anything after today is advance notice.
    """
    creds_file = config.get("credentials_file", "credentials.json")
    token_file  = config.get("token_file", "token.json")
    creds = get_credentials(creds_file, token_file)
    service = build("calendar", "v3", credentials=creds)

    # Local midnight to midnight (system timezone), not UTC -- otherwise US evenings get cut off.
    now = datetime.now().astimezone()
    start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    end   = start + timedelta(days=1 + config.get("upcoming_days", 3))

    calendars = config.get("calendars", ["primary"])
    events = []

    for cal_id in calendars:
        result = service.events().list(
            calendarId=cal_id,
            timeMin=start.isoformat(),
            timeMax=end.isoformat(),
            singleEvents=True,
            orderBy="startTime",
        ).execute()

        for e in result.get("items", []):
            is_allday = "dateTime" not in e["start"]
            if is_allday:
                time = None
                day = date.fromisoformat(e["start"]["date"])
                # All-day events are matched in the calendar's own timezone, so the API can
                # return ones that ended yesterday or start after our last day.
                if date.fromisoformat(e["end"]["date"]) <= start.date() or day >= end.date():
                    continue
            else:
                time = datetime.fromisoformat(e["start"]["dateTime"]).astimezone()
                day = time.date()

            events.append({
                "type":    "event",
                # Google's name for the weekday off when a holiday falls on a weekend.
                "title":   e.get("summary", "(no title)").replace("(substitute)", "(observed)"),
                "date":    max(day, start.date()),   # already under way counts as today
                "time":    time,
                "allday":  is_allday,
                "location": e.get("location", ""),
            })

    return events
