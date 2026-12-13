# Deployment Guide

This document contains everything needed to run and redeploy the Guitar Tab Transcriber.
I'm not gonna remember anything if I revisit this project haha.

---

## Architecture

| Service | Platform | URL |
|---|---|---|
| Frontend | Netlify (auto-deploys from `main`) | https://guitar-tab-transcriber.netlify.app |
| Backend | GCP Cloud Run | https://guitar-tab-transcriber-jzx4ocz7eq-uc.a.run.app |

---

## Running Locally

### Backend

```bash
cd backend
python -m venv venv
venv\Scripts\activate       # Windows
# source venv/bin/activate  # Mac/Linux
pip install -r requirements.txt
pip install --no-deps basic-pitch==0.4.0
uvicorn main:app --reload
```

Backend runs at `http://localhost:8000`

> The frontend reads `VITE_API_URL` from `frontend/.env.development` (`http://localhost:8000`) in dev and `frontend/.env.production` (Cloud Run URL) in production. Use `frontend/.env.local` for personal overrides; it is gitignored. No component edits are needed when switching environments.

### Frontend

```bash
cd frontend
npm install
npm run dev
```

Frontend runs at `http://localhost:5173`

---

## Redeploying Backend to GCP Cloud Run

Run these commands from inside the `backend/` folder with `venv` active.

### Step 1 — Authenticate

```bash
gcloud auth login
gcloud config set project project-84038f5c-e763-41de-8bb
```

### Step 2 — Build the Docker image

```bash
gcloud builds submit --tag gcr.io/project-84038f5c-e763-41de-8bb/guitar-tab-transcriber:onnx-$(git rev-parse --short HEAD) . --service-account=projects/project-84038f5c-e763-41de-8bb/serviceAccounts/cloud-run-sa@project-84038f5c-e763-41de-8bb.iam.gserviceaccount.com --default-buckets-behavior=REGIONAL_USER_OWNED_BUCKET
```

The image intentionally excludes TensorFlow. Basic Pitch uses its bundled
`nmp.onnx` model through ONNX Runtime.

### Step 3 — Deploy a 0%-traffic revision

Deploy without shifting production traffic, and give the revision a tag so it
gets its own URL:

```bash
gcloud run deploy guitar-tab-transcriber \
  --image gcr.io/project-84038f5c-e763-41de-8bb/guitar-tab-transcriber:<tag> \
  --region us-central1 \
  --no-traffic \
  --tag <tag> \
  --revision-suffix <tag> \
  --cpu 2 --memory 2Gi \
  --concurrency 1 --timeout 900 \
  --no-cpu-throttling --cpu-boost \
  --min-instances 0 --max-instances 1 \
  --port 8080 \
  --allow-unauthenticated \
  --startup-probe=initialDelaySeconds=5,timeoutSeconds=5,periodSeconds=5,failureThreshold=60,httpGet.path=/health,httpGet.port=8080 \
  --service-account=cloud-run-sa@project-84038f5c-e763-41de-8bb.iam.gserviceaccount.com
```

Cloud Run prints the tagged URL:

```text
https://<tag>---guitar-tab-transcriber-jzx4ocz7eq-uc.a.run.app
```

Check the canary:

```bash
curl https://<tag>---guitar-tab-transcriber-jzx4ocz7eq-uc.a.run.app/health
```

Expected:

```json
{"status":"ok","model_loaded":true,"model_type":"ONNX","warmup_ready":false}
```

`warmup_ready` flips to `true` after the one-time librosa/numba JIT warmup
(~30–40s). The frontend calls `POST /warmup` on page load, so the warmup
usually finishes before the user uploads a file.

### Step 4 — Promote to production

When the canary looks good:

```bash
gcloud run services update-traffic guitar-tab-transcriber --region us-central1 --to-latest
```

This sends 100% of traffic to the newest revision. Tagged revisions keep their
URLs and do not receive production traffic.

To roll back to the previous TensorFlow revision:

```bash
gcloud run services update-traffic guitar-tab-transcriber --region us-central1 --to-revisions guitar-tab-transcriber-00001-xpx=100
```

### Step 5 — Update frontend if the URL changed

The canonical service URL does not change between deploys, so this is only
needed if the service is recreated. Update `frontend/.env.production` and push
to GitHub. Netlify auto-deploys. You can also set `VITE_API_URL` as a Netlify
environment variable to override the committed value.

---

## Redeploying Frontend to Netlify

Netlify auto-deploys whenever you push to `main`. No manual steps needed.

If you need to reconnect the repo:
1. Go to [netlify.com](https://netlify.com)
2. Add new site → Import from GitHub
3. Base directory: `frontend`
4. Build command: `npm run build`
5. Publish directory: `frontend/dist`

---

## GCP Project Details

| Field | Value |
|---|---|
| Project ID | `project-84038f5c-e763-41de-8bb` |
| Project Number | `531130921984` |
| Region | `us-central1` |
| Service Account | `cloud-run-sa@project-84038f5c-e763-41de-8bb.iam.gserviceaccount.com` |
| Container Registry | `gcr.io/project-84038f5c-e763-41de-8bb/guitar-tab-transcriber` |

---

## Monitoring

- **GCP Cloud Run logs** — [console.cloud.google.com](https://console.cloud.google.com) → Cloud Run → guitar-tab-transcriber → Logs
- **GCP Metrics** — same page → Metrics tab (memory, CPU, request count)
- **Netlify deploys** — [netlify.com](https://netlify.com) → guitar-tab-transcriber → Deploys

---

## Notes

- GCP Cloud Run free tier: 2 million requests/month, resets monthly. Will not cost anything for a low traffic portfolio project.
- Set a budget alert in GCP Billing to get notified before any charges occur.
- Cloud Run scales to zero when idle (`min-instances=0`). The first request after inactivity pays a ~9s container start plus a one-time ~30–40s librosa/numba JIT warmup. Later requests on the same instance take ~2–3s.
- The frontend calls `POST /warmup` on page load and shows a "warming up" state until `/health` reports `warmup_ready: true`.
- The keep-alive ping in `UploadSection.tsx` fires every 10 minutes to reduce cold starts while the page is open.
- The backend uses ONNX Runtime instead of TensorFlow. Basic Pitch's bundled `nmp.onnx` model produces the same output as the TensorFlow model on the test fixtures.
- `concurrency=1` keeps each instance on a single transcription at a time; the workload is CPU-bound and jobs are stored in memory.
- The alphaTab Vite plugin generates `frontend/public/font/` and `frontend/public/soundfont/` during dev and build. They are gitignored and recreated automatically by Netlify, so do not commit them.
- Do NOT push `venv/` to GitHub. The `.gcloudignore` excludes it from GCP builds too.