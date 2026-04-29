# CarDataset Pipeline — UI Specification Document
**Version 1.0 | Desktop Web App | Audience: ML Engineers / Data Scientists**

---

## 1. OVERVIEW

### 1.1 Product Purpose
A browser-based dashboard for managing and monitoring an automated car image dataset collection pipeline. The tool reads car Make/Model entries from an Excel file, scrapes matching YouTube videos, extracts frames via AI filtering (YOLOv8), and deduplicates results — all observable and controllable through the UI.

### 1.2 Design Principle
**Functional dashboard** in the spirit of Grafana / Weights & Biases.
- Data-dense but scannable
- Dark background with high-contrast accent colors
- Every screen answers: *"What is happening? What happened? What do I do next?"*
- No decorative fluff — every element earns its place

### 1.3 Visual Language
| Token | Value |
|---|---|
| Background | `#0F1117` |
| Surface | `#1A1D27` |
| Surface Raised | `#22263A` |
| Border | `#2E3248` |
| Text Primary | `#E8EAF2` |
| Text Secondary | `#7B82A0` |
| Accent Blue | `#4F8EF7` |
| Accent Green | `#3DD68C` |
| Accent Amber | `#F7B84F` |
| Accent Red | `#F75A5A` |
| Font Display | `"JetBrains Mono"` (headings, labels) |
| Font Body | `"IBM Plex Sans"` (prose, descriptions) |

---

## 2. INFORMATION ARCHITECTURE

```
App
├── [1] Dashboard (Home)          ← Live overview of all active jobs
├── [2] New Job                   ← Excel upload → configure → launch
│   ├── 2A  Upload Excel
│   ├── 2B  Entry Review Table
│   ├── 2C  Video Selection       ← NEW: pick how many videos per entry
│   └── 2D  Launch Confirmation
├── [3] Jobs                      ← Queue of all jobs (running + history)
│   ├── Job List View
│   └── Job Detail View
│       ├── Per-entry progress
│       ├── Per-video progress
│       └── Live log stream
├── [4] Frame Viewer              ← Browse saved / final / ignored / deduped frames
│   ├── Model Selector
│   ├── Folder Tabs
│   └── Image Grid
└── [5] Dataset Stats             ← Per-model and per-video output statistics
```

---

## 3. SCREEN-BY-SCREEN SPECIFICATION

---

### SCREEN 1 — Dashboard (Home)

**Purpose:** First thing the user sees. Shows the health of all running jobs at a glance.

#### Layout
```
┌─────────────────────────────────────────────────────────────────┐
│  TOPBAR: Logo | Nav: Dashboard · New Job · Jobs · Frames · Stats │
├──────────────────────────────────┬──────────────────────────────┤
│  STAT CARDS ROW (4 cards)        │                              │
│  [Active Jobs] [Total Entries]   │                              │
│  [Frames Today] [Dedup Saved]    │                              │
├──────────────────────────────────┤  ACTIVE JOB FEED             │
│  ACTIVE JOBS TABLE               │  (live terminal log          │
│  ─────────────────────────────   │   for selected job)          │
│  Job ID | Make | Model | Stage   │                              │
│         | Progress | ETA | ●     │                              │
│  ─────────────────────────────   │                              │
│  [row] Honda / Civic             │                              │
│  [row] Toyota / Camry            │                              │
├──────────────────────────────────┴──────────────────────────────┤
│  RECENT COMPLETIONS (last 5)     │  mini bar chart: frames/job  │
└─────────────────────────────────────────────────────────────────┘
```

#### Components

**Stat Cards (4x)**
Each card shows:
- Icon (monochrome)
- Label (secondary text)
- Value (large, monospaced)
- Delta since last session (↑ / ↓ in accent color)

| Card | Value type | Accent |
|---|---|---|
| Active Jobs | Count | Blue |
| Entries Queued | Count | Amber |
| Frames Extracted Today | Count | Green |
| Duplicates Removed Today | Count | Secondary |

**Active Jobs Table**
Columns: `Job ID` · `Make` · `Model` · `Current Stage` · `Progress Bar` · `Frames So Far` · `Status Dot`

- Status dot: ● Green = running, ● Amber = queued, ● Red = error
- Progress bar: segmented — shows stages (Scan → Match → Extract → Dedup) with color fill
- Clicking a row opens Job Detail (Screen 3B)

