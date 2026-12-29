# Flow-to-code map

Each box in the user-flow diagram, and the files that implement it.

| Flow | Box in the diagram | Screen (frontend/src/pages) | API call | Backend file |
| --- | --- | --- | --- | --- |
| Start | Landing page ("Try the demo" opens the app as a guest) | `landing/index.html` | none | none |
| Start | Use the app without an account (guest) | `auth/AuthContext.tsx` (`RequireSession`) | `POST /auth/guest` | `api/auth.py` |
| Start | Login / Sign up, any time (top bar), with Google or email; a guest's scans move to the account | `LoginPage.tsx`, `components/GoogleButton.tsx` | `POST /auth/signup`, `POST /auth/login`, `POST /auth/google` (all take `guest_token`) | `api/auth.py` |
| Start | Home page | `HomePage.tsx` | none | none |
| Disease detection | Pick the plant (picture cards, search, last used first) | `ScanPage.tsx`, `components/CropPicker.tsx`, `lib/crops.ts` | none | none |
| Disease detection | Scan plant (take / upload picture) | `ScanPage.tsx` | none yet | none |
| Disease detection | Validate photo and crop | `ScanPage.tsx` + `lib/image.ts`, `lib/validation.ts` | `POST /scans` | `pipeline/validate.py` |
| Disease detection | AI analysis (disease, pest or healthy) | `ScanPage.tsx` (waiting state) | `POST /scans` | `pipeline/model.py`, `pipeline/diagnose.py` |
| Disease detection | Results (diagnosis + confidence) | `ResultPage.tsx` | `GET /scans/{id}` | `api/scans.py` |
| Disease detection | Care plan (treatment and Ontario guidelines) | `ResultPage.tsx` | part of the scan result | `treatment/engine.py` |
| My plants | Needs an account; guests see a sign-up prompt | `auth/AuthContext.tsx` (`RequireAccount`), `ResultPage.tsx` | 403 `account_required` | `deps.registered_user` |
| My plants | My plants: the garden (themes, planters, arrange) or a list | `PlantsPage.tsx`, `components/garden/` | `GET /garden`, `PUT /garden/settings`, `PUT /garden/layout`, `PATCH /plants/{id}` | `api/plants.py` |
| My plants | Bi-weekly reminder: bell in the top bar + one email | `components/NotificationBell.tsx` | `GET /notifications`, `POST /notifications/read`, `GET/PUT /me/preferences`, `POST /jobs/reminders` | `api/notifications.py`, `notify/reminders.py` |
| My plants | Plant page (photo history and results) | `PlantPage.tsx` | `GET /plants/{id}`, `GET /scans/{id}/photos/{n}` | `api/plants.py`, `api/scans.py` |
| My plants | Add new photo (monitor progress) | `ScanPage.tsx?plant=ID` | `POST /scans` with `plant_id` | `api/scans.py` |
| My plants | Update care plan (if condition changes) | `ResultPage.tsx`, `PlantPage.tsx` | `changed_from` in the scan result | `api/scans.py`, `api/plants.py` |
| Local outbreaks | Check local outbreaks (enter postal code) | `OutbreaksPage.tsx` | `GET /outbreaks?postal_code=` | `api/outbreaks.py` |
| Local outbreaks | View alerts (map and list: your area, nearby areas, prevention tips) | `OutbreaksPage.tsx`, `components/OutbreakMap.tsx` | same | same |
| Local outbreaks | Share a result with local alerts (opt-in, accounts only) | `ResultPage.tsx` (`ShareCard`) | `POST /scans/{id}/share` | `api/scans.py`, `store.add_report` |
| Local outbreaks | Admin reviews proposed alerts (5+ people, same problem and area, 14 days) | `AdminPage.tsx` | `GET /admin/alerts`, `POST /admin/alerts/{id}` | `api/admin.py`, `alerts/rule.py` |
| Disease detection | Ask for a plant we don't support yet | `ScanPage.tsx` (`RequestPlant`) | `POST /requests` | `api/requests.py` |
| Disease detection | "AI focus" heatmap, made when tapped | `DiseaseVisuals.tsx` (`SpotPhoto`) | `POST /scans/{id}/attention` | `api/scans.py` |
| Admin | Plant request summary, treatment table checks and edits | `AdminPage.tsx` | `GET /admin/requests`, `GET/PUT /admin/treatments/{label}`, `GET /admin/treatments/log` | `api/admin.py`, `treatment/table.py` |

