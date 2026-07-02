from __future__ import annotations

import logging
import threading
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np

from .camera_service import CameraManager

logger = logging.getLogger(__name__)


class RecordingService:
  def __init__(self, camera_manager: CameraManager, recordings_dir: Path):
    self.camera_manager = camera_manager
    self.recordings_dir = recordings_dir
    self._writers: dict[str, cv2.VideoWriter] = {}
    self._running = False
    self._thread: threading.Thread | None = None
    self._lock = threading.Lock()

  @property
  def is_recording(self) -> bool:
    return self._running

  def start(self) -> None:
    if self._running:
      return
    self._running = True
    self.recordings_dir.mkdir(parents=True, exist_ok=True)
    self._thread = threading.Thread(target=self._loop, daemon=True, name="recorder")
    self._thread.start()
    logger.info("Recording started")

  def stop(self) -> None:
    self._running = False
    if self._thread:
      self._thread.join(timeout=3)
      self._thread = None
    with self._lock:
      for writer in self._writers.values():
        writer.release()
      self._writers.clear()
    logger.info("Recording stopped")

  def _output_path(self, camera_id: str) -> Path:
    now = datetime.now()
    date_dir = self.recordings_dir / camera_id / now.strftime("%Y-%m-%d")
    date_dir.mkdir(parents=True, exist_ok=True)
    filename = now.strftime("%H-%M-%S") + ".mp4"
    return date_dir / filename

  def _ensure_writer(self, camera_id: str, frame: np.ndarray) -> cv2.VideoWriter:
    with self._lock:
      writer = self._writers.get(camera_id)
      if writer is not None:
        return writer

      height, width = frame.shape[:2]
      path = self._output_path(camera_id)
      writer = cv2.VideoWriter(
        str(path),
        cv2.VideoWriter_fourcc(*"mp4v"),
        15.0,
        (width, height),
      )
      self._writers[camera_id] = writer
      logger.info("Recording %s to %s", camera_id, path)
      return writer

  def _loop(self) -> None:
    import time

    while self._running:
      for stream in self.camera_manager.list_streams():
        frame = stream.read_frame()
        if frame is None:
          continue
        writer = self._ensure_writer(stream.config.id, frame)
        writer.write(frame)
      time.sleep(1 / 15)
