import os
import csv
import re
from pathlib import Path
import argparse

# --- Configuration using HPC Environment Variables ---
VSC_SCRATCH_PATH_STR = os.environ.get('VSC_SCRATCH', './scratch')
VSC_SCRATCH_PATH = Path(VSC_SCRATCH_PATH_STR)

# --- Define the paths to the pipeline artifacts ---
SCRATCH_INPUT = VSC_SCRATCH_PATH / "input_videos"
SCRATCH_OUTPUT = VSC_SCRATCH_PATH / "output_frames"

MASTER_LIST_FILE = SCRATCH_INPUT / "all_video_paths.txt"
SUCCESSFUL_IMAGES_DIR = SCRATCH_OUTPUT / "images"
GREYSCALE_REPORT_FILE = SCRATCH_OUTPUT / "master_greyscale_report.csv"
ERROR_LOG_FILE = SCRATCH_OUTPUT / "master_error_log.txt"
FINAL_REPORT_FILE = SCRATCH_OUTPUT / "unaccounted_missing_frames.csv"

def get_unique_id_from_path(path_str: str) -> str:
    """Helper function to create a YYYYMMDD_HH_MM ID from a path string."""
    try:
        p = Path(path_str)
        date = p.parts[-3]
        hour = p.parts[-2]
        minute = p.stem
        return f"{date}_{hour}_{minute}"
    except IndexError:
        return "" # Return empty string for malformed paths

def load_ground_truth_ids(master_list_file: Path) -> set:
    """Reads the master list and returns a set of all expected unique IDs."""
    if not master_list_file.exists():
        print(f"Error: Master list file not found at {master_list_file}")
        return set()
    
    with open(master_list_file, 'r') as f:
        # Create unique ID from the stem of the path (e.g., '20170302_05_00')
        ids = {Path(line.strip()).stem for line in f}
    print(f"Found {len(ids)} total videos in the master list (Ground Truth).")
    return ids

def load_successful_ids(images_dir: Path) -> set:
    """Scans the output directory and returns a set of successfully created frame IDs."""
    if not images_dir.exists():
        print(f"Warning: Final images directory not found at {images_dir}")
        return set()
        
    ids = {p.stem for p in images_dir.rglob("*.jpg")}
    print(f"Found {len(ids)} successfully processed frames.")
    return ids

def load_failed_ids(greyscale_report: Path, error_log: Path) -> set:
    """Reads greyscale and error logs to return a set of legitimately failed IDs."""
    failed_ids = set()
    
    # 1. Load IDs from the greyscale report
    if greyscale_report.exists():
        with open(greyscale_report, 'r') as f:
            reader = csv.DictReader(f)
            for row in reader:
                if 'unique_id' in row:
                    failed_ids.add(row['unique_id'])
    
    print(f"Found {len(failed_ids)} greyscale videos to exclude.")
    
    # 2. Load IDs from the master error log
    if not error_log.exists():
        return failed_ids
        
    # This regex is designed to find relative paths like '20170302/05/00.mp4' in log lines
    path_pattern = re.compile(r'\b(\d{8}/\d{2}/[\w.-]+\.mp4)\b')
    initial_failed_count = len(failed_ids)

    with open(error_log, 'r') as f:
        for line in f:
            match = path_pattern.search(line)
            if match:
                # Convert the found path to a standard unique ID
                unique_id = Path(match.group(1)).stem
                failed_ids.add(unique_id)

    newly_found_errors = len(failed_ids) - initial_failed_count
    print(f"Found {newly_found_errors} additional failed videos in the error log.")
    
    return failed_ids

def main():
    """Main function to run the reconciliation process."""
    print("--- Starting Pipeline Sanity Check ---")
    
    # Step 1-3: Load all ID sets
    ground_truth_set = load_ground_truth_ids(MASTER_LIST_FILE)
    success_set = load_successful_ids(SUCCESSFUL_IMAGES_DIR)
    failure_set = load_failed_ids(GREYSCALE_REPORT_FILE, ERROR_LOG_FILE)
    
    if not ground_truth_set:
        print("Could not perform check because the ground truth master list is missing.")
        return

    # Step 4: Reconcile the sets
    print("\n--- Reconciling Datasets ---")
    accounted_for_set = success_set.union(failure_set)
    unaccounted_for_set = ground_truth_set.difference(accounted_for_set)

    # Step 5: Report the findings
    print("\n--- Final Report ---")
    print(f"  Total Videos in Master List: {len(ground_truth_set)}")
    print(f"  Successfully Processed Frames: {len(success_set)}")
    print(f"  Intentionally Skipped (Greyscale/Errors): {len(failure_set)}")
    print("-" * 20)
    print(f"  Unaccounted-For Videos: {len(unaccounted_for_set)}")
    print("-" * 20)
    
    if not unaccounted_for_set:
        print("\n✅ SUCCESS: All videos in the master list have been accounted for!")
    else:
        print(f"\n❌ WARNING: {len(unaccounted_for_set)} videos are missing and were not logged as failures.")
        print(f"Writing list of missing IDs to: {FINAL_REPORT_FILE}")
        with open(FINAL_REPORT_FILE, 'w', newline='') as f:
            writer = csv.writer(f)
            writer.writerow(['unaccounted_unique_id'])
            # Sort the output for easier analysis
            for unique_id in sorted(list(unaccounted_for_set)):
                writer.writerow([unique_id])

if __name__ == "__main__":
    main()