**Stage Progress Bar (inline)**
```
[■■■■■■░░░░░░░░░░░░░░]  Extracting Frames  32%
 Scan ✓ | Match ✓ | Extract → | Dedup ○
```

**Live Log Feed (right panel)**
- Auto-scrolling terminal output for the selected/highlighted job
- Monospaced font, color-coded prefixes:
  - `[INFO]` → dim white
  - `[MATCH ✓]` → green
  - `[SKIP ✗]` → red dim
  - `[WARN]` → amber
  - `[ERROR]` → red bright
  - `[PROGRESS]` → blue
- Toggle: `Pause scroll` / `Follow`

---

### SCREEN 2A — New Job: Upload Excel

**Purpose:** Entry point for starting a new data collection job.

#### Layout
```
┌──────────────────────────────────────────┐
│  New Job  ›  Step 1 of 4: Upload Excel   │
├──────────────────────────────────────────┤
│                                          │
│   ┌─────────────────────────────────┐    │
│   │                                 │    │
│   │   ⬆  Drop your Excel file here  │    │
│   │   or click to browse            │    │
│   │                                 │    │
│   │   Accepts: .xlsx                │    │
│   └─────────────────────────────────┘    │
│                                          │
│   ── OR ──                               │
│                                          │
│   Use currently loaded file:             │
│   📄  US_car make model data.xlsx        │
│       Last used: 2 hours ago             │
│       [Use This File]                    │
│                                          │
│   ──────────────────────────────         │
│              [ Next → ]                  │
└──────────────────────────────────────────┘
```

#### Behavior
- Drag-and-drop zone with dashed animated border on hover
- On upload: parse and validate Excel immediately (check for required columns B, C, E)
- Show inline error if columns are missing or file is malformed
- "Use This File" shortcut remembers the last uploaded file path

---

### SCREEN 2B — New Job: Entry Review Table

**Purpose:** Show the user all entries parsed from Excel before running. Allow selection of which entries to include.

#### Layout
```
┌─────────────────────────────────────────────────────────────┐
│  New Job  ›  Step 2 of 4: Review Entries                    │
├──────────────────────────────────────────────────────────────┤
│  Parsed: 47 entries  |  Selected: 47  |  [Select All]       │
│  Filter: [________ search make/model ________]               │
├──────────────────────────────────────────────────────────────┤
│  ☑  #   Make      Model        YouTube Channel    Status     │
│  ☑  1   Honda     Civic        @HondaOfficial     ✓ Valid    │
│  ☑  2   Honda     Accord       @HondaOfficial     ✓ Valid    │
│  ☑  3   Toyota    Camry        @ToyotaUSA         ✓ Valid    │
│  ☐  4   Ford      Mustang      (empty URL)        ✗ No URL   │
│  ...                                                          │
├──────────────────────────────────────────────────────────────┤
│  [ ← Back ]                          [ Next: Select Videos →]│
└──────────────────────────────────────────────────────────────┘
```

#### Components

**Entry Table**
- Checkbox per row (include/exclude from job)
- Columns: `#` · `Make` · `Model` · `YouTube Channel` · `Validation Status`
- Validation statuses:
  - ✓ Valid — green dot
  - ✗ No URL — red dot, row dimmed
  - ⚠ Invalid URL — amber dot
- Sortable by Make, Model
- Search/filter bar (live filter as user types)
- Bulk select: Select All / Deselect All / Select Valid Only

---

### SCREEN 2C — New Job: Video Selection

**Purpose:** For each selected entry, the pipeline first scans the YouTube channel and returns a list of matched videos. The user can then choose how many to process (default: all).

> ⚠️ This is the key new feature requested.

#### Flow
1. User clicks "Next" from Step 2B
2. UI shows a loading state: *"Scanning YouTube channels for matched videos…"*
3. Once scan completes, a table appears per entry showing matched videos
4. User adjusts video count per entry (or globally)
5. User confirms and proceeds to launch

