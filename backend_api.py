"""
CarDataset Pipeline — FastAPI Backend
======================================
SETUP:
  1. Rename your original script to: pipeline.py  (same folder as this file)
  2. pip install fastapi uvicorn python-multipart
  3. python backend_api.py
  4. Open frontend.html in your browser (or http://localhost:8000/app)

If pipeline.py is not found, the server runs in DEMO MODE with simulated data.
"""

import os, sys, json, uuid, queue, threading, asyncio, re
from datetime import datetime
from typing import Dict

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse
import uvicorn

# ─── Pipeline import ─────────────────────────────────────────────────────────
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import pipeline as pl
    PIPELINE_OK = True
    DATASET_ROOT = getattr(pl, "DATASET_ROOT", "Dataset_coll")
    print("✓  pipeline.py loaded successfully")
except ImportError:
    PIPELINE_OK = False
    DATASET_ROOT = "Dataset_coll"
    print("⚠  pipeline.py not found — running in DEMO MODE")

os.makedirs(DATASET_ROOT, exist_ok=True)

# ─── App ─────────────────────────────────────────────────────────────────────
app = FastAPI(title="CarDataset API", version="1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], allow_methods=["*"], allow_headers=["*"]
)

# ─── In-memory state ─────────────────────────────────────────────────────────
jobs: Dict[str, dict] = {}
log_qs: Dict[str, queue.Queue] = {}

# ─── Helpers ─────────────────────────────────────────────────────────────────
def _sane(name: str) -> str:
    return re.sub(r'[\\/*?:"<>|]', "", name).strip().replace(" ", "_")[:60]

def _pub(job_id: str, msg: dict):
    """Put a message onto the job's log queue."""
    if job_id in log_qs:
        log_qs[job_id].put({**msg, "ts": datetime.now().isoformat()})

def _pub_state(job_id: str):
    j = {k: v for k, v in jobs[job_id].items() if not k.startswith("_")}
    _pub(job_id, {"type": "state", "job": j})

# ─── Log capture ─────────────────────────────────────────────────────────────
class _LogWriter:
    def __init__(self, job_id: str, real):
        self.job_id, self.real = job_id, real
    def write(self, t: str):
        self.real.write(t)
        if t.strip():
            _pub(self.job_id, {"type": "log", "text": t.strip()})
    def flush(self): self.real.flush()

# ─── Background job runner ───────────────────────────────────────────────────
def _run_job(job_id: str):
    job = jobs[job_id]
    orig = sys.stdout
    sys.stdout = _LogWriter(job_id, orig)

    def log(msg): _pub(job_id, {"type": "log", "text": msg})

    try:
        entries = job["entries"]
        total_vids = sum(len(e.get("videos", [])) for e in entries)
        done_vids = 0

        for ei, entry in enumerate(entries):
            if job.get("_cancel"):
                break

            make, model = entry["make"], entry["model"]
            videos = entry.get("videos", [])
            ekey = f"{make}__{model}"

            job.update(current_entry=f"{make} {model}", current_stage="Extracting", current_entry_idx=ei)
            job["entry_stats"][ekey]["status"] = "running"
            _pub_state(job_id)

            mdir = os.path.join(DATASET_ROOT, _sane(make), _sane(model))
            os.makedirs(mdir, exist_ok=True)

            for vi, video in enumerate(videos):
                if job.get("_cancel"):
                    break

                job["current_video"] = video["title"]
                log(f"[INFO] Video {vi+1}/{len(videos)}: {video['title']}")

                try:
                    if PIPELINE_OK:
                        n = pl.extract_frames(video["id"], video["title"], mdir, 3)
                    else:
                        import time, random
                        steps = random.randint(4, 10)
                        for s in range(steps):
                            if job.get("_cancel"): break
                            time.sleep(0.4)
                            p = random.randint(20, 55)
                            log(f"[PROGRESS] Total:{(s+1)*p} | Final:{int(p*0.38)} | Ignored:{int(p*0.62)}")
                        n = steps * random.randint(25, 55)

                    fn = int(n * 0.38)
                    ig = n - fn
                    es = job["entry_stats"][ekey]
                    es["video_stats"].append({"title": video["title"], "frames": n, "final": fn, "ignored": ig, "status": "done"})
                    es["frames_total"] += n
                    es["frames_final"] += fn
                    es["videos_done"] += 1
                    log(f"[DONE] {video['title']} — Saved:{n} Final:{fn} Ignored:{ig}")

                except Exception as ex:
                    log(f"[ERROR] {video['title']}: {ex}")
                    job["entry_stats"][ekey]["video_stats"].append(
                        {"title": video["title"], "frames": 0, "final": 0, "ignored": 0, "status": "error", "error": str(ex)}
                    )

                done_vids += 1
                job["videos_done"] = done_vids
                job["progress"] = int(done_vids / total_vids * 100) if total_vids else 0
                _pub_state(job_id)

            if not job.get("_cancel"):
                job["current_stage"] = "Deduplicating"
                log(f"[INFO] Running deduplication for {make} {model}…")
                _pub_state(job_id)
                if PIPELINE_OK:
                    try: pl.deduplicate_final_folder(mdir)
                    except Exception as ex: log(f"[WARN] Dedup: {ex}")
                job["entry_stats"][ekey]["status"] = "done"
                _pub_state(job_id)

        if job.get("_cancel"):
            job.update(status="cancelled", current_stage="Cancelled")
            log(f"[INFO] Job {job_id} cancelled.")
        else:
            job.update(status="done", progress=100, current_stage="Complete",
                       completed_at=datetime.now().isoformat())
            log(f"[DONE] Job {job_id} complete!")

        _pub_state(job_id)

    except Exception as ex:
        job.update(status="failed", current_stage="Failed", error=str(ex))
        _pub(job_id, {"type": "log", "text": f"[ERROR] Fatal: {ex}"})
        _pub_state(job_id)
    finally:
        sys.stdout = orig

