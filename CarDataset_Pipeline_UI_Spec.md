# Car Dataset Collection Pipeline — UI Specification Document

**Version:** 1.0  
**Target Users:** Data Scientists / ML Engineers  
**Platform:** Desktop Web App (Browser)  
**Visual Style:** Functional Dashboard (Grafana / Weights & Biases inspired)  
**Job Mode:** Multiple Parallel Jobs  

---

## 1. Product Overview

### 1.1 Purpose
A browser-based dashboard for ML engineers to manage, monitor, and review an automated YouTube-to-car-image pipeline. Users upload an Excel file defining car Make/Model/Channel mappings, configure video selection, launch jobs, and monitor real-time extraction progress — all without touching the CLI.

### 1.2 Core User Goals
- Upload Excel & preview entries before running
- Select how many matched videos to process per model (default: all)
- Launch and monitor multiple parallel extraction jobs
- View per-video and per-model frame statistics
- Browse frames across saved / final / ignored / deduped folders
- Review deduplication groupings and outcomes

### 1.3 Out of Scope (per requirements)
- Tweaking YOLO / pHash pipeline parameters (locked to code defaults)
- Manual frame approval / human-in-the-loop review

---

## 2. Information Architecture

```
App
├── 1. Dashboard (Home)               — Active jobs overview + stats
├── 2. New Job                        — Excel upload → Entry config → Launch
│   ├── 2a. Upload Step
│   ├── 2b. Entry Review & Video Selector
│   └── 2c. Launch Confirmation
├── 3. Job Monitor                    — Live progress per parallel job
│   ├── 3a. Job List (all jobs)
│   └── 3b. Job Detail (single job drill-down)
├── 4. Dataset Explorer               — Browse output per Make/Model
│   ├── 4a. Make/Model tree
│   ├── 4b. Frame Viewer (tabbed: saved / final / ignored / deduped)
│   └── 4c. Per-video stats breakdown
└── 5. Deduplication Review           — Group viewer, kept vs removed stats
```

---

## 3. Screen Specifications

---

### Screen 1: Dashboard (Home)

**Purpose:** At-a-glance health of the system — active jobs, recent completions, and top-level dataset stats.

#### Layout
- Top bar: App name, nav links, "New Job" CTA button (primary)
- Left panel (25%): Active Jobs sidebar — live-updating list of running jobs with mini progress bars
- Main area (75%): Stats cards row + Recent Jobs table

#### Components

**Stats Cards Row (4 cards)**
| Card | Metric |
|------|--------|
| Total Models Processed | Count of completed make/model entries |
| Total Frames (Final) | Sum of all frames in `final/` folders |
| Total Frames (Deduped) | Sum of all `duplicates_removed_final/` frames |
| Active Jobs | Count of currently running parallel jobs |

**Active Jobs Sidebar**
- Each job card shows:
  - Make + Model label
  - Current stage badge: `SCANNING` / `FILTERING` / `EXTRACTING` / `DEDUPING` / `DONE` / `ERROR`
  - Mini progress bar (frames saved / estimated total)
  - Elapsed time
  - Click → navigates to Job Detail (Screen 3b)

**Recent Jobs Table**
Columns: Make | Model | Videos Processed | Frames Saved | Final Frames | Deduped Frames | Duration | Status | Actions (View)

**Empty State**
When no jobs have run: large illustration + "Upload an Excel file to get started" + "New Job" button.

---

### Screen 2: New Job

**Purpose:** Guide the user through uploading an Excel file, reviewing entries, configuring video counts, and launching jobs.

#### Step 2a — Upload

**Layout:** Centered card, step indicator (1 of 3)

**Components**
- Drag-and-drop zone: "Drop your Excel file here or click to browse"
  - Accepts `.xlsx` only
  - Shows file name + size after selection
  - Inline validation: checks for required columns (B: Make, C: Model, E: YouTube URL)
- Upload button: "Parse Entries →"
- Loading state: spinner + "Reading Excel file..."
- Error states:
  - Wrong file type: "Please upload a .xlsx file"
  - Missing columns: "Column E (YouTube URL) not found — check your file format"
  - Zero valid entries: "No valid make/model/URL rows found"

---

#### Step 2b — Entry Review & Video Selector

**Purpose:** Show all parsed entries, let the user enable/disable individual rows, and set the video limit per model.

**Layout:** Full-width table + sticky bottom action bar. Step indicator (2 of 3).

**Top Summary Bar**
- "X entries loaded from [filename.xlsx]"
- "Select All / Deselect All" toggle
- Search/filter bar: filter by Make or Model name