#### Layout
```
┌──────────────────────────────────────────────────────────────────┐
│  New Job  ›  Step 3 of 4: Select Videos to Process              │
├──────────────────────────────────────────────────────────────────┤
│  Scanning channels...   [████████░░░░░░░░░░░░]  3/5 entries     │
├──────────────────────────────────────────────────────────────────┤
│  ┌────────────────────────────────────────────────────────────┐  │
│  │ Honda Civic   ·  @HondaOfficial   ·  14 videos matched     │  │
│  │                                                            │  │
│  │  Process:  [All 14 ▼]   or  [____] videos                 │  │
│  │  ─────────────────────────────────────────────             │  │
│  │  ☑  Honda Civic 2024 – Full Review                        │  │
│  │  ☑  2024 Honda Civic Sport – Walkaround                   │  │
│  │  ☑  Civic vs Corolla – Exterior Comparison                │  │
│  │  ☑  2023 Honda Civic Type R Unveiled                      │  │
│  │  ...  [Show all 14]                                        │  │
│  └────────────────────────────────────────────────────────────┘  │
│                                                                   │
│  ┌────────────────────────────────────────────────────────────┐  │
│  │ Toyota Camry  ·  @ToyotaUSA  ·  9 videos matched           │  │
│  │  Process:  [All 9 ▼]                                       │  │
│  │  ...                                                        │  │
│  └────────────────────────────────────────────────────────────┘  │
│                                                                   │
│  Global override:  Process first [___] videos for ALL entries    │
│                    [Apply to All]                                 │
│                                                                   │
│  Total videos to process: 23                                      │
│  [ ← Back ]                              [ Next: Review & Run →] │
└──────────────────────────────────────────────────────────────────┘
```

#### Components

**Per-entry Video Panel (collapsible card)**
- Header: Make · Model · Channel Handle · `N videos matched`
- Dropdown: "All N" / "First N" / "Custom"
- Custom mode: numeric stepper input (1 → N)
- Expandable video list: shows title of each matched video with checkbox (fine-grained selection)
- If a video is unchecked individually, the count updates live

**Global Override Bar**
- "Process first N videos for ALL entries" — applies uniformly
- Shows running total: "Total videos selected across all entries: 23"

**Scan Progress State**
- While scanning: per-entry skeleton row with spinner
- Completed entries appear as cards; pending entries show `Scanning…`
- If a channel scan fails: shows ⚠ with error reason, option to retry

---

### SCREEN 2D — New Job: Review & Launch

**Purpose:** Final confirmation screen before kicking off the job.

#### Layout
```
┌──────────────────────────────────────────────────────┐
│  New Job  ›  Step 4 of 4: Review & Launch            │
├──────────────────────────────────────────────────────┤
│  JOB SUMMARY                                         │
│  ─────────────────────────────────────────────────   │
│  Entries        : 5                                  │
│  Total Videos   : 23                                 │
│  Frames/Second  : 3 (default)                        │
│  Parallel Jobs  : up to 3 (system default)           │
│  Output Root    : Dataset_coll/                      │
│                                                      │
│  ENTRIES BREAKDOWN                                   │
│  Honda Civic     →  14 videos                        │
│  Toyota Camry    →   9 videos                        │
│  Ford Mustang    →   0 videos  ⚠ none matched        │
│                                                      │
│  ─────────────────────────────────────────────────   │
│  Estimated time : ~45 minutes (rough estimate)       │
│                                                      │
│  [ ← Back ]                   [🚀  Launch Job ]      │
└──────────────────────────────────────────────────────┘
```

---

### SCREEN 3A — Jobs: Queue View

**Purpose:** See all jobs — running, queued, completed, failed.

#### Layout
```
┌────────────────────────────────────────────────────────────────┐
│  Jobs                                   [ + New Job ]          │
├────────────────────────────────────────────────────────────────┤
│  Filter: [All ▼]  [Running ▼]  [Today ▼]   🔍 search          │
├────────────────────────────────────────────────────────────────┤
│  JOB ID   CREATED      ENTRIES  VIDEOS  STATUS    PROGRESS     │
│  ────────────────────────────────────────────────────────────  │
│  JOB-007  2 min ago    5        23      ● Running  [████░░] 42%│
│  JOB-006  1 hr ago     3        11      ✓ Done     [██████]100%│
│  JOB-005  3 hrs ago    2         6      ✓ Done     [██████]100%│
│  JOB-004  Yesterday    5        18      ✗ Failed   [███░░░] 51%│
│  JOB-003  2 days ago   1         4      ✓ Done     [██████]100%│
├────────────────────────────────────────────────────────────────┤
│  Showing 5 of 12 jobs                  [ Load More ]           │
└────────────────────────────────────────────────────────────────┘
```