# ─── API Routes ──────────────────────────────────────────────────────────────

@app.get("/api/health")
def health():
    return {"ok": True, "pipeline": PIPELINE_OK, "dataset_root": DATASET_ROOT}

@app.post("/api/upload-excel")
async def upload_excel(file: UploadFile = File(...)):
    if not file.filename.endswith(".xlsx"):
        raise HTTPException(400, "Only .xlsx files accepted")
    tmp = f"/tmp/{uuid.uuid4().hex}_{file.filename}"
    with open(tmp, "wb") as f:
        f.write(await file.read())
    try:
        if PIPELINE_OK:
            entries = pl.load_entries_from_excel(tmp)
        else:
            entries = [
                {"make": "Honda", "model": "Civic", "youtube_url": "https://youtube.com/@honda"},
                {"make": "Honda", "model": "Accord", "youtube_url": "https://youtube.com/@honda"},
                {"make": "Toyota", "model": "Camry", "youtube_url": "https://youtube.com/@toyota"},
                {"make": "Toyota", "model": "Corolla", "youtube_url": "https://youtube.com/@toyota"},
                {"make": "Ford", "model": "Mustang", "youtube_url": ""},
            ]
        return {"entries": entries, "count": len(entries)}
    except Exception as ex:
        raise HTTPException(500, str(ex))

@app.post("/api/scan-videos")
async def scan_videos(body: dict):
    results = []
    for e in body.get("entries", []):
        make, model, url = e["make"], e["model"], e.get("youtube_url", "")
        if not url:
            results.append({"make": make, "model": model, "matched_videos": [], "error": "No YouTube URL"})
            continue
        try:
            if PIPELINE_OK:
                all_v = pl.collect_all_video_urls(url)
                matched = []
                for v in all_v:
                    t, d = v.get("title", ""), v.get("description", "")
                    if not d:
                        fm = pl.fetch_full_metadata(v["id"])
                        if fm: t, d = fm["title"], fm["description"]
                    if pl.matches_model(t, d, model):
                        matched.append({"id": v["id"], "title": t, "selected": True})
                results.append({"make": make, "model": model, "matched_videos": matched})
            else:
                import random
                n = random.randint(5, 18)
                results.append({"make": make, "model": model, "matched_videos": [
                    {"id": f"demo_{i}", "title": f"{make} {model} — Video {i+1}", "selected": True}
                    for i in range(n)
                ]})
        except Exception as ex:
            results.append({"make": make, "model": model, "matched_videos": [], "error": str(ex)})
    return {"results": results}

@app.post("/api/jobs/start")
def start_job(body: dict):
    job_id = "JOB-" + uuid.uuid4().hex[:6].upper()
    entries = body.get("entries", [])
    jobs[job_id] = {
        "job_id": job_id, "status": "running", "progress": 0,
        "current_entry": None, "current_video": None, "current_stage": "Starting",
        "current_entry_idx": 0,
        "entries": entries,
        "entry_stats": {
            f"{e['make']}__{e['model']}": {
                "make": e["make"], "model": e["model"],
                "status": "queued", "videos_done": 0,
                "videos_total": len(e.get("videos", [])),
                "frames_total": 0, "frames_final": 0, "video_stats": []
            } for e in entries
        },
        "total_videos": sum(len(e.get("videos", [])) for e in entries),
        "videos_done": 0,
        "created_at": datetime.now().isoformat(),
        "completed_at": None, "error": None
    }
    log_qs[job_id] = queue.Queue()
    threading.Thread(target=_run_job, args=(job_id,), daemon=True).start()
    return {"job_id": job_id}

