import os
import re
import sys
import shutil
import argparse
import yt_dlp
import cv2
import numpy as np
import openpyxl
from ultralytics import YOLO

# Lazy-load YOLO model on first use (avoids crash during server import)
_yolo_model = None

def get_yolo_model():
    global _yolo_model
    if _yolo_model is None:
        _yolo_model = YOLO("yolov8n.pt")
    return _yolo_model

# -------------------------------
# SETTINGS
# -------------------------------

FRAMES_PER_SECOND = 3
DATASET_ROOT = "Dataset_coll"
EXCEL_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "US_car make model data.xlsx")
COOKIES_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "cookies.txt")

os.makedirs(DATASET_ROOT, exist_ok=True)

def get_yt_cookie_opts():
    """Return yt-dlp cookie options. Uses cookies.txt file if it exists."""
    if os.path.isfile(COOKIES_FILE):
        return {"cookiefile": COOKIES_FILE}
    return {}

# -------------------------------
# HELPER: Load entries from Excel
# -------------------------------

def load_entries_from_excel(excel_path=None):
    """
    Reads the Excel file and returns a list of dicts:
      [{"make": ..., "model": ..., "youtube_url": ...}, ...]
    Only rows with a non-empty Model (column C) are included.
    Make (column B) is forward-filled from brand header rows.
    """
    if excel_path is None:
        excel_path = EXCEL_FILE

    wb = openpyxl.load_workbook(excel_path, read_only=True)
    ws = wb.active

    entries = []
    current_make = None

    for row_idx, row in enumerate(ws.iter_rows(min_row=5, values_only=False), start=5):
        # Column B = Make, Column C = Model, Column E = YouTube URL
        make_val = row[1].value  # col B (0-indexed in tuple)
        model_val = row[2].value  # col C
        yt_url = row[4].value  # col E

        # Forward-fill Make
        if make_val:
            current_make = str(make_val).strip()

        # Skip brand-header rows (no model)
        if not model_val:
            continue

        model_name = str(model_val).strip()
        youtube_url = str(yt_url).strip() if yt_url else ""

        if current_make and model_name and youtube_url:
            entries.append({
                "make": current_make,
                "model": model_name,
                "youtube_url": youtube_url,
            })

    wb.close()
    print(f"[EXCEL] Loaded {len(entries)} make/model entries from {os.path.basename(excel_path)}")
    return entries

# -------------------------------
# HELPER: Sanitize folder name
# -------------------------------

def sanitize_name(name, max_length=60):
    name = re.sub(r'[\\/*?:"<>|]', "", name)
    name = name.strip().replace(" ", "_")
    return name[:max_length]

# -------------------------------
# HELPER: Check if model matches title or description
# -------------------------------

def matches_model(title, description, model_name):
    model_lower = model_name.lower()
    title_lower = (title or "").lower()
    desc_lower = (description or "").lower()
    return model_lower in title_lower or model_lower in desc_lower

# -------------------------------
# STEP 1: COLLECT ALL VIDEO ENTRIES
# FROM /videos PAGE AND ALL PLAYLISTS
# -------------------------------

