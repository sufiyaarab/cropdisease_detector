# Crop Disease Monitoring Platform (G24-1)

Base code for the capstone app. It follows the team's user-flow diagram:

```
Login / Sign up -> Home -> Disease detection:  Scan plant -> Validate photo and crop -> AI analysis -> Results -> Care plan -> Save plant
                        -> My plants:          Saved plants -> Plant page (photo history) -> Add new photo / updated care plan
                        -> Local outbreaks:    Enter postal code -> View alerts
```

Everything runs on your laptop with no accounts or keys. The AI model, the database and
the login system are stand-ins for now (see "What is real and what is a stand-in").

## Run it (about 5 minutes)

You need Python 3.11+ and Node 20+.

**Terminal 1: backend**
```bash
cd backend
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
uvicorn app.main:app --reload    # http://localhost:8000  (API docs at /docs)
```

**Terminal 2: frontend**
```bash
cd frontend
npm install
npm run dev                      # http://localhost:5173
```

Open http://localhost:5173 and tap **Log in as demo user** (`demo@example.com` / `demo-password`), or create your own account, then scan a leaf photo.
Accounts and saved plants are wiped whenever the backend restarts; the demo account is recreated each time.
For the admin page (plant requests, area alerts, treatment table), log in as `admin@example.com` / `admin-password`, or list your own sign-up emails in `ADMIN_EMAILS`.

**Windows notes:** activate the environment with `.venv\Scripts\activate` instead of the `source` line. If `npm` is "not recognized", install Node.js LTS from nodejs.org and open a new terminal. http://localhost:8000 shows a 404 on purpose; use http://localhost:8000/docs.
To test on a phone, run `npm run dev -- --host` and set `VITE_API_BASE_URL` and `ALLOWED_ORIGINS` to your laptop's network address.

## Run the tests

To also run every backend test against PostgreSQL (CI does this), set `TEST_DATABASE_URL` to an empty
throwaway database, e.g. `TEST_DATABASE_URL=postgresql://postgres:postgres@localhost:5432/app_test pytest -q`.


```bash
cd backend && pytest -q && ruff check .
cd frontend && npm test && npm run build
```

## Where things are

| Folder | What it holds | Owner |
| --- | --- | --- |
| `frontend/` | React + TypeScript app (Vite). One file per screen in `src/pages/` | Frontend |
| `backend/app/api/` | One file per flow: `auth`, `scans`, `plants`, `outbreaks`, `requests`, `admin` | Backend |
| `backend/app/alerts/` | Area alert rule (ER-11): 5+ gardeners, same problem, same postal area, 14 days | Backend |
| `backend/app/pipeline/` | Photo validation, model interface, diagnosis logic | Backend + ML |
| `backend/app/treatment/` | Care plan engine and its data | Treatment |
| `backend/app/store.py` | In-memory data store (to be replaced by Supabase) | Backend |
| `contracts/` | `openapi.json` (API contract) and `model_io.md` (model contract) | Lead |
| `db/migrations/` | Draft Supabase schema | Backend |
| `ml/` | Empty: training notebooks and code go here | ML |
| `docs/` | Flow-to-code map, validation rules, disease pictures and severity (`disease-visuals.md`) | Everyone |

## What is real and what is a stand-in

| Part | Status | Replace with |
| --- | --- | --- |
| Screens, navigation, form checks | Real | n/a |
| Photo checks (type, size, blur, brightness) on phone and server | Real, thresholds need tuning on field photos | n/a |
| Photo resize to about 1 MB and GPS removal | Real | n/a |
| "Is this a leaf?" check | Placeholder (counts green pixels) | Trained crop gate, then YOLOv8n detector (Tier 2) |
| AI model | **Stub: gives made-up answers** | EfficientNet-B0 from Hugging Face Hub (`pipeline/model.py`) |
| Confidence threshold (0.70) and "not sure" screen | Real | n/a |
| Care plans | Draft text, practices only. Each step is checked for a legal basis and a dated, signed-off source (E6); none are reviewed yet, so all show as drafts | Admins fill in sources and reviews on the admin page |
| Severity estimate | Placeholder (counts brown and yellow pixels on the leaf) | Checked against hand-marked photos, then the leaf detector (Tier 2) |
| Disease pictures | Drawings with draft captions | Licensed photos, credited, expert-checked stages |
| Login and data storage | Real: Supabase PostgreSQL + private Storage bucket when `DATABASE_URL` is set (`app/store_pg.py`); in memory otherwise | n/a |
| My plants | Garden view (themes, planters, drag to arrange) and list view | n/a |
| Reminders | Real: daily job (`.github/workflows/reminders.yml`) adds in-app notifications and sends one email per person every 14 days (Brevo) | n/a |
| Hosting | `render.yaml` (Render free plan): API + app + landing page. Steps: `docs/deployment.md` | n/a |
| Outbreak alerts | Real rule: opt-in scan reports become a pending alert, shown only after an admin approves it. Sample data still shown too while `OUTBREAK_SAMPLE_DATA=true` | Turn sample data off once real reports exist |
| Requests for unsupported plants | Real: recorded from the scan page and from unsupported-crop scans, summarised for admins (ER-13) | n/a |
| "AI focus" heatmap | Real, made only when the user taps it, so scans stay fast (E1) | Grad-CAM later |

## Rules of the road

- The API shape lives in three places that must change together: `backend/app/schemas.py`, `frontend/src/api/types.ts`, `contracts/openapi.json` (regenerate with `scripts/export_openapi.sh`).
- Settings for the new features (all optional): `ADMIN_EMAILS` (comma separated), `OUTBREAK_MIN_REPORTERS` (5), `OUTBREAK_WINDOW_DAYS` (14), `ALLOWABLE_LIST_VERSION` (blank, so no pesticide product can pass the legal check), `REVIEW_VALID_DAYS` (365), `ATTENTION_ON_DEMAND` (true).
- Never commit keys. Copy `.env.example` to `.env` (backend) or `.env.local` (frontend).
- The team plan for branches, reviews and milestones is in the "G24-1 GitHub base plan" doc.
