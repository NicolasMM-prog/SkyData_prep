# Fisheye Sky Camera Ingestion & Cloudiness Inference Pipeline

## 1. Executive Summary & Domain Context

This repository contains an end-to-end meteorological computer vision pipeline designed to process high-resolution all-sky fisheye camera video feeds, extract standardized daytime frames, evaluate cloud cover using Vision-Language Models (VLMs) served via `vLLM`, and persist the structured results in an embedded columnar analytical store (`DuckDB`).

### Domain & Origin
* **Primary Sensor:** Upward-facing 12-Megapixel fisheye all-sky camera (native sensor resolution: $2944 \times 2944$ pixels), installed at an outdoor monitoring station (referenced in legacy paths as *Vliet*—typically associated with Belgian solar/meteorological research via KU Leuven / EnergyVille).
* **Source Data Characteristics:** Continuous 1-minute `.mp4` video recordings arranged hierarchically by capture date and hour: `YYYYMMDD/HH/MM.mp4`.
* **Target Objective:** Quantify the **Cloudiness Index** as an integer score between $0$ (completely clear sky) and $100$ (complete overcast), accounting for the circular optical distortion of fisheye lenses where the horizon sits at the circumference and the zenith is at the optical center.
* **Execution Targets:** Designed for dual environments:
  * **HPC Cluster Execution:** Tier-1/Tier-2 High-Performance Computing clusters (VSC - Flemish Supercomputer Center / Slurm / Lustre shared filesystems with node-local NVMe SSD scratch spaces).
  * **Local Workstation Prototyping:** Windows-based development rigs used for verification, sample benchmarking, and visualization.

---

## 2. End-to-End System Architecture

The overall pipeline consists of five decoupled phases:

```
[Raw Camera Video Stream]
         │
         ▼
┌─────────────────────────────────┐
│ 1. Data Integrity & Ingestion   │  <-- hpc_data_completeness_analysis.py
│    - Scan YYYYMMDD/HH/MM.mp4    │  <-- local_hour_switch_finder.py
│    - Detect missing minute logs │
└────────────────┬────────────────┘
                 │
                 ▼
┌─────────────────────────────────┐
│ 2. High-Throughput Extraction   │  <-- hpc_frame_extractor.py
│    - Two-tier SSD staging       │      (Fallback: local_frame_extractor.py)
│    - OpenCV parallel extract    │
│    - Greyscale/artifact filter  │
│    - Output: YYYYMMDD_HH_MM.jpg │
└────────────────┬────────────────┘
                 │
                 ▼
┌─────────────────────────────────┐
│ 3. Pipeline Reconciliation      │  <-- hpc_pipeline_check.py
│    - Video vs Image vs Skips    │
│    - Audit corrupt 0-byte files │
└────────────────┬────────────────┘
                 │
                 ▼
┌─────────────────────────────────┐
│ 4. Distributed VLM Inference    │  <-- hpc_run_inference.py
│    - vLLM Server (Qwen2-VL)     │
│    - Async Base64 HTTP payload  │
│    - Regex index extraction     │
│    - Upsert into DuckDB         │
└────────────────┬────────────────┘
                 │
                 ▼
┌─────────────────────────────────┐
│ 5. Analytics & Quality Control  │  <-- local_analyze_timeseries.py
│    - Timeseries & 15-min avg    │  <-- local_failure_analysis.py
│    - Rejection (N/A) diagnostics│
└─────────────────────────────────┘
```

---

## 3. Engineering Decisions: 

To understand why this codebase is structured this way, an explanation is necessary about the HPC storage and vision model bottlenecks it was designed to overcome:

