import os
import cv2
import random
from tqdm import tqdm
from pathlib import Path
from multiprocessing import Pool, cpu_count
from collections import Counter

ROOT_INPUT = Path(r"C:\Universiteit\Burgie 2024 - 2025\Work\LLM work\Data\testdata")     
ROOT_OUTPUT = Path(r"C:\Universiteit\Burgie 2024 - 2025\Work\LLM work\Data\test_output")       
FRAME_SIZE = (896, 896)                            
VALID_VIDEO_EXTENSIONS = (".mp4",)  # Note the comma for a single-element tuple
NUM_WORKERS = max(cpu_count() - 1, 1)


 #### SANITY CHECKS AND ERROR LOGGING #####

def log_error(message: str):
    with open("Image_processing_errors.log","a") as log_file:
        log_file.write(message + "\n")

def is_valid_video(total_frames) -> bool:
    return total_frames > 0 and total_frames != float("inf")

def is_valid_frame(frame) -> bool:
    return frame is not None and frame.size > 0

def is_correct_size(image, expected_size=(896, 896)) -> bool:
    return image.shape[0] == expected_size[1] and image.shape[1] == expected_size[0]

### IMPLEMENTATION ####

def get_all_video_paths():
    """
    Walk through ROOT_INPUT and collect valid video files that are inside
    8-digit date folders, and under hour subfolders like '05', '06', ..., '19'.
    """
    all_videos = []

    for root, dirs, files in os.walk(ROOT_INPUT):
        root_path = Path(root)

        parts = root_path.relative_to(ROOT_INPUT).parts
        # Expecting structure like: ROOT_INPUT / date / hour
        if len(parts) != 2:
            continue

        date_folder, hour_folder = parts
        if not (date_folder.isdigit() and len(date_folder) == 8):
            continue
        if not (hour_folder.isdigit() and 5 <= int(hour_folder) <= 19):
            continue

        for file in files:
            if file.lower().endswith(VALID_VIDEO_EXTENSIONS):
                full_path = root_path / file
                rel_path = full_path.relative_to(ROOT_INPUT)
                all_videos.append(rel_path)

    return sorted(all_videos)

def is_done(rel_video_path: Path) -> bool:
    """
    Check if the .done flag exists for this video, indicating it was processed.
    """
    done_file = ROOT_OUTPUT / rel_video_path.with_suffix(".done")
    return done_file.exists()

def mark_as_done(rel_video_path: Path):
    """
    Create a .done flag file to mark a video as processed.
    """
    done_file = ROOT_OUTPUT / rel_video_path.with_suffix(".done")
    done_file.parent.mkdir(parents=True, exist_ok=True)
    done_file.touch()

def process_video(rel_video_path: Path) -> str:
    """
    Process a single video: extract a random frame, downsample, save as JPG,
    and mark it as done.
    """

    if is_done(rel_video_path):
        return "skipped"

    input_path = ROOT_INPUT / rel_video_path
    output_image_path = ROOT_OUTPUT / rel_video_path.with_suffix(".jpg")
    output_image_path.parent.mkdir(parents=True, exist_ok=True)

    try:
        cap = cv2.VideoCapture(str(input_path))

        if not cap.isOpened():
            log_error(f"Failed on reading video.")
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))

        if not is_valid_video(total_frames):
            cap.release()
            log_error(f"Failed on invalid video: no frames in video or total frames is float")

        # Choose a random frame index
        rand_frame = random.randint(0, total_frames - 1)
        cap.set(cv2.CAP_PROP_POS_FRAMES, rand_frame)

        ret, frame = cap.read() # ret = boolean that returns true if the frame is available 
                                # frame = image array vector captured based on the default frames per second defined
        cap.release()

        if ret is None or not is_valid_frame(frame):
            log_error(f"[Warning]Failed to read frame from {input_path}. Frame invalid or ret None.")

        # Resize using Lanczos interpolation
        resized = cv2.resize(frame, FRAME_SIZE, interpolation=cv2.INTER_LANCZOS4)

        if not is_correct_size(resized,FRAME_SIZE):
            log_error(f"[Warning] Failed to resize image")

        cv2.imwrite(str(output_image_path), resized, [int(cv2.IMWRITE_JPEG_QUALITY), 95])
        mark_as_done(rel_video_path)
        return "success"

    except Exception as e:
        log_error(f"Failed on {e}: invalid frame or read error.")
    
    

    #### MAIN ######

if __name__ == "__main__":
    video_paths = get_all_video_paths()

    print(f"Found {len(video_paths)} video files.")
    if video_paths:
        print("Example video path:", video_paths[0])
    
    with Pool(processes=NUM_WORKERS) as pool:
        results = list(
            tqdm(
                pool.imap_unordered(process_video, video_paths),
                total=len(video_paths),
                desc="Processing videos",
            )
        )
    
    summary = Counter(results)
    print("\nSummary:")
    for status, count in summary.items():
        print(f"{status}: {count}")
