from __future__ import annotations

import logging
import threading
import time
from pathlib import Path

import cv2
import numpy as np

from .config_loader import load_config
from .models import CameraConfig

logger = logging.getLogger(__name__)

SAMPLE_COLORS = [
  (80, 120, 200),
  (90, 180, 90),
  (180, 120, 80),
  (140, 90, 180),
]


class CameraStream:
  def __init__(self, config: CameraConfig, sample_dir: Path):
    self.config = config
    self.sample_dir = sample_dir
    self._cap: cv2.VideoCapture | None = None
    self._lock = threading.Lock()
    self._frame: np.ndarray | None = None
    self._running = False
    self._thread: threading.Thread | None = None
    self._fps = 0.0
    self._last_error: str | None = None
    self._synthetic_mode = False
    self._synthetic_index = 0

  @property
  def fps(self) -> float:
    return self._fps

  @property
  def online(self) -> bool:
    return self._running and self._frame is not None

  @property
  def last_error(self) -> str | None:
    return self._last_error

  def _resolve_sample_path(self) -> Path | None:
    patterns = [
      f"camera_{self.config.sample_index + 1}.mp4",
      f"cam{self.config.sample_index + 1}.mp4",
      f"sample_{self.config.sample_index + 1}.mp4",
    ]
    for name in patterns:
      path = self.sample_dir / name
      if path.exists():
        return path
    videos = [
      p for p in sorted(self.sample_dir.glob("*.mp4"))
      if not p.name.startswith("_synthetic_")
    ]
    if videos:
      return videos[self.config.sample_index % len(videos)]
    return None

  def _open_capture(self) -> bool:
    if self.config.source == "rtsp" and self.config.rtsp_url:
      self._cap = cv2.VideoCapture(self.config.rtsp_url, cv2.CAP_FFMPEG)
      self._cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
      self._synthetic_mode = False
      return self._cap.isOpened()

    if self.config.source == "webcam":
      self._cap = cv2.VideoCapture(self.config.webcam_index)
      self._synthetic_mode = False
      return self._cap.isOpened()

    sample_path = self._resolve_sample_path()
    if sample_path:
      self._cap = cv2.VideoCapture(str(sample_path))
      self._synthetic_mode = False
      return self._cap.isOpened()

    self._cap = None
    self._synthetic_mode = True
    return True

  def _render_synthetic_frame(self) -> np.ndarray:
    idx = self.config.sample_index
    color = SAMPLE_COLORS[idx % len(SAMPLE_COLORS)]
    width, height = 1280, 720
    frame = np.full((height, width, 3), color, dtype=np.uint8)

    t = self._synthetic_index / 15.0
    cx = int((t % 8) / 8 * (width - 120)) + 60
    cy = height // 2 + int(40 * np.sin(self._synthetic_index / 8))
    cv2.circle(frame, (cx, cy), 36, (30, 30, 30), -1)
    cv2.circle(frame, (cx, cy - 50), 18, (30, 30, 30), -1)
    cv2.rectangle(frame, (cx - 20, cy + 20), (cx + 20, cy + 90), (30, 30, 30), -1)

    cv2.putText(
      frame,
      f"DEMO CAM {idx + 1}",
      (40, 60),
      cv2.FONT_HERSHEY_SIMPLEX,
      1.2,
      (255, 255, 255),
      2,
      cv2.LINE_AA,
    )
    cv2.putText(
      frame,
      self.config.name,
      (40, 110),
      cv2.FONT_HERSHEY_SIMPLEX,
      0.8,
      (230, 230, 230),
      2,
      cv2.LINE_AA,
    )
    self._synthetic_index += 1
    return frame

  def start(self) -> None:
    if self._running:
      return
    self._running = True
    self._thread = threading.Thread(target=self._loop, daemon=True, name=f"cam-{self.config.id}")
    self._thread.start()

  def stop(self) -> None:
    self._running = False
    if self._thread:
      self._thread.join(timeout=2)
      self._thread = None
    with self._lock:
      if self._cap:
        self._cap.release()
        self._cap = None
      self._frame = None

  def _loop(self) -> None:
    frame_count = 0
    start = time.time()
    while self._running:
      if self._cap is None and not self._synthetic_mode:
        if not self._open_capture():
          self._last_error = "Unable to open camera source"
          time.sleep(1)
          continue
        self._last_error = None

      if self._synthetic_mode:
        frame = self._render_synthetic_frame()
        time.sleep(1 / 15)
      else:
        ok, frame = self._cap.read()
        if not ok or frame is None:
          self._cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
          continue
        time.sleep(1 / 15)

      with self._lock:
        self._frame = frame

      frame_count += 1
      elapsed = time.time() - start
      if elapsed >= 1.0:
        self._fps = frame_count / elapsed
        frame_count = 0
        start = time.time()

  def read_frame(self) -> np.ndarray | None:
    with self._lock:
      if self._frame is None:
        return None
      return self._frame.copy()


class CameraManager:
  def __init__(self, sample_dir: Path | None = None):
    self.sample_dir = sample_dir or Path(__file__).resolve().parent.parent / "samples"
    self._streams: dict[str, CameraStream] = {}
    self._lock = threading.Lock()

  def start_all(self) -> None:
    from .scripts_util import ensure_sample_videos

    ensure_sample_videos(self.sample_dir)
    config = load_config()
    with self._lock:
      for cam in config.cameras:
        if not cam.enabled:
          continue
        if cam.id not in self._streams:
          stream = CameraStream(cam, self.sample_dir)
          self._streams[cam.id] = stream
          stream.start()

  def stop_all(self) -> None:
    with self._lock:
      for stream in self._streams.values():
        stream.stop()
      self._streams.clear()

  def get_stream(self, camera_id: str) -> CameraStream | None:
    with self._lock:
      return self._streams.get(camera_id)

  def list_streams(self) -> list[CameraStream]:
    with self._lock:
      return list(self._streams.values())

  def reload(self) -> None:
    self.stop_all()
    self.start_all()