def collect_all_video_urls(channel_url):
    """
    Scans both:
      - Channel /videos tab
      - All playlists in the channel
    Returns a deduplicated list of dicts with keys: id, title, description
    """

    seen_ids = set()
    all_videos = []

    sources = [
        channel_url + "/videos",
        channel_url + "/playlists",
    ]

    ydl_opts_flat = {
        "quiet": True,
        "extract_flat": "in_playlist",
        "skip_download": True,
        **get_yt_cookie_opts(),
    }

    # ---- Scan /videos tab ----
    print("\n[INFO] Scanning /videos tab...")
    try:
        with yt_dlp.YoutubeDL(ydl_opts_flat) as ydl:
            info = ydl.extract_info(channel_url + "/videos", download=False)
            entries = info.get("entries", [])
            for e in entries:
                vid_id = e.get("id")
                if vid_id and vid_id not in seen_ids:
                    seen_ids.add(vid_id)
                    all_videos.append({
                        "id": vid_id,
                        "title": e.get("title", ""),
                        "description": e.get("description", ""),
                    })
            print(f"  Found {len(entries)} videos on /videos tab")
    except Exception as ex:
        print(f"  [WARN] Could not scan /videos tab: {ex}")

    # ---- Scan /playlists tab ----
    print("\n[INFO] Scanning /playlists tab...")
    try:
        with yt_dlp.YoutubeDL(ydl_opts_flat) as ydl:
            info = ydl.extract_info(channel_url + "/playlists", download=False)
            playlists = info.get("entries", [])
            print(f"  Found {len(playlists)} playlists")

            for playlist in playlists:
                playlist_id = playlist.get("id")
                playlist_title = playlist.get("title", "Unknown Playlist")

                if not playlist_id:
                    continue

                playlist_url = f"https://www.youtube.com/playlist?list={playlist_id}"
                print(f"  Scanning playlist: {playlist_title}")

                try:
                    with yt_dlp.YoutubeDL(ydl_opts_flat) as ydl2:
                        pl_info = ydl2.extract_info(playlist_url, download=False)
                        pl_entries = pl_info.get("entries", [])

                        for e in pl_entries:
                            vid_id = e.get("id")
                            if vid_id and vid_id not in seen_ids:
                                seen_ids.add(vid_id)
                                all_videos.append({
                                    "id": vid_id,
                                    "title": e.get("title", ""),
                                    "description": e.get("description", ""),
                                })
                except Exception as ex:
                    print(f"    [WARN] Could not scan playlist {playlist_title}: {ex}")

    except Exception as ex:
        print(f"  [WARN] Could not scan /playlists tab: {ex}")

    print(f"\n[INFO] Total unique videos found across channel: {len(all_videos)}")
    return all_videos

# -------------------------------
# STEP 2: FETCH FULL METADATA TO
# GET DESCRIPTION FOR MATCHING
# -------------------------------

def fetch_full_metadata(video_id):
    """
    Fetches full title + description for a single video.
    Used when flat extraction doesn't include description.
    """
    video_url = f"https://www.youtube.com/watch?v={video_id}"

    ydl_opts = {
        "quiet": True,
        "skip_download": True,
        **get_yt_cookie_opts(),
    }

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(video_url, download=False)
            return {
                "id": video_id,
                "title": info.get("title", ""),
                "description": info.get("description", ""),
            }
    except Exception as ex:
        print(f"  [WARN] Could not fetch metadata for {video_id}: {ex}")
        return None

# -------------------------------
# STEP 3: GET DIRECT STREAM URL
# -------------------------------

def get_stream_url(video_id):
    video_url = f"https://www.youtube.com/watch?v={video_id}"

    ydl_opts = {
        "format": "best[ext=mp4]/best",
        "quiet": True,
        **get_yt_cookie_opts(),
    }

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(video_url, download=False)
    
    return info["url"]

# -------------------------------
# STEP 4: EXTRACT FRAMES FROM STREAM
# -------------------------------

