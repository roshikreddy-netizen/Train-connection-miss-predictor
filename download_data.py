"""Download monthly train data into data/.

Usage: python download_data.py 2025-10 [2025-09 ...]
"""
import re
import shutil
import sys
import urllib.request
from pathlib import Path

BASE_URL = "https://opendata.rijdendetreinen.nl/public/services"
DATA_DIR = Path(__file__).parent / "data"
# The site refuses Python's default name, so say what this script is.
HEADERS = {"User-Agent": "missed-connection-student-project/1.0"}


def download(month: str) -> Path:
    if not re.fullmatch(r"20\d\d-(0[1-9]|1[0-2])", month):
        raise SystemExit(f"'{month}' is not a month. Write it like 2025-10.")
    DATA_DIR.mkdir(exist_ok=True)
    target = DATA_DIR / f"services-{month}.csv.gz"
    if target.exists():
        print(f"{target.name} is already here")
        return target
    print(f"Downloading {target.name} (about 30 MB)...")
    partial = target.with_suffix(".part")
    request = urllib.request.Request(f"{BASE_URL}/{target.name}", headers=HEADERS)
    with urllib.request.urlopen(request) as response:
        with open(partial, "wb") as file:
            shutil.copyfileobj(response, file)
    partial.replace(target)
    return target


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    for month in sys.argv[1:]:
        download(month)
