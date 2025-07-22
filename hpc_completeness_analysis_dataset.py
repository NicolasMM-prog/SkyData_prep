"""
This script analyzes the video dataset for completeness by checking for missing video files
within existing hour directories.

This final, robust version uses best practices for logging and error handling
to ensure reliable, encapsulated, and safe execution on an HPC cluster.
"""
import os 
import csv
import argparse
import logging
from pathlib import Path

# -- Define the root input directory and output directory for reports --

VSC_SCRATCH_PATH_STR = os.environ.get('VSC_SCRATCH', './scratch')
VSC_SCRATCH_PATH = Path(VSC_SCRATCH_PATH_STR)

INPUT_DIR_PATH = VSC_SCRATCH_PATH / "input_videos"


# --- Data analysis: check for missing video files ---

def check_video_completeness(root_input: Path, output_dir: Path, log_file: Path):
    """
    Checks for missing one-minute video files in each existing date/hour directory.
    Uses an encapsulated logger and a try/finally block for guaranteed cleanup.
    """
    # Create a logger specific to this module to avoid modifying the global state.
    logger = logging.getLogger(__name__)
    logger.setLevel(logging.INFO) # Ensure the logger captures INFO level messages.

    # Create a file handler and add it to our specific logger.
    # This will be cleaned up properly in the 'finally' block.
    file_handler = logging.FileHandler(log_file)
    file_handler.setFormatter(logging.Formatter('%(asctime)s - %(levelname)s - %(message)s'))
    logger.addHandler(file_handler)
    
    try:
        missing_records = []

        if not root_input.is_dir():
            logger.error(f"Input directory not found: {root_input}")
            return

        for date_dir in sorted(root_input.iterdir()):
            try:
                if not date_dir.is_dir() or not date_dir.name.isdigit() or len(date_dir.name) != 8:
                    continue

                for hour_path in date_dir.iterdir():
                    if not (hour_path.is_dir() and hour_path.name.isdigit() and len(hour_path.name) == 2):
                        continue
                    
                    hour = hour_path.name
                    existing_minutes = {f.name for f in hour_path.glob("*.mp4")}
                    expected_minutes_set = {f"{m:02d}.mp4" for m in range(60)}
                    missing_minutes = sorted(list(expected_minutes_set - existing_minutes))

                    if missing_minutes:
                        logger.warning(f"Missing Minutes in {date_dir.name}/{hour}: {len(missing_minutes)} files")
                        for minute_filename in missing_minutes:
                            base_name = f"{date_dir.name}_{hour}_{minute_filename.removesuffix('.mp4').zfill(2)}"
                            missing_records.append({
                                "unique_id": base_name, 
                                "date": date_dir.name, 
                                "hour": hour, 
                                "minute": minute_filename.removesuffix('.mp4'), 
                                "type": "missing_minute"
                            })
            except OSError as e:
                logger.error(f"Could not process directory {date_dir.name}. Skipping. Error: {e}")
                continue
        
        if missing_records:
            output_csv = output_dir / "missing_minutes_report.csv"
            logger.info(f"Found {len(missing_records)} total missing minutes. Writing report to {output_csv}")
            with output_csv.open("w", newline="") as csvfile:
                fieldnames = ["unique_id", "date", "hour", "minute", "type"]
                writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
                writer.writeheader()
                writer.writerows(missing_records)
        else:
            logger.info("No missing minutes found in any existing hour directories.")

        logger.info("Video completeness check finished successfully.")

    finally:
        # This block is guaranteed to run, ensuring cleanup.
        logger.removeHandler(file_handler)
        file_handler.close()

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Finds missing minute-videos in an existing directory structure.")
    parser.add_argument("--input_dir", type=Path, default=INPUT_DIR_PATH , required=True, help="Path to the root of the video dataset.")
    parser.add_argument("--output_dir", type=Path, default=INPUT_DIR_PATH ,required=True, help="Path to the directory to save reports and logs.")
    args = parser.parse_args()

    args.output_dir.mkdir(parents=True, exist_ok=True)
    log_file_path = args.output_dir / "data_completeness_analysis.log"
    
    # Basic console logging for the main execution block
    logging.basicConfig(level=logging.INFO, format='%(message)s')
    
    logging.info(f"Starting video completeness check. Detailed log will be saved to {log_file_path}")
    check_video_completeness(args.input_dir, args.output_dir, log_file_path)
    logging.info("Analysis complete.")