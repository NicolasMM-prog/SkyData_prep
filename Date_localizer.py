from pathlib import Path

def find_0519_0717_transitions(root_input: Path):
    """
    Prints the date where the hour range changes from exactly 05-19 to 07-17
    or from 07-17 to 05-19. Ignores other hour range changes.
    """
    hour_ranges = []
    for date_dir in sorted(root_input.iterdir()):
        if not date_dir.is_dir() or not date_dir.name.isdigit() or len(date_dir.name) != 8:
            continue
        hour_folders = [d.name for d in date_dir.iterdir() if d.is_dir() and d.name.isdigit()]
        if not hour_folders:
            continue
        min_hour = min(hour_folders)
        max_hour = max(hour_folders)
        hour_ranges.append((date_dir.name, min_hour, max_hour))

    prev_range = None
    for date, min_hour, max_hour in hour_ranges:
        curr_range = (min_hour, max_hour)
        if prev_range == ("05", "19") and curr_range == ("07", "17"):
            print(f"Transition from 05-19 to 07-17 on {date}")
        elif prev_range == ("07", "17") and curr_range == ("05", "19"):
            print(f"Transition from 07-17 to 05-19 on {date}")
        prev_range = curr_range

find_0519_0717_transitions(Path(r"D:\Vliet12Mpix"))