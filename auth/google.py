"""
Shared Google OAuth2 helper.

First run: opens a browser to authorize. Saves token to token_path.
Subsequent runs: loads the saved token, refreshing if expired.

Setup:
  1. Go to Google Cloud Console → APIs & Services → Credentials
  2. Create an OAuth 2.0 Client ID (Desktop app)
  3. Download the JSON and save it as credentials.json (or set path in config)
  4. Enable Calendar API and Tasks API for your project
  5. Run `python auth/google.py` once to authorize
"""
import os
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from google_auth_oauthlib.flow import InstalledAppFlow

SCOPES = [
    "https://www.googleapis.com/auth/calendar.readonly",
    "https://www.googleapis.com/auth/tasks.readonly",
]


def get_credentials(credentials_file: str = "credentials.json", token_file: str = "token.json") -> Credentials:
    creds = None

    if os.path.exists(token_file):
        creds = Credentials.from_authorized_user_file(token_file, SCOPES)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(credentials_file, SCOPES)
            creds = flow.run_local_server(port=0)
        with open(token_file, "w") as f:
            f.write(creds.to_json())

    return creds


if __name__ == "__main__":
    creds = get_credentials()
    print("Authorization successful. Token saved to token.json")