### A. Lustre Metadata Bottleneck (Two-Tier SSD Staging)
* **The Problem:** The raw video dataset contains millions of individual 1-minute `.mp4` video files. Shared cluster parallel filesystems (like Lustre at `$VSC_SCRATCH`) handle large contiguous block streaming well, but perform poorly under concurrent small-file metadata access (millions of `open()`, `stat()`, and `close()` operations across distributed compute nodes).
* **The Solution (`hpc_frame_extractor.py`):** Nodes never process directly from Lustre. Instead:
  1. A master text manifest is partitioned into deterministic chunks.
  2. Each node executes a single bulk `rsync` pass using null-terminated paths (`--from0`) to stage its entire batch onto node-local high-speed NVMe scratch storage (`$TMPDIR`).
  3. Processing runs strictly on local SSD using `multiprocessing.Pool` without touching the cluster network.
  4. Extracted JPEG files and structured logs are synchronized back to Lustre in bulk.
  5. **Post-Upload Verification:** Local files are only deleted if the count of images on Lustre matches the expected worker count.

### B. Analytical Store: DuckDB Over SQLite or PostgreSQL
* **Why DuckDB?** The inference pipeline writes tabular results (`unique_id`, `cloudiness_index`, `image_path`). DuckDB was selected because:
  * It is an in-process, zero-dependency embedded database (no external database server required across ephemeral HPC nodes).
  * Columnar execution allows instant aggregation and vector querying for downstream pandas analytics.
  * It supports atomic transactions and `ON CONFLICT (unique_id) DO UPDATE` (upsert behavior) for idempotent execution.

### C. Inference Architecture: Decoupled vLLM Server + Async HTTP Client
* Rather than loading multi-gigabyte PyTorch weights into each Python worker process (which causes excessive GPU memory overhead and slow model restarts), the project runs a dedicated **`vLLM` OpenAI-compatible inference server** on a dedicated GPU node.
* Inference is driven over HTTP using `aiohttp` and `asyncio.Semaphore(16)` to saturate continuous batching without exceeding server token capacity or memory limits.

---

## 4. Script-by-Script Technical Breakdown

### 4.1. Data Ingestion & Completeness Auditing

#### `local_hour_switch_finder.py`
* **What:** Scans top-level daily folders to identify Daylight Saving Time (DST) transitions based on the operating hours of the camera system.
* **Why:** In winter, the camera begins recording at 07:00; in summer, it starts at 05:00. To prevent automated pipeline integrity checks from flagging early morning hours as "missing data," this script identifies the exact transition dates where daylight operational limits changed.
* **Key Mechanism:** Traverses `YYYYMMDD/HH`, records the minimum `HH` per day, and detects where `min_hour` switches between `05` and `07`.

#### `hpc_data_completeness_analysis.py`
* **What:** Audits the raw video directory structure to verify whether every single minute file (`00.mp4` through `59.mp4`) exists for every recorded hour.
* **How:**
  * Traverses `$VSC_SCRATCH/input_videos/YYYYMMDD/HH/`.
  * Computes the set difference: `expected_minutes {00..59} - existing_minutes`.
  * Generates/appends to `missing_minutes_report.csv` using the composite identifier: `YYYYMMDD_HH_MM`.
* **Engineering Highlights:**
  * Uses encapsulated logging handlers with safe removal in a `try...finally` block to prevent resource leaks during large directory walks.
  * Checks existing CSV rows to prevent duplicate log entries when restarted.

---

### 4.2. Video Processing & Frame Extraction

#### `hpc_frame_extractor.py` (HPC Production Workhorse)
* **What:** Distributed video processing engine designed to run as a Slurm Array Job across multi-core cluster nodes.
* **How:**
  1. **Manifest Mode (`--generate-list`):** Recursively traverses `$SCRATCH_INPUT` once and writes a master manifest `all_video_paths.txt` sorted alphabetically.
  2. **Worker Chunking:** Calculates exact slice offsets (`start_idx:end_idx`) based on `--chunk-id` and `--total-chunks`.
  3. **Local Staging:** Calls `rsync -a --files-from=... --from0` to pull the chunk into `$TMPDIR`.
  4. **Parallel Processing:** Uses `multiprocessing.Pool(cpu_count)` executing `process_video_local`:
     * Checks video frame count ($\ge 3$ frames required).
     * Extracts frame (either `random` within $[0, 59]$ or a specific index like `0`).
     * **Quality Check:** Detects night/sensor failure via `is_greyscale(frame)` (verifies whether $R == G == B$ across all pixels).
     * Resizes non-standard frames to target $2944 \times 2944$ using high-fidelity `cv2.INTER_LANCZOS4`.
     * Saves as JPEG with 95% quality: `YYYYMMDD_HH_MM.jpg`.
  5. **Sync Back & Verification:** Copies images and chunk-level logs (`greyscale_records.csv`, `error_log.txt`) back to Lustre. Validates image count before clearing the SSD.