def extract_frames(video_id, video_title, model_root, frames_per_second=3):
    """
    Streams a YouTube video and saves frames at the given rate.
    Categorizes frames into 'saved', 'ignored', and 'final' folders using YOLO.
    """

    print(f"\n  [STREAM] Getting stream URL for: {video_title}")

    try:
        stream_url = get_stream_url(video_id)
    except Exception as ex:
        print(f"  [ERROR] Could not get stream URL: {ex}")
        return 0

    cap = cv2.VideoCapture(stream_url)

    if not cap.isOpened():
        print("  [ERROR] Could not open video stream.")
        return 0

    fps = cap.get(cv2.CAP_PROP_FPS)

    if fps == 0 or fps is None:
        print("  [ERROR] Could not read FPS from stream.")
        cap.release()
        return 0

    print(f"  [INFO] Stream FPS: {fps:.2f}")

    frame_interval = max(1, int(fps / frames_per_second))
    print(f"  [INFO] Saving every {frame_interval} frames ({frames_per_second} frames/sec)")

    # Define sub-folders
    saved_folder = os.path.join(model_root, "saved")
    ignored_folder = os.path.join(model_root, "ignored")
    final_folder = os.path.join(model_root, "final")

    for folder in [saved_folder, ignored_folder, final_folder]:
        os.makedirs(folder, exist_ok=True)

    frame_count = 0
    saved_count = 0
    final_count = 0
    ignored_count = 0

    while True:
        ret, frame = cap.read()

        if not ret:
            break

        if frame_count % frame_interval == 0:
            # Use video_id in filename to avoid collisions across videos in the same model folder
            filename = f"{video_id}_f{saved_count:05d}.jpg"
            
            # 1. ALWAYS save to "saved" folder
            saved_path = os.path.join(saved_folder, filename)
            cv2.imwrite(saved_path, frame)
            saved_count += 1

            # 2. YOLO Inference
            #    - person(0), car(2), bus(5), truck(7)
            #    - clock(74), tv_monitor(62) → dashboard/interior indicators
            results = get_yolo_model().predict(frame, conf=0.25, classes=[0, 2, 5, 7, 62, 74], verbose=False)
            
            # Extract detections
            boxes = results[0].boxes
            clss = boxes.cls.tolist()
            confs = boxes.conf.tolist()
            xyxy = boxes.xyxy.cpu().numpy()  # [x1, y1, x2, y2] per detection

            frame_h, frame_w = frame.shape[:2]
            frame_area = frame_h * frame_w

            has_person = any(c == 0 and conf > 0.4 for c, conf in zip(clss, confs))

            # Dashboard/interior indicators (clock=74, tv_monitor=62)
            has_dashboard = any(
                c in [62, 74] and conf > 0.3 for c, conf in zip(clss, confs)
            )

            # Car/bus/truck detections
            car_indices = [i for i, c in enumerate(clss) if c in [2, 5, 7]]
            has_car = len(car_indices) > 0
            
            is_final = False
            if has_car and not has_person and not has_dashboard:
                # Find the largest car bounding box by area
                best_car_conf = max(confs[i] for i in car_indices)
                if best_car_conf > 0.35:
                    # Compute bbox areas and find the largest car bbox
                    car_areas = []
                    for i in car_indices:
                        x1, y1, x2, y2 = xyxy[i]
                        bbox_area = (x2 - x1) * (y2 - y1)
                        car_areas.append((bbox_area, i))

                    largest_area, largest_idx = max(car_areas, key=lambda x: x[0])
                    area_ratio = largest_area / frame_area

                    # FILTER: car bbox must be >= 8% of frame (reasonably complete car)
                    if area_ratio >= 0.08:
                        # FILTER: car bbox must NOT touch the frame edge (partial car)
                        x1, y1, x2, y2 = xyxy[largest_idx]
                        margin_x = frame_w * 0.02  # 2% margin
                        margin_y = frame_h * 0.02

                        touches_left   = x1 < margin_x
                        touches_top    = y1 < margin_y
                        touches_right  = x2 > (frame_w - margin_x)
                        touches_bottom = y2 > (frame_h - margin_y)

                        edges_touched = sum([touches_left, touches_top, touches_right, touches_bottom])

                        # Allow touching at most 1 edge (e.g. car on ground touching bottom is OK)
                        # Reject if touching 2+ edges (heavily cropped / partial car)
                        if edges_touched <= 1:
                            is_final = True

            # 3. Save to final or ignored
            if is_final:
                final_path = os.path.join(final_folder, filename)
                cv2.imwrite(final_path, frame)
                final_count += 1
            else:
                ignored_path = os.path.join(ignored_folder, filename)
                cv2.imwrite(ignored_path, frame)
                ignored_count += 1

            if saved_count % 30 == 0:
                print(f"  [PROGRESS] Total:{saved_count} | Final:{final_count} | Ignored:{ignored_count}")

        frame_count += 1

    cap.release()
    print(f"  [DONE] Video: {video_title}")
    print(f"  [STATS] Saved:{saved_count}, Final:{final_count}, Ignored:{ignored_count}")
    return saved_count