Taken from the second flow diagram:

- **Unable to identify, retake photo**: a photo that fails a check is marked with the reason and a tip, with a "Remove and retake" button. A low-confidence result shows a "We are not sure" screen with a "Retake photo" button.
- **Multiple results by confidence**: the results screen lists the top three matches with their confidence.
- **Save plant after the care plan**, which leads to My plants.

# Validation rules

Every check runs twice: on the phone for instant feedback, and on the server because the phone cannot be trusted.

| What | Rule | Message code |
| --- | --- | --- |
| Email | Looks like an email address | `invalid_email` |
| Password | 8 to 128 characters | `invalid_request` |
| Crop | tomato, apple or corn | `unsupported_crop` |
| Photo count | 1 to 3 | `wrong_photo_count` |
| Photo type | JPEG, PNG or WebP, and the file really is an image | `unsupported_type`, `unreadable_image` |
| Photo size | Up to 8 MB on the server (the phone shrinks to about 1 MB first) | `file_too_large` |
| Photo resolution | Shortest side at least 224 px | `too_small` |
| Brightness | Average brightness between 40 and 225 (0 to 255 scale) | `too_dark`, `too_bright` |
| Sharpness | Variance of Laplacian at least 40 | `too_blurry` |
| Leaf present | At least 12% plant-coloured pixels (placeholder) | `not_a_plant` |
| Confidence | Top match at least 0.70, otherwise "not sure" and no care plan | status `not_sure` |
| Saved plant | Name 1 to 60 characters; a new photo must be the same crop | `name_required`, `crop_mismatch` |
| Postal code | Canadian format, Ontario only (K, L, M, N, P); only the first 3 characters are used | `invalid_postal_code`, `outside_ontario` |
| Guests | Can scan, see results and outbreaks; saving plants and sharing need an account | `account_required` (403) |
| Sharing | Only a confident disease or pest result, once per scan | `nothing_to_share`, `already_shared` |
| Outbreak alert | At least 2 different accounts, same problem, same postal area, last 30 days (`OUTBREAK_MIN_REPORTERS`, `OUTBREAK_WINDOW_DAYS`) | none |
| Google sign-in | Token signed by Google, for our client ID, with a verified email | `google_token_invalid`, `google_email_unverified`, `google_not_configured` |
| Privacy | Users can only read their own scans, photos and plants | 404 |

Thresholds live in `backend/app/config.py` and `frontend/src/lib/validation.ts`. Keep them the same.

# Local outbreaks: how alerts are made

1. After a confident disease or pest result, a signed-in person can tap **Share anonymously**. Only the problem,
   the crop, the date and the first 3 postal code characters are stored (`store.add_report`). Never an address,
   GPS, name or photo.
2. `GET /outbreaks?postal_code=` groups the last 30 days of reports by postal area and problem. A group becomes an
   alert once **2 different accounts** reported it, so one person cannot raise an alert or be singled out.
   Guests cannot share, which stops one person from making many guest sessions to fake reports.
3. Alerts in the searched area are "your area"; areas within 25 km (or with the same first two characters when a
   centre is unknown) are "nearby".
4. The map places each postal area at its centre from `backend/app/data/fsa_centroids.json`. The file in the repo
   is a small hand-made starter (Durham Region and the sample areas). Build the full Ontario list once with
   `scripts/build_fsa_centroids.py` (instructions at the top of the script). Map tiles: OpenStreetMap, no key.
5. Sample alerts (`data/outbreaks.json`) are shown next to real ones, marked "Sample", until
   `OUTBREAK_SAMPLE_DATA=false`.