**Entry Table**
Columns:
| # | ✓ | Make | Model | YouTube Channel URL | Videos Found | Video Limit | Status |
|---|---|------|-------|---------------------|--------------|-------------|--------|

- **✓ Checkbox:** Include/exclude this entry from the job
- **Make / Model:** Read-only, from Excel
- **YouTube Channel URL:** Shown truncated with external link icon
- **Videos Found:** Initially shows "—" then populates after user clicks "Scan Channels". Shows count of matched videos (e.g. "12 matched")
- **Video Limit:** Number input (spinner).
  - Default: "All" (no limit, shows the full matched count)
  - User can type a number or use up/down arrows to set a cap
  - If user sets limit > matched count, auto-clamp to matched count with a tooltip: "Only 12 videos matched"
  - Visual indicator: "6 / 12 selected" shown as a small pill
- **Status:** `NOT SCANNED` → `SCANNING...` → `12 MATCHED` / `0 MATCHED` (warning)

**"Scan All Channels" Button**
- Triggers the flat-extraction scan for all checked entries
- Shows a progress indicator: "Scanning 3 of 5 channels..."
- Individual row statuses update in real time
- Rows with 0 matched videos are highlighted with a warning and auto-unchecked

**Sticky Bottom Bar**
- Left: "X of Y entries selected | Z total videos to process"
- Right: "← Back" | "Launch Jobs →" (disabled until at least 1 entry scanned & selected)

---

#### Step 2c — Launch Confirmation

**Layout:** Modal overlay or confirmation page. Step indicator (3 of 3).

**Content**
- Summary table: Make | Model | Videos to Process
- Total count: "X videos across Y models will be processed in parallel"
- Note: "Jobs run in parallel. You can monitor progress on the Dashboard."
- Buttons: "← Edit" | "🚀 Launch Jobs"

---

### Screen 3: Job Monitor

#### Screen 3a — Job List

**Purpose:** All jobs (active, completed, failed) in one view.

**Layout:** Full-width table with filter tabs at top.

**Filter Tabs:** All | Running | Completed | Failed

**Job Table**
Columns: Make | Model | Videos | Stage | Progress | Frames (Saved / Final / Deduped) | Started | Duration | Actions

- **Stage badge** (color-coded):
  - `QUEUED` — grey
  - `SCANNING` — blue
  - `EXTRACTING` — amber
  - `DEDUPING` — purple
  - `DONE` — green
  - `ERROR` — red

- **Progress bar:** Shows frame extraction progress (frames saved / estimated)
- **Actions:** View Details | Re-run | Cancel (if running)

---

#### Screen 3b — Job Detail

**Purpose:** Deep-dive into a single running or completed job.

**Layout:** Two-column. Left: Job metadata + stage timeline. Right: Live log stream.

**Left Panel — Job Metadata**
- Make, Model, Channel URL
- Videos matched (total found vs selected by user)
- Current stage with animated stage pipeline:
  ```
  [SCAN] → [FILTER] → [EXTRACT] → [DEDUP] → [DONE]
    ✓          ✓         ⟳ (active)    —         —
  ```
- Per-stage timing (e.g. "Scan: 14s | Filter: 3s | Extract: running 2m 14s")

**Per-Video Progress Sub-table** (shown during EXTRACT stage)
Columns: Video Title | Frames Saved | Final | Ignored | Status
- Each video row updates in real time
- Shows current video being processed with a pulsing indicator

**Right Panel — Live Log**
- Scrollable terminal-style log output (dark background, monospace font)
- Mirrors the CLI `print()` output
- Auto-scrolls to bottom; toggle to pause auto-scroll
- Log level color coding:
  - `[INFO]` — white
  - `[WARN]` — amber
  - `[ERROR]` — red
  - `[DONE]` — green
  - `[PROGRESS]` — cyan
  - `[DEDUP]` — purple
- Search/filter within log
- "Copy Log" button

**Bottom Action Bar**
- "View Dataset →" (links to Screen 4 for this model)
- "Re-run" (if done/failed)
- "Cancel" (if running)

---

### Screen 4: Dataset Explorer

**Purpose:** Browse the output dataset organized by Make → Model → Frame folders.

#### Screen 4a — Make/Model Tree

**Layout:** Left sidebar tree + right content area.

**Left Sidebar — Tree Navigator**
```
▼ Honda (3 models)
    ├─ Civic          [248 final | 89 deduped]
    ├─ Accord         [312 final | 104 deduped]
    └─ CR-V           [0 final]  ⚠
▼ Toyota (2 models)
    ├─ Camry          [198 final | 71 deduped]
    └─ Corolla        [156 final | 62 deduped]
```
- Counts shown inline
- Warning icon for models with 0 final frames
- Search bar to filter by make/model name
- Click a model → loads Frame Viewer on the right