# -------------------------------
# STEP 5: DEDUPLICATE FINAL FOLDER
# (DCT-based pHash + group-based retention)
# -------------------------------

def compute_phash_dct(image_path, hash_size=8, highfreq_factor=4):
    """
    Compute a DCT-based perceptual hash (pHash) for an image.
    This is SCALE-INVARIANT — zoom variants of the same scene
    produce very similar hashes.

    Steps:
      1. Convert to grayscale
      2. Resize to (hash_size * highfreq_factor) square
      3. Apply 2D DCT
      4. Keep only the top-left hash_size x hash_size (low frequencies)
      5. Binary hash: each value > median = 1, else 0
    """
    img = cv2.imread(image_path, cv2.IMREAD_GRAYSCALE)
    if img is None:
        return None

    # Resize to a small square for DCT
    img_size = hash_size * highfreq_factor  # 32x32 by default
    resized = cv2.resize(img, (img_size, img_size), interpolation=cv2.INTER_AREA)
    resized = np.float32(resized)

    # Apply 2D DCT
    dct_result = cv2.dct(resized)

    # Keep only the top-left low-frequency block
    dct_low = dct_result[:hash_size, :hash_size]

    # Exclude the DC component (top-left corner) for better discrimination
    dct_low_flat = dct_low.flatten()[1:]  # skip DC term

    # Binary hash: above median = 1
    median_val = np.median(dct_low_flat)
    phash = (dct_low_flat > median_val).astype(np.uint8)

    return phash


def hamming_distance(hash1, hash2):
    """Compute hamming distance between two binary hash arrays."""
    return int(np.sum(hash1 != hash2))


def build_similarity_groups(valid_files, hashes, threshold):
    """
    Build groups of similar images using Union-Find.
    Images with hamming distance <= threshold are in the same group.
    Returns a list of groups, where each group is a list of indices.
    """
    n = len(valid_files)
    parent = list(range(n))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[ra] = rb

    # Compare all pairs and union similar images
    for i in range(n):
        for j in range(i + 1, n):
            dist = hamming_distance(hashes[i], hashes[j])
            if dist <= threshold:
                union(i, j)

    # Collect groups
    groups = {}
    for i in range(n):
        root = find(i)
        if root not in groups:
            groups[root] = []
        groups[root].append(i)

    return list(groups.values())


def select_representatives(group, min_keep=2, keep_ratio=0.4):
    """
    From a group of similar image indices, select which to keep.

    Rules:
      - Groups of any size: keep exactly 1 (the first/best representative)

    This ensures:
      - Zoom variants (static car, camera moves) → grouped → only 1 kept
      - Small car displacement → different hash → different group → all kept
    """
    import math

    n = len(group)

    if n <= min_keep:
        # Small group, keep everything
        return group

    # How many to keep
    num_keep = max(min_keep, math.ceil(n * keep_ratio))
    num_keep = min(num_keep, n)  # safety

    # Pick evenly spaced indices from the group
    if num_keep == 1:
        return [group[0]]

    step = (n - 1) / (num_keep - 1)
    selected = []
    for k in range(num_keep):
        idx = int(round(k * step))
        selected.append(group[idx])

    return selected


