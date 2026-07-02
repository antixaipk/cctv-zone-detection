from __future__ import annotations

import logging
import shutil
import urllib.request
from pathlib import Path

logger = logging.getLogger(__name__)

SAMPLE_URL = (
  "https://github.com/intel-iot-devkit/sample-videos/raw/master/person-bicycle-car-detection.mp4"
)


def ensure_sample_videos(sample_dir: Path) -> None:
  sample_dir.mkdir(parents=True, exist_ok=True)
  named = [sample_dir / f"camera_{i}.mp4" for i in range(1, 5)]
  if all(p.exists() and p.stat().st_size > 100_000 for p in named):
    return

  cache = sample_dir / "_demo_source.mp4"
  if not cache.exists() or cache.stat().st_size < 100_000:
    try:
      logger.info("Downloading demo sample video...")
      urllib.request.urlretrieve(SAMPLE_URL, cache)
    except Exception as exc:
      logger.warning("Sample download failed, using synthetic streams: %s", exc)
      return

  for dest in named:
    if not dest.exists() or dest.stat().st_size < 100_000:
      shutil.copy2(cache, dest)
      logger.info("Prepared %s", dest.name)