**Right Area — Model Overview Card** (before selecting a model)
- Total models, total final frames, total deduped frames
- Quick stats chart: bar chart of final frame counts per model

---

#### Screen 4b — Frame Viewer

**Layout:** Full content area with tab bar + image grid.

**Tab Bar**
```
[ Saved (1,240) ]  [ Final (312) ]  [ Ignored (928) ]  [ Deduped (104) ]
```
Each tab shows count. Active tab highlighted.

**Toolbar (above grid)**
- Grid size toggle: 2 / 3 / 4 / 6 columns
- Sort: by filename, by video, by frame number
- Filter by video: dropdown of all video titles for this model
- Frame count label: "Showing 104 of 312"

**Image Grid**
- Thumbnail cards with:
  - Image preview (lazy loaded)
  - Filename below
  - Video ID tag (small pill)
  - On hover: larger preview tooltip + frame metadata (timestamp, video title)

**Image Detail Modal** (on click)
- Full-size image
- Metadata panel: filename, video title, frame index, folder
- Navigation: ← Previous | Next → arrows
- Close button

---

#### Screen 4c — Per-Video Stats Breakdown

Accessible from a "Stats" tab within the Frame Viewer.

**Per-Video Stats Table**
Columns: Video Title | Video ID | Frames Saved | Final | Ignored | Final % | Status

**Summary Bar Charts**
- Bar chart: Saved vs Final vs Ignored per video
- Pie chart: overall Final / Ignored / Deduped ratio for this model

---

### Screen 5: Deduplication Review

**Purpose:** Understand what was removed and what was kept during deduplication, with group-level visibility.

**Layout:** Two panels — left: group list, right: group detail viewer.

**Left Panel — Group List**
- Filter: All Groups | Large Groups (3+) | Single Images
- Each row:
  - Group # | Size | Representative thumbnail (tiny) | Kept count / Removed count
- Color coding: large groups (orange), single (grey), kept only (green)
- Sort by: group size (desc), kept count

**Right Panel — Group Detail**
- Selected group's images displayed in a grid
- Kept images: green border
- Removed images: red border + semi-transparent overlay + "DUPLICATE" label
- Hamming distance shown between each pair (badge on image corner)
- Group metadata: "6 images | 2 kept | 4 removed | avg distance: 8.3"

**Top Summary Stats Bar**
| Metric | Value |
|--------|-------|
| Total Groups | 87 |
| Groups with 3+ similar images | 12 |
| Total Frames In | 312 |
| Frames Kept (Deduped) | 104 |
| Frames Removed | 208 |
| Reduction | 66.7% |

---

## 4. Global Navigation

**Top Navigation Bar**
```
[🚗 CarDataset]   Dashboard   Jobs   Explorer   Dedup Review         [ + New Job ]
```
- App logo/name (left)
- Nav links (center)
- "New Job" primary CTA (right, always visible)
- Active job count badge on "Jobs" link when jobs are running: `Jobs (3)`

**Breadcrumbs** (on deep pages)
```
Dashboard > Jobs > Honda Civic > Frame Viewer
```

---

## 5. User Flows

### Flow A: First-time Job Launch
```
Dashboard (empty state)
  → Click "New Job"
  → Upload Excel (Step 1)
  → Preview entries table (Step 2)
  → Click "Scan All Channels" → rows populate with video counts
  → Adjust video limits on 1-2 entries
  → Review & Launch (Step 3)
  → Redirect to Dashboard — jobs appear in Active Jobs sidebar
```

### Flow B: Monitor Running Job
```
Dashboard → Active Jobs sidebar → Click job card
  → Job Detail page
  → Watch stage pipeline advance
  → Read live log
  → Per-video table updates in real time
  → Job reaches DONE → "View Dataset" button activates
```

### Flow C: Explore Completed Dataset
```
Dashboard (or nav) → Dataset Explorer
  → Select Make → Select Model
  → Frame Viewer opens on "Final" tab by default
  → Switch to "Deduped" tab to see clean frames
  → Switch to "Ignored" tab to inspect rejected frames
  → Click any frame → full-size modal
  → "Stats" tab → per-video breakdown bar chart
```

### Flow D: Deduplication Review
```
Dataset Explorer → Model → Deduplication Review tab
  OR
  Nav → Dedup Review → filter by model
  → Group list: select a group
  → Right panel: see all similar frames, green = kept, red = removed
  → Inspect hamming distances
```

