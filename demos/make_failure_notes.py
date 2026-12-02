"""Create a copy of baseline notes with an intentionally oversized QA note."""

import argparse
from pathlib import Path
import shutil
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from harbor import MAX_NOTE


def make_failure_notes(destination):
    shutil.copytree(Path(__file__).with_name("baseline"), destination)
    (destination / "qa-diagnostics.md").write_bytes(
        b"Fictional QA diagnostics for the oversized-note test.\n"
        + b"x" * MAX_NOTE)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    make_failure_notes(parser.parse_args().destination)


if __name__ == "__main__":
    main()
