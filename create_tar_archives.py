import os
import subprocess

SOURCE_PARENT_DIR = r"D:\Vliet12Mpix"
DESTINATION_DIR = r"D:\Vliet12Mpix_Archives"

BATCH_SIZE = 200


def create_archives_in_batches():
    """
    Finds and archives a specific number of subdirectories that have not yet been archived.
    """
    print("--- Batch Archive Script Started ---")

    if not os.path.exists(DESTINATION_DIR):
        print(f"Destination directory not found. Creating it now: {DESTINATION_DIR}")
        os.makedirs(DESTINATION_DIR)

    try:
        # Get all potential source directories and sort them to ensure consistent order
        all_subdirectories = sorted([d for d in os.listdir(SOURCE_PARENT_DIR) if os.path.isdir(os.path.join(SOURCE_PARENT_DIR, d))])
    except FileNotFoundError:
        print(f"ERROR: The source directory '{SOURCE_PARENT_DIR}' was not found.")
        return

    # --- Logic to find the next batch of work ---
    directories_to_process = []
    print("Scanning for directories that need archiving...")
    for dir_name in all_subdirectories:
        archive_name = f"{dir_name}.tar"
        archive_full_path = os.path.join(DESTINATION_DIR, archive_name)
        
        # If the archive doesn't already exist, a candidate for this batch
        if not os.path.exists(archive_full_path):
            directories_to_process.append(dir_name)
        
        if len(directories_to_process) >= BATCH_SIZE:
            break
            
    if not directories_to_process:
        print("-" * 50)
        print("All directories appear to be archived. No new work to do.")
        print("-" * 50)
        return

    print("-" * 50)
    print(f"This run will process the next {len(directories_to_process)} directories.")
    print("-" * 50)

    # Loop through only the directories selected for this batch
    for dir_name in directories_to_process:
        print(f"Processing: {dir_name}")
        archive_name = f"{dir_name}.tar"
        archive_full_path = os.path.join(DESTINATION_DIR, archive_name)
        
        print(f"Creating archive: {archive_full_path}...")

        command = ["tar", "-cf", archive_full_path, "-C", SOURCE_PARENT_DIR, dir_name]
        
        process = subprocess.run(command, capture_output=True, text=True)

        if process.returncode == 0:
            print(f"SUCCESS: Finished creating '{archive_name}'.")
        else:
            print(f"ERROR creating archive for {dir_name}.\nDetails: {process.stderr}")
        print("-" * 50)

    print("Batch complete.")

if __name__ == "__main__":
    create_archives_in_batches()