---

## 6. Component Library

### 6.1 Stage Badge
Pill component with icon + label. States: QUEUED / SCANNING / EXTRACTING / DEDUPING / DONE / ERROR.
Color map: grey / blue / amber / purple / green / red.

### 6.2 Job Card (sidebar)
Compact card: Make+Model header, stage badge, mini progress bar (animated), elapsed timer, click target.

### 6.3 Stats Card
Metric value (large, monospace), label below, optional delta indicator (↑ / ↓).

### 6.4 Frame Thumbnail
Image + filename chip + video tag. Hover: tooltip with metadata. Click: opens detail modal.

### 6.5 Live Log Panel
Dark terminal panel. Monospace font. Color-coded log levels. Auto-scroll toggle. Copy button.

### 6.6 Video Limit Input
Number input with "All" as default null state. Clamps to matched count. Shows "X / Y selected" pill inline.

### 6.7 Progress Bar
Thin horizontal bar, animated shimmer when active. Shows percentage label.

### 6.8 Stage Pipeline Visualizer
Horizontal step tracker with icons: ✓ (done), ⟳ animated (active), — (pending). Timing label below each step.

---

## 7. States & Edge Cases

| Scenario | Handling |
|----------|----------|
| 0 matched videos for a model | Warning row in entry table; auto-uncheck; toast: "No matching videos found for [model]" |
| Job fails mid-extraction | Stage badge → ERROR (red); last log line shown in sidebar; "Re-run" button in detail |
| Channel URL is invalid/private | Error surfaced during scan step: "Could not access channel" in status column |
| Excel has duplicate Make/Model rows | Show warning badge on duplicates; user can deselect one |
| All frames go to ignored (0 final) | Dataset Explorer shows ⚠ on model; Frame Viewer defaults to "Saved" tab with notice |
| Long video title overflow | Truncate with ellipsis + tooltip on hover |
| Network timeout during stream | Log error; frame count freezes; stage remains EXTRACTING; user can cancel/retry |

---

## 8. Visual Design Language

### 8.1 Color Palette
```
Background:       #0F1117  (near-black, base)
Surface:          #1A1D27  (card/panel background)
Border:           #2A2D3A  (subtle dividers)
Text Primary:     #E8EAF0  (bright white-ish)
Text Secondary:   #7B8099  (muted labels)
Accent Blue:      #4C9CF1  (active states, links)
Accent Green:     #3ECF8E  (success, DONE)
Accent Amber:     #F5A623  (warnings, EXTRACTING)
Accent Red:       #F05252  (errors)
Accent Purple:    #A78BFA  (DEDUPING stage)
Accent Cyan:      #22D3EE  (progress logs)
```

### 8.2 Typography
- **Display / Headings:** `DM Mono` or `JetBrains Mono` — gives a technical, data-tool feel
- **Body / Labels:** `IBM Plex Sans` — clean, professional, engineered look
- **Log Output:** `Fira Code` — monospace, familiar terminal feel
- Scale: 12 / 13 / 14 / 16 / 20 / 24 / 32px

### 8.3 Layout
- Base grid: 8px spacing system
- Left sidebar nav: 220px fixed
- Top bar: 56px fixed
- Content area: fluid, max-width 1440px
- Cards: 8px border radius, subtle box shadow
- Tables: no rounded corners (data-dense feel)
- Dense information layout — minimal whitespace, maximum data visibility

### 8.4 Motion
- Stage badge transitions: smooth color + icon swap (150ms ease)
- Progress bars: CSS animated shimmer on active state
- Log panel: smooth auto-scroll (no jump)
- Job card appearance: fade + slide in (200ms) when new job starts
- Image grid: fade-in lazy loading

### 8.5 Iconography
Use outlined icon set (e.g. Phosphor Icons or Tabler Icons):
- 🔄 Refresh/running states
- ✓ Completed
- ⚠ Warning
- ✕ Error / cancel
- 📁 Folder/dataset
- 🎞 Frames
- 📊 Stats
- 🔍 Search/filter

---

## 9. Page-by-Page Wireframe Descriptions