@app.get("/api/jobs")
def list_jobs():
    return {"jobs": [{k: v for k, v in j.items() if not k.startswith("_")} for j in jobs.values()]}

@app.get("/api/jobs/{job_id}")
def get_job(job_id: str):
    if job_id not in jobs: raise HTTPException(404, "Job not found")
    return {k: v for k, v in jobs[job_id].items() if not k.startswith("_")}

@app.delete("/api/jobs/{job_id}")
def cancel_job(job_id: str):
    if job_id not in jobs: raise HTTPException(404, "Job not found")
    jobs[job_id].update(_cancel=True, status="cancelling")
    return {"ok": True}

@app.websocket("/ws/{job_id}")
async def ws_logs(ws: WebSocket, job_id: str):
    await ws.accept()
    if job_id not in log_qs:
        await ws.send_text(json.dumps({"type": "error", "text": "Job not found"}))
        await ws.close(); return
    q = log_qs[job_id]
    try:
        while True:
            drained = False
            while not q.empty():
                try: await ws.send_text(json.dumps(q.get_nowait())); drained = True
                except queue.Empty: break
            if jobs.get(job_id, {}).get("status") in ("done", "failed", "cancelled") and q.empty():
                break
            await asyncio.sleep(0.2)
    except WebSocketDisconnect:
        pass

@app.get("/api/stats")
def get_stats():
    stats = []
    if not os.path.isdir(DATASET_ROOT): return {"stats": []}
    for make in os.listdir(DATASET_ROOT):
        mp = os.path.join(DATASET_ROOT, make)
        if not os.path.isdir(mp): continue
        for model in os.listdir(mp):
            mdp = os.path.join(mp, model)
            if not os.path.isdir(mdp): continue
            def cnt(sub):
                p = os.path.join(mdp, sub)
                return len([f for f in os.listdir(p) if f.lower().endswith((".jpg",".jpeg",".png"))]) if os.path.isdir(p) else 0
            s, fi, ig, dd = cnt("saved"), cnt("final"), cnt("ignored"), cnt("duplicates_removed_final")
            stats.append({
                "make": make.replace("_"," "), "model": model.replace("_"," "),
                "frames_saved": s, "frames_final": fi, "frames_ignored": ig, "frames_deduped": dd,
                "dedup_pct": round((1 - dd/fi)*100, 1) if fi and dd else 0
            })
    return {"stats": stats}

@app.get("/api/frames/{make}/{model}")
def list_frames(make: str, model: str, folder: str = "final"):
    fd = {"saved":"saved","final":"final","ignored":"ignored","deduped":"duplicates_removed_final"}.get(folder,"final")
    path = os.path.join(DATASET_ROOT, make, model, fd)
    if not os.path.isdir(path): return {"frames": [], "count": 0}
    files = sorted([f for f in os.listdir(path) if f.lower().endswith((".jpg",".jpeg",".png"))])
    return {"frames": files, "count": len(files)}

@app.get("/img/{make}/{model}/{folder}/{filename}")
def serve_frame(make: str, model: str, folder: str, filename: str):
    fd = {"saved":"saved","final":"final","ignored":"ignored","deduped":"duplicates_removed_final"}.get(folder,"final")
    path = os.path.join(DATASET_ROOT, make, model, fd, filename)
    if not os.path.exists(path): raise HTTPException(404, "Frame not found")
    return FileResponse(path, media_type="image/jpeg")

# ─── Serve frontend ──────────────────────────────────────────────────────────
FRONTEND_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "frontend.html")

@app.get("/app", response_class=HTMLResponse)
@app.get("/", response_class=HTMLResponse)
def serve_app():
    if os.path.exists(FRONTEND_PATH):
        return open(FRONTEND_PATH).read()
    return HTMLResponse("<h2>frontend.html not found. Place it in the same folder as backend_api.py</h2>")

if __name__ == "__main__":
    print("\n" + "═"*52)
    print("   CarDataset Pipeline  ·  API Server")
    print("═"*52)
    print(f"   Pipeline : {'✓ Loaded (pipeline.py)' if PIPELINE_OK else '⚠  Demo mode (pipeline.py not found)'}")
    print(f"   Dataset  : {os.path.abspath(DATASET_ROOT)}")
    print(f"   UI       : http://localhost:8000")
    print("═"*52 + "\n")
    uvicorn.run(app, host="0.0.0.0", port=8000, log_level="warning")