def deduplicate_final_folder(model_root, threshold=12):
    """
    Reads all images from the 'final' folder, groups perceptually similar
    images (including zoom variants), and copies representative images
    to 'duplicates_removed_final' folder.

    - DCT-based pHash catches zoom-in/zoom-out variants (scale-invariant)
    - Small car displacement produces different hashes → kept as unique
    - Groups of 5+ similar images keep at least 2 representatives
    """
    final_folder = os.path.join(model_root, "final")
    dedup_folder = os.path.join(model_root, "duplicates_removed_final")
    os.makedirs(dedup_folder, exist_ok=True)

    if not os.path.isdir(final_folder):
        print("  [WARN] No 'final' folder found. Skipping deduplication.")
        return

    image_files = sorted([
        f for f in os.listdir(final_folder)
        if f.lower().endswith((".jpg", ".jpeg", ".png"))
    ])

    if not image_files:
        print("  [WARN] No images in 'final' folder. Skipping deduplication.")
        return

    print(f"\n[DEDUP] Computing DCT perceptual hashes for {len(image_files)} images...")

    # Compute DCT-based hashes
    hashes = []
    valid_files = []
    for f in image_files:
        path = os.path.join(final_folder, f)
        h = compute_phash_dct(path)
        if h is not None:
            hashes.append(h)
            valid_files.append(f)

    print(f"[DEDUP] Building similarity groups (threshold={threshold})...")

    # Build groups of similar images
    groups = build_similarity_groups(valid_files, hashes, threshold)

    # Select representatives from each group
    keep_indices = set()
    total_groups = len(groups)
    large_groups = 0

    for group in groups:
        if len(group) >= 3:
            large_groups += 1
        representatives = select_representatives(group, min_keep=1, keep_ratio=0.0)
        keep_indices.update(representatives)

    # Copy selected images
    unique_count = 0
    duplicate_count = 0
    for i, f in enumerate(valid_files):
        if i in keep_indices:
            src = os.path.join(final_folder, f)
            dst = os.path.join(dedup_folder, f)
            shutil.copy2(src, dst)
            unique_count += 1
        else:
            duplicate_count += 1

    print(f"[DEDUP] Total groups: {total_groups} ({large_groups} groups with 3+ similar images)")
    print(f"[DEDUP] Kept: {unique_count}, Removed: {duplicate_count}")
    print(f"[DEDUP] Output folder: {dedup_folder}")


# -------------------------------
# MAIN: PROCESS A SINGLE MAKE/MODEL
# -------------------------------

def process_single_entry(make, model_name, channel_url, frames_per_second=3):
    """
    Process a single make/model entry:
      1. Collect all videos from channel
      2. Filter videos matching the model name (NO limit)
      3. Extract & filter frames
      4. Deduplicate into duplicates_removed_final
    """

    print("\n" + "#" * 60)
    print(f"  Make      : {make}")
    print(f"  Model     : {model_name}")
    print(f"  Channel   : {channel_url}")
    print(f"  FPS Target: {frames_per_second} frames/second")
    print("#" * 60)

    # --- Collect all videos from channel + playlists ---
    all_videos = collect_all_video_urls(channel_url)

    # --- Filter videos that match the model name (ALL matches, no limit) ---
    print(f"\n[INFO] Filtering videos matching '{model_name}'...")

    matched_videos = []

    for video in all_videos:
        title = video.get("title", "")
        description = video.get("description", "")

        # If description is empty from flat extraction, fetch full metadata
        if not description:
            full_meta = fetch_full_metadata(video["id"])
            if full_meta:
                title = full_meta["title"]
                description = full_meta["description"]

        if matches_model(title, description, model_name):
            matched_videos.append({
                "id": video["id"],
                "title": title,
                "description": description,
            })
            print(f"  \u2705 MATCH  : {title}")
        else:
            print(f"  \u274c SKIP   : {title}")

    print(f"\n[INFO] Total matched videos: {len(matched_videos)}")

    if not matched_videos:
        print(f"\n[WARN] No matching videos for {make} {model_name}. Skipping.")
        return

    # --- Process each matched video ---
    # Folder: Dataset_coll/<Make>/<Model>/
    model_folder = os.path.join(DATASET_ROOT, sanitize_name(make), sanitize_name(model_name))
    os.makedirs(model_folder, exist_ok=True)

    total_frames = 0

    for idx, video in enumerate(matched_videos):

        video_id = video["id"]
        video_title = video["title"]

        print(f"\n{'='*60}")
        print(f"  Video {idx+1}/{len(matched_videos)}")
        print(f"  ID   : {video_id}")
        print(f"  Title: {video_title}")
        print(f"{'='*60}")

        frames_saved = extract_frames(
            video_id=video_id,
            video_title=video_title,
            model_root=model_folder,
            frames_per_second=frames_per_second,
        )

        total_frames += frames_saved

    # --- Deduplicate final folder ---
    print("\n" + "=" * 60)
    print("  RUNNING DEDUPLICATION ON FINAL FRAMES")
    print("=" * 60)
    deduplicate_final_folder(model_folder)

    # --- Final Summary ---
    print("\n" + "=" * 60)
    print("  EXTRACTION COMPLETE")
    print(f"  Make          : {make}")
    print(f"  Model         : {model_name}")
    print(f"  Videos Processed: {len(matched_videos)}")
    print(f"  Total Frames Saved: {total_frames}")
    print(f"  Saved To      : {model_folder}/")
    print("=" * 60)

    # Print folder structure summary
    print("\n[FOLDER STRUCTURE]")
    for root, dirs, files in os.walk(model_folder):
        level = root.replace(model_folder, "").count(os.sep)
        indent = "  " * level
        print(f"{indent}{os.path.basename(root)}/")
        if level == 1:
            print(f"{'  ' * (level+1)}({len(files)} frames)")


