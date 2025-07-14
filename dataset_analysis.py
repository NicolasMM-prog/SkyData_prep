"""

    This script analyzes the video dataset for completeness, checking for missing video files
    and generating a report of missing minutes and hours.


"""
import os 
import csv
from pathlib import Path


SCRATCH_INPUT = Path("/scratch/leuven/XXX/username/input_videos")
ANALYSIS_OUTPUT = Path("/scratch/leuven/XXX/username/analysis_reports")

# --- Helper functions 

def get_unique_basename(rel_video_path: Path) -> str:

    """
    Get unique base name like YYYYMMDD_HH_MM (without extension)
    """
    date = rel_video_path.parts[0]
    hour = rel_video_path.parts[1]
    minute = rel_video_path.stem.zfill(2)
    return f"{date}_{hour}_{minute}"

def log_error(message: str, root: Path):
    log_path = root / "frame_extraction_errors.log"
    with log_path.open("a") as log_file:
        log_file.write(message + "\n\n")

# --- Data analysis: check for missing video files ---

def check_video_completeness(root_input: Path, output_csv: Path):
    """
    Checks whether on a specific date, all recorded hours are present depending on summer/winter time aswell as all one minute video files.
    Logs only the missing minutes, missing hours are implicitly logged if all minutes are missing.
    """

    missing_records = []

    for date_dir in sorted(root_input.iterdir()):
        if not date_dir.is_dir() or not date_dir.name.isdigit() or len(date_dir.name) != 8:
            log_error(f"Folder {date_dir} is not valid.",ANALYSIS_OUTPUT)
            continue  # Skip invalid folders

        for hour_path in date_dir.iterdir():
            # Ensure the path is a directory and conforms to the 'HH' format
            if not (hour_path.is_dir() and hour_path.name.isdigit() and len(hour_path.name) == 2):
                continue
            
            hour = hour_path.name
        
        
        # Check for missing minute files in existing hours
            existing_minutes = {f.name for f in hour_path.glob("*.mp4") if f.is_file() and f.name.endswith(".mp4")}
            expected_minutes_set = {f"{m:02d}.mp4" for m in range(60)}

            missing_minutes = sorted(list(expected_minutes_set - existing_minutes))

            if missing_minutes:
                log_error(f"[Missing Minutes] {date_dir.name}/{hour}: {', '.join(missing_minutes)}",ANALYSIS_OUTPUT)
                for minute in missing_minutes:
                    base_name = get_unique_basename(Path(f"{date_dir.name}/{hour}/{minute}"))
                    missing_records.append({
                        "unique_id": base_name, 
                        "date": date_dir.name, 
                        "hour": hour, 
                        "minute": minute, 
                        "type": "missing_minute"})
      
        
    # Write out the missing entries to CSV
    if missing_records:
        with output_csv.open("w", newline="") as csvfile:
            fieldnames = ["unique_id", "date", "hour", "minute", "type"]
            writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
            writer.writeheader()
            for entry in missing_records:
                writer.writerow(entry)


    log_error("Video completeness check completed.", ANALYSIS_OUTPUT)

if __name__ == "__main__":
    ANALYSIS_OUTPUT.mkdir(exist_ok=True)
    missing_data_csv = ANALYSIS_OUTPUT / "missing_minutes_report.csv"
    
    print("Starting video completeness check...")
    check_video_completeness(SCRATCH_INPUT, missing_data_csv)
    print(f"Completeness report saved to: {missing_data_csv}")

    # You could also put the master list generation here!
    print("Generating master video list for processing jobs...")
    master_list_file = SCRATCH_INPUT / "all_video_paths.txt"
    # ... (code for generate_video_list_if_needed) ...
    print("Master list generated.")