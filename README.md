# CarDataset Pipeline — Web UI

A browser-based dashboard for managing and monitoring the car image dataset collection pipeline.

---

## File Structure

```
your-project/
│
├── pipeline.py                  ← your original pipeline script (rename to this)
├── server.py                    ← FastAPI backend (this file)
├── frontend/
│   └── index.html               ← SPA dashboard (this file)
├── temp_uploads/                ← auto-created for Excel uploads
└── Dataset_coll/                ← pipeline output (auto-created)
```

---

## Setup

### 1. Rename your pipeline script
Rename your existing pipeline script to `pipeline.py` and place it in the same directory as `server.py`.

### 2. Install dependencies
```bash
pip install fastapi uvicorn python-multipart openpyxl yt-dlp opencv-python ultralytics
```

### 3. Run the server
```bash
python server.py
```

### 4. Open the dashboard
```
http://localhost:8000
```

---

## Views

| View | URL Fragment | Purpose |
|---|---|---|
| Dashboard | `#dashboard` | Live overview of all jobs + log feed |
| New Job | `#new-job` | 4-step wizard to launch a job |
| Jobs | `#jobs` | Full job queue (running/done/failed) |
| Job Detail | click a job | Per-entry & per-video drill-down + live log |
| Frame Viewer | `#frames` | Browse saved/final/ignored/deduped images |
| Stats | `#stats` | Per-model charts & per-video breakdown |

---

## New Job Workflow

1. **Upload Excel** — drop your `.xlsx` file (same format as before)
2. **Review Entries** — select/deselect Make+Model entries to include
3. **Select Videos** — per entry: see all matched videos, pick how many to process (default: all)
4. **Launch** — confirm summary and start the job

---

## API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| POST | `/api/excel/upload` | Upload and parse Excel file |
| GET | `/api/excel/entries` | Get last parsed entries |
| POST | `/api/scan` | Scan a YouTube channel for matched videos |
| POST | `/api/jobs` | Create and start a new job |
| GET | `/api/jobs` | List all jobs |
| GET | `/api/jobs/{id}` | Get job detail |
| GET | `/api/jobs/{id}/logs?from_index=N` | Poll job logs (used for live streaming) |
| DELETE | `/api/jobs/{id}` | Cancel a job |
| GET | `/api/frames/{make}/{model}` | List frame files |
| GET | `/api/frames/{make}/{model}/image/{folder}/{filename}` | Serve a frame image |
| GET | `/api/stats` | Dataset statistics |
| GET | `/api/dataset/tree` | Available makes/models tree |

---

## Demo Mode

If `pipeline.py` is not found, the server runs in **demo mode** — all API calls return simulated data so you can explore the UI without running the full pipeline.

---

## Notes

- Jobs run in **background threads** — the server stays responsive while processing
- Log output is captured from `sys.stdout` and exposed via polling (`/api/jobs/{id}/logs`)
- The frontend polls every **1.5 seconds** for logs and job status updates when a job is running
- Scan results are **cached** in memory — re-scanning the same channel URL returns instantly
