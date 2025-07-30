import os
import subprocess
import logging
from datetime import datetime

# --- Configuration ---
SOURCE_PARENT_DIR = r"D:\Vliet12Mpix"
DESTINATION_DIR = r"C:\Users\r0854664\Documents\Vliet12Mpix_Archives"
BATCH_SIZE = 25

# --- WORKLOAD CONTROL ---
# Set the starting date for this machine. The script will ignore any folders before this date.
# Format MUST be "YYYYMMDD" as a string.
# Set to None to start from the very beginning.
# Example for Computer A: START_DATE = "20170301"
# Example for Computer B: START_DATE = "20170615"
START_DATE = "20170626" 

# --- Pre-flight Check: Ensure Source Directory Exists ---
if not os.path.exists(SOURCE_PARENT_DIR):
    print(f"Source directory '{SOURCE_PARENT_DIR}' not found. Creating it now.")
    os.makedirs(SOURCE_PARENT_DIR)

# --- Logging Setup ---
log_filename = os.path.join(SOURCE_PARENT_DIR, f"archive_log_{datetime.now().strftime('%Y-%m-%d')}.log")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler(log_filename),
        logging.StreamHandler()
    ]
)

# --- Script Start ---

def create_archives_in_batches():
    """
    Finds and archives a specific number of subdirectories that have not yet been archived,
    respecting a defined START_DATE to partition workload across machines.
    """
    logging.info("--- Batch Archive Script Started ---")
    if START_DATE:
        logging.info(f"CONFIG: This machine will only process directories on or after START_DATE: {START_DATE}")
    else:
        logging.info("CONFIG: No START_DATE set. Will scan from the beginning.")


    if not os.path.exists(DESTINATION_DIR):
        logging.info(f"Destination directory not found. Creating it now: {DESTINATION_DIR}")
        os.makedirs(DESTINATION_DIR)

    try:
        all_subdirectories = sorted([d for d in os.listdir(SOURCE_PARENT_DIR) if os.path.isdir(os.path.join(SOURCE_PARENT_DIR, d))])
    except FileNotFoundError:
        logging.error(f"FATAL: The source directory '{SOURCE_PARENT_DIR}' was not found. Please check the path.")
        return

    directories_to_process = []
    logging.info(f"Scanning for directories in '{SOURCE_PARENT_DIR}' that need archiving...")
    
    # This loop now contains the logic to respect the START_DATE
    for dir_name in all_subdirectories:
        archive_name = f"{dir_name}.tar"
        archive_full_path = os.path.join(DESTINATION_DIR, archive_name)
        
        # This is the new, combined condition check:
        # 1. The start date is not set, OR the directory is on/after the start date.
        # AND
        # 2. The archive file for this directory does not already exist.
        if (not START_DATE or dir_name >= START_DATE) and not os.path.exists(archive_full_path):
            # This directory is a valid candidate for our batch.
            directories_to_process.append(dir_name)
        
        # Exit the loop once the batch is filled.
        if len(directories_to_process) >= BATCH_SIZE:
            break

    if not directories_to_process:
        logging.info("=" * 50)
        logging.info("No new directories found to process for the configured start date. Work may be complete.")
        logging.info("=" * 50)
        return

    logging.info("-" * 50)
    logging.info(f"This run will process the next {len(directories_to_process)} directories.")
    logging.info("-" * 50)

    for dir_name in directories_to_process:
        logging.info(f"Processing directory: {dir_name}")
        archive_name = f"{dir_name}.tar"
        archive_full_path = os.path.join(DESTINATION_DIR, archive_name)
        
        logging.info(f"Creating archive: {archive_full_path}...")

        command = ["tar", "-cf", archive_full_path, "-C", SOURCE_PARENT_DIR, dir_name]
        
        process = subprocess.run(command, capture_output=True, text=True, encoding='utf-8', errors='ignore')

        if process.returncode == 0:
            logging.info(f"SUCCESS: Finished creating '{archive_name}'.")
        else:
            logging.error(f"ERROR creating archive for {dir_name}.")
            if process.stderr:
                logging.error(f"Tar tool reported an error: {process.stderr.strip()}")
        logging.info("-" * 50)

    logging.info("Batch complete. The script will now exit.")

if __name__ == "__main__":
    create_archives_in_batches()