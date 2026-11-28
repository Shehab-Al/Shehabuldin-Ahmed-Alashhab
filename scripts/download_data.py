"""Download the three public corpora used in the project into data/raw/.

    python scripts/download_data.py            # all three
    python scripts/download_data.py asset      # only one

Sources (official repositories):
  ASSET          https://github.com/facebookresearch/asset            (CC BY-NC 4.0)
  WikiLarge      https://github.com/louismartin/dress-data           (Zhang & Lapata 2017 release)
  OneStopEnglish https://github.com/nishkalavallabhi/OneStopEnglishCorpus (CC BY-SA 4.0)

The data is NOT committed to GitHub (see .gitignore); this script makes the
project reproducible instead, as promised in Sections 3.6 and 3.7 of the proposal.
Requires `git` on your PATH.
"""
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"

SOURCES = {
    "asset": "https://github.com/facebookresearch/asset",
    "wikilarge": "https://github.com/louismartin/dress-data",
    "onestopenglish": "https://github.com/nishkalavallabhi/OneStopEnglishCorpus",
}


def clone(url: str, dest: Path) -> None:
    if dest.exists() and any(dest.iterdir()):
        print(f"  already present: {dest.relative_to(ROOT)} (delete it to re-download)")
        return
    print(f"  cloning {url} ...")
    subprocess.run(["git", "clone", "--depth", "1", url, str(dest)], check=True)
    shutil.rmtree(dest / ".git", ignore_errors=True)


def get_asset() -> None:
    clone(SOURCES["asset"], RAW / "asset")


def get_wikilarge() -> None:
    dest = RAW / "wikilarge"
    clone(SOURCES["wikilarge"], dest)
    # The repo ships both an extracted folder and a .tar.bz2; extract only if needed.
    target = dest / "data-simplification" / "wikilarge" / "wiki.full.aner.ori.train.src"
    tarball = dest / "data-simplification.tar.bz2"
    if not target.exists() and tarball.exists():
        print("  extracting data-simplification.tar.bz2 ...")
        with tarfile.open(tarball) as tar:
            tar.extractall(dest)


def get_onestopenglish() -> None:
    clone(SOURCES["onestopenglish"], RAW / "onestopenglish")


STEPS = {"asset": get_asset, "wikilarge": get_wikilarge, "onestopenglish": get_onestopenglish}

if __name__ == "__main__":
    wanted = sys.argv[1:] or list(STEPS)
    RAW.mkdir(parents=True, exist_ok=True)
    for name in wanted:
        if name not in STEPS:
            sys.exit(f"Unknown dataset '{name}'. Choose from: {', '.join(STEPS)}")
        print(f"[{name}]")
        STEPS[name]()
    print("\nDone. Next: python scripts/data_stats.py")