#### States
- **Running**: animated progress bar, status dot pulses
- **Done**: green checkmark, clickable to see results
- **Failed**: red ✗, shows error snippet on hover, "Retry" button
- **Queued**: amber dot, position in queue shown

---

### SCREEN 3B — Job Detail View

**Purpose:** Full drill-down into a single job. Shows per-entry and per-video status.

#### Layout
```
┌──────────────────────────────────────────────────────────────────┐
│  ← Jobs  /  JOB-007  ·  Started 2 min ago  ·  ● Running         │
├──────────────────────────────────────────────────────────────────┤
│  OVERALL PROGRESS                                                 │
│  [████████████░░░░░░░░░░░░░░░░]  42%  ·  ETA ~26 min             │
│  Stage: Extracting Frames  (Honda Civic, video 3/14)             │
├──────────────────────────────────────────────────────────────────┤
│  ENTRIES (5)                    │  LIVE LOG                      │
│  ─────────────────────────────  │  ─────────────────────────     │
│  ▼ Honda Civic      ● Running  │  [INFO] Stream FPS: 29.97      │
│      Video 1/14  ✓ Done        │  [INFO] Saving every 10 frames │
│      Video 2/14  ✓ Done        │  [PROGRESS] Total:90 Final:34  │
│    → Video 3/14  ● Running     │  [INFO] Frame f00091.jpg saved │
│      Video 4/14  ○ Queued      │  [MATCH ✓] Honda Civic 2024…  │
│      ...                        │  [SKIP ✗]  Honda HR-V Review  │
│                                 │                                 │
│  ▶ Toyota Camry     ○ Queued   │  [ Pause ] [ Clear ] [ Copy ]  │
│  ▶ Ford Mustang     ○ Queued   │                                 │
│                                 │                                 │
├─────────────────────────────────┴─────────────────────────────── │
│  VIDEO-LEVEL STATS (Honda Civic, current entry)                  │
│  Vid #  Title                    Frames  Final  Ignored  Status  │
│  1      Civic 2024 Full Review   341     112     229     ✓ Done  │
│  2      Civic Sport Walkaround   289      98     191     ✓ Done  │
│  3      Civic vs Corolla         ...      ...    ...    ● Active │
└──────────────────────────────────────────────────────────────────┘
```

#### Per-entry accordion
- Expand/collapse each entry
- Each video row shows: title, total frames saved, final count, ignored count, status
- Clicking a video row jumps to Frame Viewer filtered to that video

#### Actions (top right)
- `Pause Job` — pauses after current video completes
- `Cancel Job` — kills job, keeps data collected so far
- `View Frames` — shortcut to Frame Viewer for this job

---

### SCREEN 4 — Frame Viewer

**Purpose:** Browse all extracted images for a given Make/Model, organized by folder.

#### Layout
```
┌──────────────────────────────────────────────────────────────────┐
│  Frame Viewer                                                    │
├──────────────────────────────────────────────────────────────────┤
│  Make: [Honda ▼]   Model: [Civic ▼]   Video: [All ▼]            │
├──────────────────────────────────────────────────────────────────┤
│  Tabs:  [ Saved 1,240 ]  [ Final 412 ]  [ Ignored 828 ]  [ Deduped 198 ] │
├──────────────────────────────────────────────────────────────────┤
│  Sort: [Newest ▼]   Grid Size: [● S  ○ M  ○ L]   🔍             │
│                                                                   │
│  ┌──────┐ ┌──────┐ ┌──────┐ ┌──────┐ ┌──────┐ ┌──────┐        │
│  │[img] │ │[img] │ │[img] │ │[img] │ │[img] │ │[img] │        │
│  │f0001 │ │f0002 │ │f0003 │ │f0004 │ │f0005 │ │f0006 │        │
│  └──────┘ └──────┘ └──────┘ └──────┘ └──────┘ └──────┘        │
│  ┌──────┐ ┌──────┐ ┌──────┐ ┌──────┐ ┌──────┐ ┌──────┐        │
│  │[img] │ │[img] │ │[img] │ │[img] │ │[img] │ │[img] │        │
│  └──────┘ └──────┘ └──────┘ └──────┘ └──────┘ └──────┘        │
│                                                                   │
│  Showing 1–48 of 412                     [ Load More ]           │
└──────────────────────────────────────────────────────────────────┘
```

