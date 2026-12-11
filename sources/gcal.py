from datetime import datetime, timedelta
from googleapiclient.discovery import build
from auth.google import get_credentials


def fetch(config: dict) -> list[dict]:
    """Return today's calendar events as a list of dicts."""
    creds_file = config.get("credentials_file", "credentials.json")
    token_file  = config.get("token_file", "token.json")
    creds = get_credentials(creds_file, token_file)
    service = build("calendar", "v3", credentials=creds)

    # Local midnight to midnight (system timezone), not UTC -- otherwise US evenings get cut off.
    now = datetime.now().astimezone()
    start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    end   = start + timedelta(days=1)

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
            start_raw = e["start"].get("dateTime") or e["start"].get("date")
            is_allday  = "date" in e["start"] and "dateTime" not in e["start"]
            dt = None
            if not is_allday:
                dt = datetime.fromisoformat(start_raw).astimezone()

            events.append({
                "type":    "event",
                "title":   e.get("summary", "(no title)"),
                "time":    dt,
                "allday":  is_allday,
                "location": e.get("location", ""),
            })

    return events
