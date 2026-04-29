"""
CarDataset Pipeline — FastAPI Server
-------------------------------------
Wraps pipeline.py and exposes all operations as REST endpoints.
Serves the frontend SPA from ./frontend/

Usage:
    pip install fastapi uvicorn python-multipart
    python server.py

Assumes pipeline.py is in the same directory.
"""

import sys, os, uuid, time, threading, shutil, json
from datetime import datetime
from pathlib import Path
from typing import Optional, List, Dict, Any

from fastapi import FastAPI, UploadFile, File, HTTPException, BackgroundTasks, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import JSONResponse, FileResponse
import uvicorn

# ────────────────────────────────────────────────────────────────────────────────
# App Setup
# ────────────────────────────────────────────────────────────────────────────────
app = FastAPI(title="CarDataset Pipeline API", version="1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# ────────────────────────────────────────────────────────────────────────────────
# Pipeline Import (graceful fallback to demo mode)
# ────────────────────────────────────────────────────────────────────────────────
try:
    import pipeline as pl
    PIPELINE_AVAILABLE = True
    DATASET_ROOT = pl.DATASET_ROOT
    print("[SERVER] pipeline.py loaded successfully.")
except ImportError:
    PIPELINE_AVAILABLE = False
    DATASET_ROOT = "Dataset_coll"
    print("[SERVER] WARNING: pipeline.py not found. Running in DEMO mode.")

# ────────────────────────────────────────────────────────────────────────────────
# In-Memory State
# ────────────────────────────────────────────────────────────────────────────────
jobs: Dict[str, Dict] = {}
_parsed_entries: List[Dict] = []
_scan_cache: Dict[str, List[Dict]] = {}  # cache_key → matched videos

# ────────────────────────────────────────────────────────────────────────────────
# Thread-safe stdout capture → feeds into job logs
# ────────────────────────────────────────────────────────────────────────────────
class JobLogger:
    """Redirects sys.stdout for a background thread into a job's log list."""

    LEVEL_MAP = {
        "[ERROR]": "error",
        "[WARN]": "warn",
        "✓": "match",
        "MATCH": "match",
        "✗": "skip",
        "SKIP": "skip",
        "[PROGRESS]": "progress",
        "[DONE]": "success",
        "[STATS]": "success",
        "[DEDUP]": "info",
        "[STREAM]": "info",
    }

    def __init__(self, job_id: str):
        self.job_id = job_id

    def _classify(self, text: str) -> str:
        tu = text.upper()
        for key, level in self.LEVEL_MAP.items():
            if key in text or key in tu:
                return level
        return "info"

    def write(self, text: str):
        if text and text.strip():
            entry = {
                "ts": datetime.now().strftime("%H:%M:%S"),
                "text": text.rstrip(),
                "level": self._classify(text),
            }
            if self.job_id in jobs:
                jobs[self.job_id]["logs"].append(entry)

    def flush(self):
        pass

    def isatty(self):
        return False


# ────────────────────────────────────────────────────────────────────────────────
# Background Job Runner
# ────────────────────────────────────────────────────────────────────────────────
def _run_job(job_id: str):
    """Executes the full pipeline for a job in a background thread."""
    job = jobs[job_id]
    job["status"] = "running"
    job["started_at"] = datetime.now().isoformat()

    old_stdout = sys.stdout
    sys.stdout = JobLogger(job_id)

    try:
        if not PIPELINE_AVAILABLE:
            _simulate_job(job_id)
            return

        for i, entry_cfg in enumerate(job["entries"]):
            make        = entry_cfg["make"]
            model_name  = entry_cfg["model"]
            channel_url = entry_cfg["youtube_url"]
            video_ids   = entry_cfg.get("video_ids")   # None = all

            job["current_entry"] = f"{make} {model_name}"
            entry_cfg["status"] = "running"

            try:
                model_folder = os.path.join(
                    DATASET_ROOT,
                    pl.sanitize_name(make),
                    pl.sanitize_name(model_name),
                )
                os.makedirs(model_folder, exist_ok=True)

                # ── 1. Collect all videos from channel ─────────────────────
                print(f"[INFO] Scanning channel for {make} {model_name}…")
                all_videos = pl.collect_all_video_urls(channel_url)

                # ── 2. Match by model name ──────────────────────────────────
                matched_videos = []
                for video in all_videos:
                    title = video.get("title", "")
                    desc  = video.get("description", "")
                    if not desc:
                        meta = pl.fetch_full_metadata(video["id"])
                        if meta:
                            title = meta["title"]
                            desc  = meta["description"]
                    if pl.matches_model(title, desc, model_name):
                        matched_videos.append({"id": video["id"], "title": title})

                # ── 3. Apply user video selection ───────────────────────────
                if video_ids is not None:
                    id_set = set(video_ids)
                    matched_videos = [v for v in matched_videos if v["id"] in id_set]

                print(f"[INFO] Processing {len(matched_videos)} videos for {make} {model_name}")
                entry_cfg["total_videos"] = len(matched_videos)

                if not matched_videos:
                    print(f"[WARN] No matching videos for {make} {model_name}")
                    entry_cfg["status"] = "done"
                    continue

                # ── 4. Extract frames per video ─────────────────────────────
                for j, video in enumerate(matched_videos):
                    vid_id    = video["id"]
                    vid_title = video.get("title", vid_id)

                    entry_cfg["current_video"] = f"{j+1}/{len(matched_videos)}: {vid_title}"
                    print(f"\n[INFO] Video {j+1}/{len(matched_videos)}: {vid_title}")

                    frames_saved = pl.extract_frames(
                        video_id=vid_id,
                        video_title=vid_title,
                        model_root=model_folder,
                        frames_per_second=3,
                    )

                    vid_record = {
                        "id": vid_id,
                        "title": vid_title,
                        "frames": frames_saved,
                        "status": "done",
                    }
                    entry_cfg["videos"].append(vid_record)
                    job["total_frames"] += frames_saved

                # ── 5. Deduplicate ──────────────────────────────────────────
                print(f"\n[DEDUP] Starting deduplication for {make} {model_name}…")
                pl.deduplicate_final_folder(model_folder)
                entry_cfg["status"] = "done"

            except Exception as e:
                entry_cfg["status"] = "failed"
                entry_cfg["error"] = str(e)
                print(f"[ERROR] {make} {model_name}: {e}")

        job["status"] = "done"
        print(f"\n[DONE] Job {job_id} completed successfully.")

    except Exception as e:
        job["status"] = "failed"
        job["error"] = str(e)
        print(f"[ERROR] Job failed: {e}")

    finally:
        sys.stdout = old_stdout
        job["completed_at"] = datetime.now().isoformat()


def _simulate_job(job_id: str):
    """Demo mode — simulates a realistic running job with fake log output."""
    import random
    job = jobs[job_id]

    stages = ["Scanning channel", "Matching videos", "Extracting frames", "Deduplicating"]

    for i, entry in enumerate(job["entries"]):
        entry["status"] = "running"
        job["current_entry"] = f"{entry['make']} {entry['model']}"

        print(f"\n[INFO] Scanning channel for {entry['make']} {entry['model']}…")
        time.sleep(0.4)
        print(f"[INFO] Found 170 videos on /videos tab")
        time.sleep(0.2)
        print(f"[INFO] Found 3 playlists")

        num_videos = random.randint(3, 8)
        entry["total_videos"] = num_videos

        for j in range(num_videos):
            vid_title = f"{entry['make']} {entry['model']} {'Full Review' if j%3==0 else 'Walkaround'} {2021+j}"
            print(f"  ✓ MATCH  : {vid_title}")

        time.sleep(0.3)
        print(f"\n[INFO] Processing {num_videos} videos for {entry['make']} {entry['model']}")

        for j in range(num_videos):
            vid_title = f"{entry['make']} {entry['model']} {'Full Review' if j%3==0 else 'Walkaround'} {2021+j}"
            entry["current_video"] = f"{j+1}/{num_videos}: {vid_title}"

            print(f"\n[STREAM] Getting stream URL for: {vid_title}")
            time.sleep(0.2)
            print(f"[INFO] Stream FPS: 29.97")

            total = random.randint(200, 500)
            final = int(total * random.uniform(0.25, 0.45))
            ignored = total - final

            for k in range(0, total, 60):
                prog_total = min(k + 60, total)
                prog_final = int(prog_total * (final / total))
                prog_ign   = prog_total - prog_final
                print(f"[PROGRESS] Total:{prog_total} | Final:{prog_final} | Ignored:{prog_ign}")
                time.sleep(0.15)

            print(f"[DONE] Video: {vid_title}")
            print(f"[STATS] Saved:{total}, Final:{final}, Ignored:{ignored}")

            entry["videos"].append({
                "id": f"demo_{j}",
                "title": vid_title,
                "frames": total,
                "final": final,
                "ignored": ignored,
                "status": "done",
            })
            job["total_frames"] += total
            job["total_final"]  += final

        print(f"\n[DEDUP] Computing DCT perceptual hashes for {final} images…")
        time.sleep(0.3)
        deduped = int(final * random.uniform(0.4, 0.6))
        print(f"[DEDUP] Kept: {deduped}, Removed: {final - deduped}")

        entry["status"] = "done"

    job["status"] = "done"
    print(f"\n[DONE] All entries processed successfully.")


# ────────────────────────────────────────────────────────────────────────────────
# API Routes
# ────────────────────────────────────────────────────────────────────────────────

@app.get("/api/health")
def health():
    return {"status": "ok", "pipeline_available": PIPELINE_AVAILABLE}


# ── Excel ─────────────────────────────────────────────────────────────────────

@app.post("/api/excel/upload")
async def upload_excel(file: UploadFile = File(...)):
    global _parsed_entries

    if not file.filename.endswith(".xlsx"):
        raise HTTPException(400, "Only .xlsx files are supported")

    tmp_dir = Path("temp_uploads")
    tmp_dir.mkdir(exist_ok=True)
    path = tmp_dir / f"upload_{uuid.uuid4().hex}.xlsx"
    path.write_bytes(await file.read())

    try:
        if PIPELINE_AVAILABLE:
            entries = pl.load_entries_from_excel(str(path))
        else:
            entries = [
                {"make": "Honda",  "model": "Civic",   "youtube_url": "https://www.youtube.com/@HondaOfficial"},
                {"make": "Honda",  "model": "Accord",  "youtube_url": "https://www.youtube.com/@HondaOfficial"},
                {"make": "Toyota", "model": "Camry",   "youtube_url": "https://www.youtube.com/@ToyotaMotorCorporation"},
                {"make": "Toyota", "model": "Corolla", "youtube_url": "https://www.youtube.com/@ToyotaMotorCorporation"},
                {"make": "Ford",   "model": "Mustang", "youtube_url": ""},
            ]

        _parsed_entries = entries
        return {"entries": entries, "count": len(entries)}

    except Exception as e:
        raise HTTPException(422, f"Failed to parse Excel: {str(e)}")


@app.get("/api/excel/entries")
def get_entries():
    return {"entries": _parsed_entries, "count": len(_parsed_entries)}


# ── Scan ──────────────────────────────────────────────────────────────────────

@app.post("/api/scan")
async def scan_channel(body: dict):
    """Scan a YouTube channel and return matched videos for a make/model."""
    make        = body.get("make", "")
    model_name  = body.get("model", "")
    channel_url = body.get("youtube_url", "")

    if not channel_url:
        return {"videos": [], "cached": False, "error": "No URL"}

    cache_key = f"{make}|{model_name}|{channel_url}"
    if cache_key in _scan_cache:
        return {"videos": _scan_cache[cache_key], "cached": True}

    if not PIPELINE_AVAILABLE:
        import random
        videos = [
            {"id": f"demo_{make}_{i}", "title": f"{make} {model_name} {'Review' if i%2==0 else 'Walkaround'} {2020+i}"}
            for i in range(random.randint(4, 12))
        ]
        _scan_cache[cache_key] = videos
        return {"videos": videos, "cached": False}

    try:
        all_videos = pl.collect_all_video_urls(channel_url)
        matched = []
        for video in all_videos:
            title = video.get("title", "")
            desc  = video.get("description", "")
            if not desc:
                meta = pl.fetch_full_metadata(video["id"])
                if meta:
                    title = meta["title"]
                    desc  = meta["description"]
            if pl.matches_model(title, desc, model_name):
                matched.append({"id": video["id"], "title": title})

        _scan_cache[cache_key] = matched
        return {"videos": matched, "cached": False}

    except Exception as e:
        raise HTTPException(500, f"Scan failed: {str(e)}")


# ── Jobs ──────────────────────────────────────────────────────────────────────

@app.post("/api/jobs")
async def create_job(body: dict, background_tasks: BackgroundTasks):
    """Create and start a new job."""
    entries = body.get("entries", [])
    if not entries:
        raise HTTPException(400, "No entries provided")

    job_id = f"JOB-{uuid.uuid4().hex[:6].upper()}"
    job = {
        "id":           job_id,
        "status":       "queued",
        "created_at":   datetime.now().isoformat(),
        "started_at":   None,
        "completed_at": None,
        "error":        None,
        "current_entry": None,
        "entries": [
            {
                "make":          e["make"],
                "model":         e["model"],
                "youtube_url":   e.get("youtube_url", ""),
                "video_ids":     e.get("video_ids"),      # None = all matched
                "status":        "queued",
                "current_video": None,
                "total_videos":  0,
                "videos":        [],
                "error":         None,
            }
            for e in entries
        ],
        "logs":         [],
        "total_frames": 0,
        "total_final":  0,
    }
    jobs[job_id] = job
    background_tasks.add_task(_run_job, job_id)
    return {"job_id": job_id, "status": "queued"}


@app.get("/api/jobs")
def list_jobs():
    return {"jobs": list(reversed(list(jobs.values())))}


@app.get("/api/jobs/{job_id}")
def get_job(job_id: str):
    if job_id not in jobs:
        raise HTTPException(404, "Job not found")
    return jobs[job_id]


@app.get("/api/jobs/{job_id}/logs")
def get_logs(job_id: str, from_index: int = 0):
    if job_id not in jobs:
        raise HTTPException(404, "Job not found")
    all_logs = jobs[job_id]["logs"]
    return {
        "logs":       all_logs[from_index:],
        "total":      len(all_logs),
        "job_status": jobs[job_id]["status"],
    }


@app.delete("/api/jobs/{job_id}")
def cancel_job(job_id: str):
    if job_id not in jobs:
        raise HTTPException(404, "Job not found")
    if jobs[job_id]["status"] in ("running", "queued"):
        jobs[job_id]["status"] = "cancelled"
    return {"status": "cancelled"}


# ── Frames ────────────────────────────────────────────────────────────────────

@app.get("/api/frames/{make}/{model}")
def list_frames(make: str, model: str, folder: str = "final", page: int = 1, per_page: int = 48):
    if PIPELINE_AVAILABLE:
        folder_path = Path(DATASET_ROOT) / pl.sanitize_name(make) / pl.sanitize_name(model) / folder
    else:
        folder_path = Path(DATASET_ROOT) / make / model / folder

    if not folder_path.exists():
        return {"frames": [], "total": 0, "folder": folder, "page": page}

    all_files = sorted([
        f.name for f in folder_path.iterdir()
        if f.suffix.lower() in (".jpg", ".jpeg", ".png")
    ])
    total  = len(all_files)
    start  = (page - 1) * per_page
    paged  = all_files[start: start + per_page]

    return {"frames": paged, "total": total, "folder": folder, "page": page, "per_page": per_page}


@app.get("/api/frames/{make}/{model}/image/{folder}/{filename}")
def get_frame(make: str, model: str, folder: str, filename: str):
    if PIPELINE_AVAILABLE:
        path = Path(DATASET_ROOT) / pl.sanitize_name(make) / pl.sanitize_name(model) / folder / filename
    else:
        path = Path(DATASET_ROOT) / make / model / folder / filename

    if not path.exists():
        raise HTTPException(404, "Frame not found")
    return FileResponse(str(path))


# ── Stats ─────────────────────────────────────────────────────────────────────

@app.get("/api/stats")
def get_stats():
    if not PIPELINE_AVAILABLE:
        return {
            "models": [
                {"make": "Honda",  "model": "Civic",   "saved": 1240, "final": 412, "ignored": 828,  "deduped": 198, "videos_processed": 14},
                {"make": "Honda",  "model": "Accord",  "saved":  890, "final": 287, "ignored": 603,  "deduped": 142, "videos_processed":  9},
                {"make": "Toyota", "model": "Camry",   "saved": 1100, "final": 341, "ignored": 759,  "deduped": 167, "videos_processed":  9},
                {"make": "Toyota", "model": "Corolla", "saved":  720, "final": 245, "ignored": 475,  "deduped": 119, "videos_processed":  6},
            ],
            "total_frames": 3950,
            "total_final":  1285,
        }

    dataset_root = Path(DATASET_ROOT)
    models_stats = []

    if not dataset_root.exists():
        return {"models": [], "total_frames": 0, "total_final": 0}

    for make_dir in sorted(dataset_root.iterdir()):
        if not make_dir.is_dir():
            continue
        for model_dir in sorted(make_dir.iterdir()):
            if not model_dir.is_dir():
                continue

            def count(folder_name):
                f = model_dir / folder_name
                return sum(1 for x in f.glob("*.[jJpP][pPnN][gGgG]")) if f.exists() else 0

            models_stats.append({
                "make":             make_dir.name.replace("_", " "),
                "model":            model_dir.name.replace("_", " "),
                "saved":            count("saved"),
                "final":            count("final"),
                "ignored":          count("ignored"),
                "deduped":          count("duplicates_removed_final"),
                "videos_processed": sum(
                    len(e.get("videos", []))
                    for j in jobs.values()
                    for e in j.get("entries", [])
                    if e["make"].lower() == make_dir.name.lower()
                    and e["model"].lower() == model_dir.name.lower()
                ),
            })

    total_frames = sum(s["saved"]  for s in models_stats)
    total_final  = sum(s["final"]  for s in models_stats)
    return {"models": models_stats, "total_frames": total_frames, "total_final": total_final}


# ── Dataset Tree ──────────────────────────────────────────────────────────────

@app.get("/api/dataset/tree")
def dataset_tree():
    root = Path(DATASET_ROOT)
    if not root.exists():
        return {"makes": {}}
    tree = {}
    for make_dir in sorted(root.iterdir()):
        if make_dir.is_dir():
            tree[make_dir.name.replace("_", " ")] = [
                m.name.replace("_", " ") for m in sorted(make_dir.iterdir()) if m.is_dir()
            ]
    return {"makes": tree}


# ── Serve Frontend SPA ────────────────────────────────────────────────────────

frontend_dir = Path(__file__).parent / "frontend"
if frontend_dir.exists():
    app.mount("/", StaticFiles(directory=str(frontend_dir), html=True), name="static")

# ────────────────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    print("\n" + "="*60)
    print("  CarDataset Pipeline Server")
    print(f"  Pipeline: {'✓ Available' if PIPELINE_AVAILABLE else '⚠  Demo Mode (pipeline.py not found)'}")
    print(f"  Frontend: {frontend_dir}")
    print("  URL:      http://localhost:8080")
    print("="*60 + "\n")
    uvicorn.run(app, host="0.0.0.0", port=8080, reload=False)
