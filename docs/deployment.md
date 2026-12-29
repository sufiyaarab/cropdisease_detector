# Deployment

Everything runs on free plans with no credit card:

| Part | Where | Notes |
| --- | --- | --- |
| API (`backend/`) | Render web service `cropdisease-api` | Sleeps after 15 min idle; first request takes ~1 min |
| App (`frontend/`) | Render static site `cropdisease-app` | Never sleeps |
| Landing (`landing/`) | Render static site `cropdisease-landing` | Links point at `APP_URL` |
| Database + photos | Supabase (Postgres + private bucket `scan-photos`) | Pauses after a week idle; the daily job prevents that |
| Model | Hugging Face `cropdiseasedetectors/crop-disease-model` | Downloaded at API start-up (`HF_MODEL_REVISION`) |
| Reminder emails | Brevo HTTP API | Render's free plan blocks SMTP |
| Daily job | GitHub Actions `reminders.yml` | Calls `POST /jobs/reminders` |

All services are defined in `render.yaml`. Database tables are created by `db/migrations/002_app_schema.sql`,
which the API applies by itself at start-up (or run `python scripts/migrate.py` from `backend/`).

## New model versions

The app and the model must agree on the plant and disease lists. `backend/app/pipeline/classes.py` (and
`ml/configs/classes.json`) say what the app expects; each model's `classes.json` says what it was trained on. If
they differ, the API refuses to start (ModelContractError) instead of giving wrong answers. On Render a failed
start keeps the previous version running, so a mismatch never takes the live app down.

**Same plants and diseases, better model** (retrained, new data, tuning): nothing in the code changes.
1. Train and upload with the notebook as a new tag (e.g. `v0.4.1`).
2. Check its `metrics.json` against the current version.
3. Render > cropdisease-api > Environment: set `HF_MODEL_REVISION` to the new tag. It downloads on restart.
   Locally: delete `backend/models/<old>` or point `MODEL_DIR` at the new folder.

**New plants or diseases** (e.g. aloe in `feature/new-plant-diseases`): the code and the model change together.
1. On the branch that changes `classes.py`, train the new model from that branch (the notebook reads
   `ml/configs/classes.json`) and upload it as a new tag (e.g. `v0.5`).
2. On the same branch: set `HF_MODEL_REVISION: v0.5` in `render.yaml`, add care plans in
   `backend/app/data/treatments.json`, and add the plants to `frontend/src/lib/crops.ts` and `PlantIcon.tsx`.
3. Merge only once the model is uploaded; merging redeploys the API with the new code and model together.
4. Saved data needs no migration: plants and scans store the crop and label names as text.

Old versions stay on Hugging Face as tags, so going back is one `HF_MODEL_REVISION` change (and, for a class
list change, reverting the merge).

## Changing things later

- New database change: add `db/migrations/003_....sql`. Never edit an applied migration.
- Faster scans: on a paid instance, set `TILE_SCAN=true` again.
- Reminder interval: `REMINDER_INTERVAL_DAYS` (default 14).

## Secrets

`DATABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, `HF_TOKEN`, `BREVO_API_KEY`, `SECRET_KEY` and `CRON_SECRET` live
only in Render (and `CRON_SECRET` as a GitHub Actions secret). The frontend only gets public values
(`VITE_API_BASE_URL`, `VITE_GOOGLE_CLIENT_ID`). Never commit `.env` files.
