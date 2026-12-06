from datetime import datetime
from googleapiclient.discovery import build
from auth.google import get_credentials


def fetch(config: dict) -> list[dict]:
    """Return incomplete tasks with a due date of today or earlier. Skips tasks with no due date and future tasks."""
    creds_file = config.get("credentials_file", "credentials.json")
    token_file  = config.get("token_file", "token.json")
    creds = get_credentials(creds_file, token_file)
    service = build("tasks", "v1", credentials=creds)

    today = datetime.now().date()  # local date; due dates below are plain calendar dates
    task_lists = config.get("task_lists", ["@default"])
    tasks = []

    for list_id in task_lists:
        result = service.tasks().list(
            tasklist=list_id,
            showCompleted=False,
            showHidden=False,
            maxResults=50,
        ).execute()

        for t in result.get("items", []):
            due_str = t.get("due")
            due_date = None
            overdue = False

            if not due_str:
                continue

            # Google stores a task's due date as midnight UTC; the date part is the day the user picked.
            due_date = datetime.fromisoformat(due_str.replace("Z", "+00:00")).date()
            if due_date > today:
                continue

            tasks.append({
                "type":    "task",
                "title":   t.get("title", "(untitled)"),
                "due":     due_date,
                "overdue": due_date < today,
                "notes":   t.get("notes", ""),
            })

    return tasks