# -------------------------------
# MAIN EXECUTION
# -------------------------------

def main():
    parser = argparse.ArgumentParser(
        description="Extract car frames from YouTube channels (Excel-driven)"
    )
    parser.add_argument("--make", type=str, default=None,
                        help="Run only for this Make (e.g. 'Honda')")
    parser.add_argument("--model", type=str, default=None,
                        help="Run only for this Model (e.g. 'Civic'). Requires --make.")
    args = parser.parse_args()

    # Load all entries from Excel
    all_entries = load_entries_from_excel()

    if not all_entries:
        print("[ERROR] No entries found in Excel. Exiting.")
        sys.exit(1)

    # Filter entries if --make / --model provided
    if args.make:
        filtered = [e for e in all_entries if e["make"].lower() == args.make.lower()]
        if args.model:
            filtered = [e for e in filtered if e["model"].lower() == args.model.lower()]
        if not filtered:
            print(f"[ERROR] No matching entry for --make='{args.make}' --model='{args.model or '*'}'")
            print("  Available makes:", sorted(set(e["make"] for e in all_entries)))
            sys.exit(1)
        entries_to_process = filtered
    else:
        entries_to_process = all_entries

    print(f"\n[INFO] Will process {len(entries_to_process)} make/model entries sequentially.")
    print("=" * 60)

    for idx, entry in enumerate(entries_to_process):
        make = entry["make"]
        model_name = entry["model"]
        youtube_url = entry["youtube_url"]

        print(f"\n\n{'*'*60}")
        print(f"  ENTRY {idx+1}/{len(entries_to_process)}: {make} — {model_name}")
        print(f"{'*'*60}")

        try:
            process_single_entry(
                make=make,
                model_name=model_name,
                channel_url=youtube_url,
                frames_per_second=FRAMES_PER_SECOND,
            )
        except Exception as ex:
            print(f"\n[ERROR] Failed processing {make} {model_name}: {ex}")
            print("  Continuing to next entry...")
            continue

    print("\n\n" + "=" * 60)
    print("  ALL ENTRIES PROCESSED")
    print(f"  Total entries: {len(entries_to_process)}")
    print(f"  Output root : {DATASET_ROOT}/")
    print("=" * 60)


if __name__ == "__main__":
    main()
