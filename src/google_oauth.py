"""Authorize a Google Desktop OAuth client for local YouTube access."""

import json
import os

from dotenv import load_dotenv
from google_auth_oauthlib.flow import InstalledAppFlow

if __package__:
    from .paths import PROJECT_ROOT
else:
    from paths import PROJECT_ROOT


def authorize(scopes):
    client_path = PROJECT_ROOT / "client.json"
    if client_path.is_file():
        config = json.loads(client_path.read_text(encoding="utf-8-sig"))
        if "installed" not in config:
            raise RuntimeError("client.json must contain a Google Desktop app OAuth client.")
    else:
        load_dotenv(PROJECT_ROOT / ".env")
        client_id = os.environ.get("YOUTUBE_CLIENT_ID")
        client_secret = os.environ.get("YOUTUBE_CLIENT_SECRET")
        if not client_id or not client_secret:
            raise RuntimeError("Place your Google Desktop app OAuth client.json in the project root.")
        config = {
            "installed": {
                "client_id": client_id,
                "client_secret": client_secret,
                "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                "token_uri": "https://oauth2.googleapis.com/token",
                "redirect_uris": ["http://localhost"],
            }
        }

    flow = InstalledAppFlow.from_client_config(config, scopes)
    print("YouTube auth: Choose the upload channel and approve access in your browser.", flush=True)
    credentials = flow.run_local_server(port=0, prompt="consent")
    if not credentials.refresh_token:
        raise RuntimeError("Google did not issue a refresh token.")
    print("YouTube auth: Authorization succeeded.", flush=True)
    return credentials
