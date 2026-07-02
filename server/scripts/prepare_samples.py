"""Download demo sample videos if none are present."""

from __future__ import annotations

import urllib.request
from pathlib import Path

SAMPLE_URLS = [
  "https://github.com/intel-iot-devkit/sample-videos/raw/master/person-bicycle-car-detection.mp4",
  "https://github.com/intel-iot-devkit/sample-videos/raw/master/people-detection.mp4",
]


def ensure_samples(sample_dir: Path) -> None:
  sample_dir.mkdir(parents=True, exist_ok=True)
  existing = list(sample_dir.glob("*.mp4"))
  if existing:
    return

  for i, url in enumerate(SAMPLE_URLS, start=1):
    dest = sample_dir / f"camera_{i}.mp4"
    if dest.exists():
      continue
    try:
      print(f"Downloading sample video: {dest.name}")
      urllib.request.urlretrieve(url, dest)
    except Exception as exc:
      print(f"Could not download {url}: {exc}")

  # Duplicate first sample for cameras 3-4 if needed
  first = sample_dir / "camera_1.mp4"
  if first.exists():
    for i in (3, 4):
      dest = sample_dir / f"camera_{i}.mp4"
      if not dest.exists():
        dest.write_bytes(first.read_bytes())


if __name__ == "__main__":
  root = Path(__file__).resolve().parent.parent
  ensure_samples(root / "samples")