#### `local_frame_extractor.py` (Prototyping & Benchmarking)
* **What:** A single-machine version of the extraction logic.
* **Differences from HPC Version:**
  * Operates directly on the filesystem (no SSD staging).
  * Implements empty folder cleanup (`remove_empty_folders`).
  * Employs `.done` marker files to track completed tasks.
  * Contains a benchmarking harness (`estimate_total_time`) that runs a 10-video sample, measures processing speed, and projects total compute hours for both sequential and multi-core execution.

---

### 4.3. Pipeline Validation & Integrity Reconciliation

#### `hpc_pipeline_check.py`
* **What:** Reconciliation script that audits data completeness across the entire dataset.
* **Why:** In large-scale batch processing, files can fail silently due to storage full events, node crashes, corrupt files, or OpenCV decoder failures. This script proves mathematically where every file went.
* **Reconciliation Logic:**
  $$\text{Total Missing} = \text{Input Videos} \setminus \text{Generated Images}$$
  $$\text{Truly Missing} = \text{Total Missing} \setminus (\text{Greyscale Skips} \cup \text{Logged Errors})$$
* **Output:** Generates `missing_files_report.txt` breaking down:
  * Successful matches (with percentage).
  * Valid skips (greyscale frames skipped by design).
  * Handled errors (I/O, corrupt files, unreadable containers).
  * **Truly Missing (Unexplained):** Items requiring manual investigation.
  * **Corrupt Images:** Identifies zero-byte `.jpg` files generated during sudden I/O crashes.
  * **Orphan Images:** Output images that have no corresponding source video.

---

### 4.4. Deep Learning Inference Pipeline

#### `hpc_run_inference.py`
* **What:** Distributed, asynchronous client sending images to a running `vLLM` server and persisting results to `DuckDB`.
* **Execution Mechanics:**
  1. Connects to the local `DuckDB` database file (`<MODEL_NAME>_cloudiness_results.duckdb`).
  2. Queries `processed_ids` to skip already completed images (safe resume).
  3. Limits concurrency using `asyncio.Semaphore(16)`.
  4. Encodes each JPEG to a base64 UTF-8 string.
  5. Builds an OpenAI-compatible JSON payload with strict prompt engineering:
     * Model name (e.g., `Qwen/Qwen2-VL-7B-Instruct`).
     * `temperature: 0.0` (greedy deterministic decoding).
     * `max_tokens: 25`.
     * Explicit zero-shot format constraints (`"FILENAME": VALUE` or `"FILENAME": "N/A"`).
  6. Sends async POST requests via `aiohttp` with exponential backoff retry logic ($2^{\text{attempt}}$ seconds).
  7. Regex extracts the numeric index: `\b(\d{1,2}|100)(?:\.\d+)?\b`.
  8. Executes upsert query into DuckDB:
     ```sql
     INSERT INTO cloudiness_results (unique_id, cloudiness_index, image_path)
     VALUES (?, ?, ?)
     ON CONFLICT(unique_id) DO UPDATE SET
         cloudiness_index = excluded.cloudiness_index,
         image_path = excluded.image_path;
     ```

---

### 4.5. Analysis, Diagnostics, and Quality Control

#### `local_failure_analysis.py`
* **What:** Diagnostic query utility for analyzing inference dropouts.
* **Why:** Identifies records where the VLM returned `"N/A"` or where the regex parser failed to extract a number (stored as `NULL` in the database).
* **How:** Queries `SELECT image_path FROM cloudiness_results WHERE cloudiness_index IS NULL;` and prints paths formatted for immediate copy-pasting into `scp` download commands for inspection.

