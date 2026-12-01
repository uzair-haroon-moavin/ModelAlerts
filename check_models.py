"""
Atlas Cloud model watcher.

Calls the public Atlas Cloud model list (GET, no API key needed), checks
the models listed in watched_models.json, and emails you when one of them
disappears from the list (deprecated/removed), gets hidden from the
console, or comes back.

You get one email per change, not one every run: the last known status is
saved in state.json.

Standard library only. Settings come from environment variables
(GitHub Secrets):
  SMTP_USER      Gmail address that sends the alert
  SMTP_PASSWORD  Gmail App Password
  EMAIL_TO       recipient address(es), comma-separated
  SMTP_HOST      optional, default smtp.gmail.com
  SMTP_PORT      optional, default 587
"""

import difflib
import json
import os
import smtplib
import sys
import urllib.request
from datetime import datetime, timezone
from email.mime.text import MIMEText
from pathlib import Path

API_URL = "https://api.atlascloud.ai/api/v1/models"
HERE = Path(__file__).parent
CONFIG_FILE = HERE / "watched_models.json"
STATE_FILE = HERE / "state.json"


def fetch_models():
    req = urllib.request.Request(
        API_URL,
        headers={"Accept": "application/json", "User-Agent": "atlas-model-watch/1.0"},
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        payload = json.load(resp)

    data = payload.get("data")
    if str(payload.get("code")) != "200" or not isinstance(data, list) or not data:
        raise RuntimeError(f"Unexpected API response (code={payload.get('code')})")

    return {
        m["model"]: {
            "displayName": m.get("displayName"),
            "display_console": m.get("display_console"),
        }
        for m in data
        if m.get("model")
    }


def status_of(model_id, models):
    if model_id not in models:
        return "missing"
    if models[model_id].get("display_console") is False:
        return "hidden"
    return "available"


def send_email(subject, body):
    user = os.environ.get("SMTP_USER")
    password = os.environ.get("SMTP_PASSWORD")
    to = [x.strip() for x in os.environ.get("EMAIL_TO", "").split(",") if x.strip()]
    if not (user and password and to):
        print("Email not configured, printing instead:\n" + subject + "\n\n" + body)
        return

    msg = MIMEText(body, "plain", "utf-8")
    msg["Subject"] = subject
    msg["From"] = user
    msg["To"] = ", ".join(to)

    host = os.environ.get("SMTP_HOST", "smtp.gmail.com")
    port = int(os.environ.get("SMTP_PORT", "587"))
    with smtplib.SMTP(host, port, timeout=60) as s:
        s.starttls()
        s.login(user, password)
        s.sendmail(user, to, msg.as_string())
    print(f"Email sent to {', '.join(to)}")


def main():
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    watched = json.loads(CONFIG_FILE.read_text())["models"]

    try:
        models = fetch_models()
    except Exception as e:
        send_email(
            "[Atlas Watch] Could not fetch Atlas model list",
            f"Checked at {now}\n\nError: {e}\n\n"
            "This is probably a temporary API problem. Nothing was changed.",
        )
        sys.exit(1)

    old_state = json.loads(STATE_FILE.read_text()) if STATE_FILE.exists() else {}
    new_state = {}
    alerts = []

    for model_id in watched:
        new = status_of(model_id, models)
        old = old_state.get(model_id)  # None on first run for this model
        new_state[model_id] = new

        if new == old:
            continue

        if new == "missing":
            if old is None:
                close = difflib.get_close_matches(model_id, models.keys(), n=5, cutoff=0.5)
                hint = ("\n  Similar IDs on Atlas: " + ", ".join(close)) if close else ""
                alerts.append(
                    f"NOT FOUND: {model_id}\n"
                    f"  This ID is not in the Atlas model list. Check the spelling in "
                    f"watched_models.json, or the model is already gone.{hint}"
                )
            else:
                alerts.append(
                    f"DEPRECATED / REMOVED: {model_id}\n"
                    f"  It was {old} last check and is no longer in the Atlas model list."
                )
        elif new == "hidden":
            alerts.append(
                f"HIDDEN: {model_id}\n"
                f"  Still in the list but hidden from the Atlas console "
                f"(display_console=false). It may be about to be removed."
            )
        elif new == "available" and old in ("missing", "hidden"):
            alerts.append(f"BACK: {model_id} is available again (was {old}).")
        else:
            print(f"{model_id}: {new} (first check)")

    if alerts:
        problems = sum(1 for m in watched if new_state[m] != "available")
        subject = f"[Atlas Watch] {problems} watched model(s) need attention" if problems \
            else "[Atlas Watch] Watched models are available again"
        body = (
            f"Checked at {now}\n\n"
            + "\n\n".join(alerts)
            + "\n\nCurrent status:\n"
            + "\n".join(f"  {m}: {new_state[m]}" for m in watched)
        )
        send_email(subject, body)
    else:
        print(f"{now}: no change. " + ", ".join(f"{m}={new_state[m]}" for m in watched))

    STATE_FILE.write_text(json.dumps(new_state, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
