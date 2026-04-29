# CarDataset Pipeline — Web UI

A browser-based dashboard for managing and monitoring the car image dataset collection pipeline.

---

## File Structure

```text
your-project/
│
├── pipeline.py                  ← The core processing script
├── server.py                    ← FastAPI backend
├── cookies.txt                  ← REQUIRED: YouTube cookies for yt-dlp to bypass blocks
├── frontend/
│   └── index.html               ← The SPA dashboard UI
├── temp_uploads/                ← Auto-created for temporary Excel uploads
└── Dataset_coll/                ← Output directory containing the extracted frames
```

---

## How to Proceed (Setup & Run)

Follow these steps to get the dashboard and pipeline running correctly on your machine:

### 1. Prepare your Files
- Ensure `pipeline.py`, `server.py`, and the `frontend/` folder are in the same root directory.
- **IMPORTANT**: Place your `cookies.txt` file in the root directory. This file is critical for `yt-dlp` to download videos from YouTube without being blocked or rate-limited. 
  *(If you recently downloaded it as `cookies (2).txt`, make sure to rename it to exactly `cookies.txt`)*.

### 2. Install Dependencies
Open your terminal in the project folder and install the required Python packages:
```bash
pip install fastapi uvicorn python-multipart openpyxl yt-dlp opencv-python ultralytics
```

### 3. Start the Server
Run the backend server using Python:
```bash
python server.py
```

### 4. Open the Dashboard
Open your web browser and navigate to:
**[http://localhost:8000](http://localhost:8000)**

From here, you can go to the "New Job" tab, upload your Excel spreadsheet, and start launching new video processing jobs!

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

## Notes

- Jobs run in **background threads** — the server stays responsive while processing
- Log output is captured from `sys.stdout` and exposed via polling (`/api/jobs/{id}/logs`)
- The frontend polls every **1.5 seconds** for logs and job status updates when a job is running
- Scan results are **cached** in memory — re-scanning the same channel URL returns instantly
