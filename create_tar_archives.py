import os
import subprocess
import logging
from datetime import datetime

SOURCE_PARENT_DIR = r"D:\Vliet12Mpix"
DESTINATION_DIR = r"D:\Vliet12Mpix_Archives"
BATCH_SIZE = 10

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
    with detailed logging for unattended execution.
    """
    logging.info("--- Batch Archive Script Started ---")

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
    for dir_name in all_subdirectories:
        archive_name = f"{dir_name}.tar"
        archive_full_path = os.path.join(DESTINATION_DIR, archive_name)
        
        if not os.path.exists(archive_full_path):
            directories_to_process.append(dir_name)
        
        if len(directories_to_process) >= BATCH_SIZE:
            break

    if not directories_to_process:
        logging.info("=" * 50)
        logging.info("All directories appear to be archived. No new work to do.")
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