#### `local_analyze_timeseries.py`
* **What:** Downstream analytical script that reads from DuckDB, formats chronological time-series data, and generates research-grade plots.
* **Outputs Generated (under `output_dir/plots/`):**
  1. `cloudiness_timeseries_simple.png`: High-resolution raw time-series scatter/line plot.
  2. `cloudiness_timeseries_with_average.png`: Dual-layer plot overlaying individual data points (light blue) with a 15-minute resampled rolling average (orange-red).
  3. `cloudiness_histogram.png`: 25-bin frequency histogram showing the distribution of predicted cloud cover.

---

## 5. Data Schemas & Core Data Contracts

### 5.1. File System Layouts

#### Raw Video Input Layout
```
input_videos/
└── <YYYYMMDD>/            # Date directory (e.g., 20210615)
    └── <HH>/              # Hour directory (e.g., 08)
        ├── 00.mp4         # 1-minute video file
        ├── 01.mp4
        └── ... (up to 59.mp4)
```

#### Extracted Image Output Layout
```
output_frames_random/
├── tmp_chunk_000/
│   ├── images/
│   │   └── <YYYYMMDD>/
│   │       └── <HH>/
│   │           └── <YYYYMMDD>_<HH>_<MM>.jpg
│   ├── greyscale_records.csv
│   └── error_log.txt
└── tmp_chunk_001/ ...
```

### 5.2. DuckDB Schema (`cloudiness_results`)
```sql
CREATE TABLE IF NOT EXISTS cloudiness_results (
    unique_id VARCHAR PRIMARY KEY,     -- Format: 'YYYYMMDD_HH_MM'
    cloudiness_index FLOAT,            -- Integer [0.0 - 100.0] or NULL (if N/A)
    image_path VARCHAR                 -- Absolute filesystem path to source JPEG
);
```

### 5.3. Inter-Process CSV Contracts

#### `missing_minutes_report.csv`
| Column | Type | Example | Description |
| :--- | :--- | :--- | :--- |
| `unique_id` | string | `20210615_08_04` | Standard composite key |
| `date` | string | `20210615` | Capture date |
| `hour` | string | `08` | Capture hour |
| `minute` | string | `04` | Missing minute index |
| `type` | string | `missing_minute` | Failure classification |

#### `greyscale_records.csv`
| Column | Type | Example | Description |
| :--- | :--- | :--- | :--- |
| `base_name` | string | `20210615_05_12` | Unique identifier of skipped video |
| `date` | string | `20210615` | Capture date |
| `hour` | string | `05` | Capture hour |
| `minute` | string | `12` | Minute |

---

## 6. HPC Operations & Runbook (VSC / Slurm)

### Step 1: Pre-Flight Integrity Check & Manifest Generation
Before launching batch jobs, create the master file manifest from a login or compute node:

```bash
# Set your scratch path
export VSC_SCRATCH="/lustre1/scratch/376/vsc37618"

# Generate master list of videos
python hpc_frame_extractor.py --generate-list

# (Optional) Verify completeness of incoming video files
python hpc_data_completeness_analysis.py \
    --input_dir $VSC_SCRATCH/input_videos \
    --output_dir $VSC_SCRATCH/reports
```

### Step 2: Distributed Frame Extraction (Slurm Array)
Submit extraction across 40 parallel tasks using Slurm:

```bash
#!/bin/bash
#SBATCH --job-name=extract_frames
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=16
#SBATCH --time=04:00:00
#SBATCH --array=0-39
#SBATCH --output=logs/extract_%A_%a.out

module load Python/3.11-GCCcore
module load OpenCV

python hpc_frame_extractor.py \
    --chunk-id=${SLURM_ARRAY_TASK_ID} \
    --total-chunks=40 \
    --frame_extraction_mode=random
```

### Step 3: Run Pipeline Audit
Verify that all videos were converted without unrecorded data loss:

```bash
python hpc_pipeline_check.py
```
*Inspect `missing_files_report.txt`. Ensure that `TRULY MISSING` equals 0.*

### Step 4: Host vLLM Inference Server
On an allocated GPU node (e.g., $1\times$ A100 or H100 GPU):