### Dashboard Wireframe
```
┌─────────────────────────────────────────────────────────────────────┐
│ 🚗 CarDataset    Dashboard   Jobs   Explorer   Dedup          [+New] │
├──────────────────┬──────────────────────────────────────────────────┤
│ ACTIVE JOBS      │  ┌──────┐ ┌──────┐ ┌──────┐ ┌──────┐           │
│                  │  │1,240 │ │ 312  │ │ 104  │ │  3   │           │
│ Honda Civic      │  │Total │ │Final │ │Dedup │ │Active│           │
│ [████░░] EXTRACT │  │Saved │ │Frames│ │Frames│ │ Jobs │           │
│ 2m 14s           │  └──────┘ └──────┘ └──────┘ └──────┘           │
│                  │                                                   │
│ Toyota Camry     │  RECENT JOBS                                      │
│ [██░░░░] SCAN    │  ┌────────────────────────────────────────────┐  │
│ 0m 34s           │  │ Make  │Model │Videos│Saved│Final│Status    │  │
│                  │  ├───────┼──────┼──────┼─────┼─────┼──────────┤  │
│ Ford Mustang     │  │ Honda │Civic │  12  │1240 │ 312 │ ● DONE   │  │
│ [QUEUED]         │  │ Toyota│Camry │   8  │ 980 │ 248 │ ⟳ EXTRACT│  │
│                  │  │ Ford  │Mustg │   5  │  —  │  —  │ QUEUED   │  │
└──────────────────┴──────────────────────────────────────────────────┘
```

### New Job — Step 2 (Entry Review) Wireframe
```
┌─────────────────────────────────────────────────────────────────────┐
│  New Job  ①Upload → ②Configure → ③Launch                           │
│                                                                     │
│  5 entries loaded from "US_car_make_model_data.xlsx"  [Scan All ▶]  │
│  ┌──┬────────┬──────────┬──────────────────────┬───────┬──────────┐│
│  │✓ │ Make   │  Model   │ Channel URL           │ Found │  Limit   ││
│  ├──┼────────┼──────────┼──────────────────────┼───────┼──────────┤│
│  │☑ │ Honda  │  Civic   │ youtube.com/c/honda…  │  12   │ [All ▾]  ││
│  │☑ │ Toyota │  Camry   │ youtube.com/c/toyo…   │   8   │ [  6/8]  ││
│  │☑ │ Ford   │  Mustang │ youtube.com/c/ford…   │ scan… │   —      ││
│  │☐ │ BMW    │  3 Series│ youtube.com/c/bmw…    │   0 ⚠ │   —      ││
│  └──┴────────┴──────────┴──────────────────────┴───────┴──────────┘│
│                                                                     │
│  3 entries selected | 20 total videos            [←Back] [Launch→] │
└─────────────────────────────────────────────────────────────────────┘
```

### Job Detail Wireframe
```
┌─────────────────────────────────────────────────────────────────────┐
│  Jobs > Honda Civic                              [Cancel] [Dataset→]│
├─────────────────────────┬───────────────────────────────────────────┤
│  Make:  Honda           │ [SCAN ✓]→[FILTER ✓]→[EXTRACT ⟳]→[DEDUP]  │
│  Model: Civic           │                                           │
│  Videos: 6 of 12        │ ┌─ LIVE LOG ──────────────────────────── │
│  Stage:  EXTRACTING     │ │ [INFO] Stream FPS: 29.97               │
│                         │ │ [PROGRESS] Total:90 | Final:31 | Ign:59│
│  VIDEO PROGRESS         │ │ [INFO] Getting stream URL for: Honda…  │
│  ┌─────────────────────┐│ │ [PROGRESS] Total:120| Final:43|Ign:77  │
│  │2023 Honda Civic…  ⟳ ││ │ [WARN] Could not fetch metadata for…  │
│  │Saved:120 Final:43   ││ │ [PROGRESS] Total:150| Final:51|Ign:99  │
│  ├─────────────────────┤│ └────────────────────────────────────────│
│  │Honda Civic Review ✓ ││                                           │
│  │Saved:310 Final:98   ││                                           │
│  └─────────────────────┘│                                           │
└─────────────────────────┴───────────────────────────────────────────┘
```

---

## 10. Responsive Considerations

While primarily a desktop app, minimum supported width is **1280px**. Below this, a banner suggests widening the browser. No mobile support required.

---

## 11. Technical Frontend Notes

- **Framework:** React (with hooks) + TypeScript recommended
- **State management:** Zustand or Redux Toolkit for job state
- **Real-time updates:** WebSocket connection to backend for live log + progress
- **Charts:** Recharts or Victory for bar/pie charts
- **Image grid:** React Virtualized or TanStack Virtual for large frame sets
- **Tables:** TanStack Table for sortable/filterable job/frame tables
- **Icons:** Phosphor Icons (React)
- **Fonts:** Google Fonts — DM Mono + IBM Plex Sans
- **Build:** Vite

---

*End of UI Specification Document — v1.0*