#### Tabs Explained
| Tab | Folder | Description |
|---|---|---|
| Saved | `saved/` | Every extracted frame |
| Final | `final/` | YOLO-passed frames (car present, no person) |
| Ignored | `ignored/` | YOLO-rejected frames |
| Deduped | `duplicates_removed_final/` | Final after deduplication |

#### Image Card (on hover)
```
┌──────────────────┐
│                  │
│   [image]        │
│                  │
│  ─────────────── │
│  vid_f00034.jpg  │
│  Video: Civic '24│
│  640×480         │
└──────────────────┘
```

#### Lightbox (on click)
- Full-size image
- Filename, video source, frame number
- Arrow navigation (prev/next)
- Keyboard shortcuts: ← → to navigate, Esc to close

#### Filters
- Make dropdown → updates Model dropdown (dependent)
- Video dropdown: "All" or specific video title
- Tab: switches folder view, count badge on each tab

---

### SCREEN 5 — Dataset Stats

**Purpose:** Summary statistics for completed jobs. Gives ML engineers a picture of dataset quality.

#### Layout
```
┌────────────────────────────────────────────────────────────────┐
│  Dataset Stats                                                 │
├──────────────────────────────┬─────────────────────────────── │
│  PER-MODEL TABLE             │  CHART PANEL                   │
│  ─────────────────────────── │  ───────────────────────────   │
│  Make    Model   Videos  Fra  │  [Bar Chart]                   │
│                  Proc'd  mes  │   Final frames per model       │
│  Honda   Civic   14      412  │                                │
│  Honda   Accord   9      287  │  [Stacked Bar Chart]           │
│  Toyota  Camry    9      341  │   Saved vs Final vs Ignored    │
│  Toyota  Corolla  6      198  │   per model                    │
│  Ford    Mustang  0        0  │                                │
│                               │  [Mini stat]                   │
│  [Export CSV]                 │   Avg dedup reduction: 52%     │
│                               │                                │
├──────────────────────────────┴─────────────────────────────── │
│  PER-VIDEO TABLE (selected model: Honda Civic)                 │
│  Video Title              Frames  Final  Ignored  Deduped     │
│  Civic 2024 Full Review    341     112     229      54         │
│  Civic Sport Walkaround    289      98     191      47         │
│  Civic vs Corolla          210      79     131      38         │
│  Civic Type R Unveiled     400     123     277      59         │
└────────────────────────────────────────────────────────────────┘
```

#### Charts
1. **Horizontal Bar Chart** — Final frames per Make/Model, sorted descending
2. **Stacked Bar** — Saved / Final / Ignored breakdown per model (green / amber / red segments)
3. **Stat Callout** — Average deduplication reduction % across all models

#### Per-Video Table
- Shown below the model table
- Appears when user clicks a model row
- Columns: Video Title · Frames Saved · Final · Ignored · Deduped · Dedup Reduction %

---

## 4. GLOBAL COMPONENTS

### 4.1 Top Navigation Bar
```
┌─────────────────────────────────────────────────────────┐
│  ◈ CarDataset    Dashboard  New Job  Jobs  Frames  Stats │
│                                           [JOB-007 ●] ▶ │
└─────────────────────────────────────────────────────────┘
```
- Logo left, nav links center-left
- Right side: active job pill (shows current running job with live progress %)
- Clicking the pill jumps to Job Detail

### 4.2 Stage Progress Tracker (reusable)
Used in Job Detail and Job Cards
```
  ◉ Scan  →  ◉ Match  →  ● Extract  →  ○ Dedup
  ✓ Done     ✓ Done      ▶ Active       ○ Waiting
```

### 4.3 Status Badges
| Badge | Color | Usage |
|---|---|---|
| ● Running | Accent Blue (animated pulse) | Active job/video |
| ✓ Done | Accent Green | Completed |
| ○ Queued | Dim Gray | Waiting to start |
| ✗ Failed | Accent Red | Error state |
| ⚠ Warning | Accent Amber | Partial match / no URL |