```bash
# Launch vLLM OpenAI API daemon
python -m vllm.entrypoints.openai.api_server \
    --model Qwen/Qwen2-VL-7B-Instruct \
    --port 8000 \
    --trust-remote-code \
    --max-model-len 4096
```

### Step 5: Run Inference Client
Execute the client pointing to the compute node hosting vLLM:

```bash
python hpc_run_inference.py \
    --vllm_host "node142.cluster.local" \
    --vllm_port 8000 \
    --llm_model "Qwen/Qwen2-VL-7B-Instruct" \
    --image_dir "$VSC_SCRATCH/output_frames_random" \
    --output_dir "$VSC_SCRATCH/results" \
    --worker_id 0 \
    --total_workers 1
```

### Step 6: Post-Inference Failure Audit & Analysis
```bash
# Check for null predictions
python local_failure_analysis.py

# Generate time series graphs and histograms
python local_analyze_timeseries.py
```
<!--
---

## 7. Known Traps, Technical Debt & Senior Recommendations

Reviewing this legacy code reveals several critical architectural quirks, bugs, and concurrency risks you must know before modifying this code:

### ⚠️ Issue 1: `asyncio.run` Inside Active Event Loop (`hpc_run_inference.py`)
* **Location:** Function `image_to_base64()`, lines 69–71.
* **The Bug:**
  ```python
  except Exception as e:
      asyncio.run(log_error(error_log_path, f"Failed to read image {image_path}: {e}"))
  ```
  `image_to_base64` is called inside `process_image_vllm`, which is already executing inside an active `asyncio` event loop. Calling `asyncio.run()` inside an active event loop raises a fatal `RuntimeError: This event loop is already running`.
* **Fix:** Change `image_to_base64` to `async def` and `await log_error(...)`, or make `log_error` a standard synchronous file-write operation.

### ⚠️ Issue 2: Unused Slurm Arguments in Inference Client (`hpc_run_inference.py`)
* **Location:** `main()`, lines 183–184.
* **The Bug:** `argparse` defines `--worker_id` and `--total_workers`, but **these variables are never used** to partition `image_paths_to_process`. If multiple Slurm array workers run this script concurrently, they will all process the same images and fight over write locks on the single DuckDB file.
* **Fix:** Implement deterministic chunk slicing in `hpc_run_inference.py`:
  ```python
  chunk_size = (len(image_paths_to_process) + args.total_workers - 1) // args.total_workers
  worker_images = image_paths_to_process[args.worker_id * chunk_size : (args.worker_id + 1) * chunk_size]
  ```

### ⚠️ Issue 3: DuckDB File Concurrency Lock Contention
* In `hpc_run_inference.py`, each concurrent async task opens and closes a DuckDB connection:
  ```python
  with duckdb.connect(database=str(db_path), read_only=False) as conn:
  ```
  DuckDB places an exclusive file lock on write connections. Opening and closing connections inside 16 concurrent asynchronous tasks causes transaction collisions and `IO Error: Could not set lock on file`.
* **Fix:** Maintain a dedicated single database connection thread or use a producer-consumer `asyncio.Queue` where one worker batches inserts into DuckDB.

### ⚠️ Issue 4: Hardcoded Windows System Paths
* Multiple files (`local_frame_extractor.py`, `local_hour_switch_finder.py`, `local_analyze_timeseries.py`) have hardcoded Windows paths (e.g., `C:\Universiteit\Burgie...` or `D:\Vliet12Mpix`).
* **Fix:** Unify all paths under `pathlib.Path` driven by environment variables (`VSC_SCRATCH`, `DATA_ROOT`, `RESULTS_DIR`) with fallback defaults.

### ⚠️ Issue 5: OpenCV Multiprocessing Thread Deadlock Risk
* In `hpc_frame_extractor.py`, `cv2.setNumThreads(0)` is correctly set inside `process_video_local()`. **Keep this.** If OpenCV's internal OpenMP/pthreads thread pool is initialized prior to Python's `multiprocessing.Pool()`, child processes will deadlock when calling `cv2.VideoCapture()`. Never remove `cv2.setNumThreads(0)`.


-->
