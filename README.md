# Atlas model watch

Emails you when a model you use is removed from Atlas Cloud.

It calls `GET https://api.atlascloud.ai/api/v1/models`, a public endpoint that needs no API key or Bearer token, and checks the models in `watched_models.json`:

- `zai-org/glm-5.3-flash`
- `qwen/qwen3.5-flash`

You get one email for each change, not one on every run. The email tells you:

- **DEPRECATED / REMOVED**: the model was in the list before and now it's gone.
- **HIDDEN**: the model is still in the list but hidden from the Atlas console, which may be an early sign it will be removed.
- **BACK**: a missing or hidden model is available again.
- **NOT FOUND** (first run only): the model ID isn't in the list. The email suggests similar IDs.
- **Could not fetch**: the Atlas API was down or returned bad data.

## Files

| File | Purpose |
|---|---|
| `check_models.py` | The script (Python standard library only, nothing to install) |
| `watched_models.json` | The models to watch. Edit this to add or remove models |
| `.github/workflows/atlas-model-watch.yml` | Runs the script every 6 hours on GitHub |
| `state.json` | Created automatically. Last known status of each model |

## Setup (about 10 minutes)

1. **Create a private GitHub repo** and upload everything in this folder, including the `.github` folder. Hidden folders can be skipped when you drag files into the GitHub web page, so check that `.github/workflows/atlas-model-watch.yml` actually appears in the repo.
2. **Create a Gmail App Password** for the Gmail account that will send the alerts: Google Account → Security → 2-Step Verification (turn it on) → App passwords → create one and copy the 16 characters.
3. **Add three secrets** in the repo under Settings → Secrets and variables → Actions → New repository secret:
   - `SMTP_USER`: the sending Gmail address
   - `SMTP_PASSWORD`: the App Password from step 2
   - `EMAIL_TO`: the address that should receive alerts. Separate several addresses with commas.
4. **Run it once by hand:** open the Actions tab, choose "Atlas model watch", click "Run workflow", and check that the run turns green.
   - If a model ID is wrong, you'll get a NOT FOUND email right away with similar IDs. Fix `watched_models.json` and run it again.
   - To test the email itself, temporarily add a fake ID such as `test/does-not-exist` to `watched_models.json` and run the workflow.

From then on it runs every 6 hours on its own.

## Test on your own PC (optional)

```powershell
python check_models.py
```

If the email variables aren't set, the alert is printed in the terminal instead of being sent.

## Notes

- Keep the repo private. In a public repo, GitHub turns off scheduled workflows after 60 days with no activity.
- A private repo gets 2,000 free Actions minutes per month. Running every 6 hours uses about 120 of them.
- GitHub cron runs can be delayed by several minutes. That doesn't matter for this job.