### 4.4 Live Log Terminal Component
- Monospace font (`JetBrains Mono`)
- Dark bg (`#0A0C12`), subtle scanline texture
- Color-coded prefix tags: INFO / WARN / ERROR / MATCH / SKIP / PROGRESS
- Auto-scroll with `Follow` toggle
- Max height with internal scroll (not page scroll)
- `Copy All` and `Clear` buttons (icon only)

### 4.5 Empty States
Each screen has a designed empty state:
- **Jobs (no jobs yet):** "No jobs run yet. Start one → [New Job]"
- **Frame Viewer (no frames):** "No frames collected for this model yet."
- **Dataset Stats (no data):** "Run a job to start seeing stats."

All empty states use a subtle icon + one-line description + CTA button.

---

## 5. USER FLOWS

### Flow A: Run a New Job (Primary)
```
Dashboard
  → Click [+ New Job]
    → Upload Excel (2A)
    → Review entries, select/deselect (2B)
    → See matched videos, set count per entry (2C)   ← KEY NEW STEP
    → Review summary, click [Launch] (2D)
    → Redirected to Job Detail (3B) — live monitoring begins
    → Job completes → banner notification
    → Click [View Frames] → Frame Viewer (4)
    → Click [View Stats] → Dataset Stats (5)
```

### Flow B: Monitor a Running Job
```
Dashboard → Active Jobs Table → Click row
  → Job Detail (3B) — see per-entry, per-video progress
  → Watch live log
  → Expand entry accordion to see video-level stats
```

### Flow C: Browse Frames Post-Run
```
Frames (top nav)
  → Select Make / Model / Video
  → Toggle tabs: Saved / Final / Ignored / Deduped
  → Adjust grid size
  → Click image → Lightbox → navigate with arrows
```

### Flow D: Review Dataset Quality
```
Stats (top nav)
  → See per-model table
  → Click a model row → per-video table appears
  → Read bar charts (frames breakdown)
  → Export CSV if needed
```

---

## 6. RESPONSIVE BEHAVIOR

This is a **desktop-first** app (1280px+ target). No mobile optimization required.

| Breakpoint | Behavior |
|---|---|
| ≥1440px | Full two-column layouts on Dashboard and Job Detail |
| 1280–1439px | Slightly condensed table columns, log panel collapsible |
| <1280px | Single column, panels stack vertically (graceful degradation only) |

---

## 7. NOTIFICATIONS & FEEDBACK

### Toast Notifications (bottom-right)
| Event | Type | Message |
|---|---|---|
| Job launched | Info (blue) | "JOB-007 started — 5 entries, 23 videos" |
| Job completed | Success (green) | "JOB-007 complete — 412 final frames collected" |
| Job failed | Error (red) | "JOB-007 failed at Honda Civic — see log" |
| Channel scan done | Info | "Scan complete — 23 matched videos found" |
| No videos matched | Warning | "No videos matched for Ford Mustang" |

### Inline Validation (New Job flow)
- Excel parse errors shown inline below upload zone
- Entry rows with invalid/missing URL shown with ✗ and dimmed
- Video count input: if user types > N, clamp to N with tooltip "Max N available"

---

## 8. SCREENS SUMMARY TABLE

| # | Screen | Route | Core Purpose |
|---|---|---|---|
| 1 | Dashboard | `/` | Live overview of all active + recent jobs |
| 2A | Upload Excel | `/new/upload` | Upload or reuse Excel data source |
| 2B | Review Entries | `/new/entries` | Select which Make/Model entries to run |
| 2C | Video Selection | `/new/videos` | Set how many matched videos per entry |
| 2D | Launch | `/new/confirm` | Final summary before running |
| 3A | Jobs Queue | `/jobs` | All jobs: running, queued, done, failed |
| 3B | Job Detail | `/jobs/:id` | Per-entry, per-video progress + live log |
| 4 | Frame Viewer | `/frames` | Browse saved/final/ignored/deduped images |
| 5 | Dataset Stats | `/stats` | Per-model & per-video extraction statistics |

---

*End of UI Specification — CarDataset Pipeline v1.0*
