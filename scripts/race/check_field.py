"""Validate full -RaceAuto -RaceEcho logs (one <id>.log per course)."""
import argparse
import re
from collections import Counter
from pathlib import Path


BONUSES = (
    "Hummus", "Falafel", "Matkot ball", "Limonana", "Krembo", "Savta's Slipper",
    "Schug", "Chickpeas", "Watermelon", "Parking ticket", "Scooter",
    "Hookah", "Smokescreen", "Shoko Basakit", "Arak", "Bamba", "Flying bourekas",
    "Amba oil slick", "Parking inspector", "Burst water pipe", "Pigeons", "Honking taxi",
)
SELF = {"Limonana", "Krembo", "Scooter", "Smokescreen", "Shoko Basakit", "Bamba"}
EXTRA_COURSES = ("jerusalem", "haifa", "rothschild", "eilat", "deadsea", "intercity")


def check(directory, full=False):
    uses, hits = Counter(), Counter()
    extra = [name for name in EXTRA_COURSES if (directory / f"{name}.log").is_file()]
    if full and len(extra) != len(EXTRA_COURSES):
        raise ValueError(f"Missing course logs: {sorted(set(EXTRA_COURSES) - set(extra))}")
    for course in ("boardwalk", "street", "mixed", "uman", *extra):
        log = (directory / f"{course}.log").read_text(errors="replace")
        result = re.search(rf"RACE_RESULT {course} .*?unfinished=(\d+) resets=(\d+) falls=(\d+)", log)
        if not result or result[1] != "0" or result[3] != "0":
            raise ValueError(f"{course}: missing result, unfinished racer or fall")
        finish = re.findall(r"RACE_FINISH \S+ ([0-9.]+) resets=(\d+)", log)
        if len(finish) != 8 or any(not 0 < float(t) < 300 or int(r) > 1 for t, r in finish):
            raise ValueError(f"{course}: expected eight timely finishes with at most one reset each")
        if full:
            drivers = re.findall(r"RACE_FINISH (\S+) ", log)
            jumps = Counter(re.findall(r"RACE_JUMP (\S+) ", log))
            if jumps != Counter(drivers * 2):
                raise ValueError(f"{course}: expected two jumps for each finisher, got {jumps}")
            if result[2] != "0" or "RACE_RECOVER " in log or any(int(r) for _, r in finish):
                raise ValueError(f"{course}: automatic recovery in the full course run")
        echo = re.search(r"RACE_ECHO OK heard=(\d+) of (\d+) wrong=0\b", log)
        if not echo or not int(echo[1]) or echo[1] != echo[2]:
            raise ValueError(f"{course}: dropped or inconsistent delayed events")
        print(f"{course}: 8 finished, {result[2]} resets, {echo[1]} events")
        if course == "jerusalem":
            quiet = re.search(r"RACE_QUIET steps=(\d+) events=0\b", log)
            if not quiet or not int(quiet[1]):
                raise ValueError("jerusalem: quiet zone skipped or an item event occurred inside")
        found = set()
        for item, used, landed in re.findall(r"RACE_ITEM ([^\r\n]+?) +uses=(\d+) hits=(\d+)", log):
            if item not in BONUSES:
                continue
            if item in found:
                raise ValueError(f"{course}: duplicate {item} report")
            found.add(item)
            uses[item] += int(used)
            hits[item] += int(landed)
        missing = set(BONUSES) - found
        if missing:
            raise ValueError(f"{course}: missing item reports for {sorted(missing)}")
    for item in BONUSES:
        if not uses[item] or (item not in SELF and not hits[item]):
            raise ValueError(f"{item} never used or failed to reach any target")
        print(f"{item}: {uses[item]} uses, {hits[item]} offensive hits")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--all", action="store_true", help="require all ten courses, both jumps and zero recoveries")
    args = parser.parse_args()
    check(args.directory, args.all)
