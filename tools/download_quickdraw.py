"""Download the Google Quick, Draw! dataset.

    python tools/download_quickdraw.py                # stroke subset (required by the game, about 30 MB)
    python tools/download_quickdraw.py --bitmaps      # also the full 28x28 bitmaps of the card + relic categories (for training)
    python tools/download_quickdraw.py --bitmaps --only sword cloud

Source (CC BY 4.0): https://github.com/googlecreativelab/quickdraw-dataset
  - simplified/{category}.ndjson   strokes (simplified, aligned to 0-255); only the start of each file, enough for card art and templates
  - numpy_bitmap/{category}.npy    N x 784 uint8 bitmaps, the same input format you train your model on
"""
from __future__ import annotations

import argparse
import sys
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from config import settings                              # noqa: E402
from game.data.enemies import ENEMY_CATEGORIES           # noqa: E402
from game.recognition import QUICKDRAW_CATEGORIES, SCRIBBLE  # noqa: E402

BASE = "https://storage.googleapis.com/quickdraw_dataset/full"
UA = {"User-Agent": "doodle-quest-downloader/1.0"}


def _url(kind: str, category: str, ext: str) -> str:
    return f"{BASE}/{kind}/{urllib.parse.quote(category)}.{ext}"


def download_strokes(category: str, max_bytes: int, force: bool = False) -> Path:
    """Download only the first max_bytes of the ndjson (HTTP Range) and drop the incomplete last line."""
    out = settings.QD_STROKES / f"{category}.ndjson"
    if out.exists() and not force and out.stat().st_size > max_bytes * 0.5:
        print(f"  [skip] {out.name} already exists")
        return out
    req = urllib.request.Request(_url("simplified", category, "ndjson"),
                                 headers={**UA, "Range": f"bytes=0-{max_bytes - 1}"})
    with urllib.request.urlopen(req, timeout=60) as r:
        data = r.read()
    data = data[: data.rfind(b"\n") + 1]
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(data)
    n = data.count(b"\n")
    print(f"  [strokes] {category:<10} {n:>6} drawings  {len(data) / 1e6:.1f} MB")
    return out


def download_bitmap(category: str) -> Path:
    """Download a full numpy_bitmap, or build the local rejection class."""
    out = settings.QD_BITMAPS / f"{category}.npy"
    if out.exists():
        print(f"  [skip] {out.name} already exists")
        return out
    part = out.with_suffix(".npy.part")
    part.parent.mkdir(parents=True, exist_ok=True)
    if category == SCRIBBLE:
        import numpy as np
        from game.recognition.scribbles import make_scribbles
        if not (settings.QD_STROKES / "squiggle.ndjson").exists():
            download_strokes("squiggle", 5_000_000)
        with part.open("wb") as f:
            np.save(f, make_scribbles(44000))
        part.replace(out)
        print(f"  [generated] {out.name}  44000 drawings")
        return out
    start = part.stat().st_size if part.exists() else 0
    headers = dict(UA)
    if start:
        headers["Range"] = f"bytes={start}-"
    req = urllib.request.Request(_url("numpy_bitmap", category, "npy"), headers=headers)
    with urllib.request.urlopen(req, timeout=60) as r, part.open("ab") as f:
        total = start + int(r.headers.get("Content-Length", 0))
        done = start
        while True:
            chunk = r.read(1 << 20)
            if not chunk:
                break
            f.write(chunk)
            done += len(chunk)
            print(f"\r  [bitmap] {category:<10} {done / 1e6:7.1f} / {total / 1e6:.1f} MB", end="", flush=True)
    part.rename(out)
    print()
    return out


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--bitmaps", action="store_true", help="also download the full numpy bitmaps of the card + relic categories (for training)")
    p.add_argument("--only", nargs="*", help="only download these categories")
    p.add_argument("--bytes", type=int, default=2_500_000, help="bytes of strokes to download per category (default 2.5MB)")
    p.add_argument("--force", action="store_true", help="download the stroke subset again")
    a = p.parse_args(argv)

    cats = a.only or sorted(set(QUICKDRAW_CATEGORIES) | set(ENEMY_CATEGORIES) | {SCRIBBLE})
    print(f"stroke subset -> {settings.QD_STROKES}")
    for c in cats:
        if c == SCRIBBLE:
            download_strokes("squiggle", 5_000_000, a.force)
        else:
            download_strokes(c, a.bytes, a.force)
    if a.bitmaps:
        print(f"full bitmaps -> {settings.QD_BITMAPS}")
        for c in (a.only or [*QUICKDRAW_CATEGORIES, SCRIBBLE]):
            download_bitmap(c)
    print("Done.")


if __name__ == "__main__":
    main()
