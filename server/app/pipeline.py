from __future__ import annotations

import asyncio
import base64
import logging
import threading
import time
from collections import deque
from dataclasses import dataclass
from pathlib import Path

import cv2

from .ai_service import PersonDetector
from .camera_service import CameraManager
from .config_loader import load_config
from .models import Alert, AlertStatus, CameraStatus
from .recording_service import RecordingService
from .zone_service import ZoneManager

logger = logging.getLogger(__name__)


@dataclass
class FramePayload:
  camera_id: str
  jpeg_base64: str
  detections: list[dict]
  zones: list[dict]
  intruded_zone_ids: list[str]
  fps: float
  recording: bool
  ai_device: str


class PipelineService:
  def __init__(self):
    config = load_config()
    self.camera_manager = CameraManager()
    self.zone_manager = ZoneManager()
    self.detector = PersonDetector(
      confidence=config.server.ai_confidence,
      device=config.server.ai_device,
    )
    self.recorder = RecordingService(
      self.camera_manager,
      Path(config.server.recordings_dir),
    )
    self._alerts: deque[Alert] = deque(maxlen=200)
    self._active_alert_keys: set[str] = set()
    self._latest_frames: dict[str, FramePayload] = {}
    self._subscribers: list[asyncio.Queue] = []
    self._alert_subscribers: list[asyncio.Queue] = []
    self._running = False
    self._thread: threading.Thread | None = None
    self._lock = threading.Lock()

  def start(self) -> None:
    if self._running:
      return
    self.camera_manager.start_all()
    self.recorder.start()
    self._running = True
    self._thread = threading.Thread(target=self._loop, daemon=True, name="pipeline")
    self._thread.start()

  def stop(self) -> None:
    self._running = False
    if self._thread:
      self._thread.join(timeout=3)
    self.recorder.stop()
    self.camera_manager.stop_all()

  def reload(self) -> None:
    self.camera_manager.reload()
    self.zone_manager.reload()

  def get_alerts(self, limit: int = 50) -> list[Alert]:
    return list(self._alerts)[-limit:][::-1]

  def clear_alert(self, alert_id: str) -> bool:
    for alert in self._alerts:
      if alert.id == alert_id:
        alert.status = AlertStatus.CLEARED
        self._active_alert_keys.discard(f"{alert.camera_id}:{alert.zone_id}")
        return True
    return False

  def get_status(self) -> list[CameraStatus]:
    statuses: list[CameraStatus] = []
    for stream in self.camera_manager.list_streams():
      zones = self.zone_manager.get_zones(stream.config.id)
      active = sum(
        1
        for a in self._alerts
        if a.camera_id == stream.config.id and a.status == AlertStatus.ACTIVE
      )
      statuses.append(
        CameraStatus(
          id=stream.config.id,
          name=stream.config.name,
          online=stream.online,
          recording=self.recorder.is_recording,
          fps=stream.fps,
          ai_enabled=self.detector.ready,
          zone_count=len(zones),
          active_alerts=active,
        )
      )
    return statuses

  def subscribe_frames(self) -> asyncio.Queue:
    queue: asyncio.Queue = asyncio.Queue(maxsize=8)
    self._subscribers.append(queue)
    return queue

  def unsubscribe_frames(self, queue: asyncio.Queue) -> None:
    if queue in self._subscribers:
      self._subscribers.remove(queue)

  def subscribe_alerts(self) -> asyncio.Queue:
    queue: asyncio.Queue = asyncio.Queue(maxsize=32)
    self._alert_subscribers.append(queue)
    return queue

  def unsubscribe_alerts(self, queue: asyncio.Queue) -> None:
    if queue in self._alert_subscribers:
      self._alert_subscribers.remove(queue)

  def _publish_alert(self, alert: Alert) -> None:
    key = f"{alert.camera_id}:{alert.zone_id}"
    if key in self._active_alert_keys:
      return
    self._active_alert_keys.add(key)
    self._alerts.append(alert)
    for queue in list(self._alert_subscribers):
      try:
        queue.put_nowait(alert)
      except Exception:
        pass

  def _loop(self) -> None:
    while self._running:
      for stream in self.camera_manager.list_streams():
        frame = stream.read_frame()
        if frame is None:
          continue

        detections = self.detector.detect(frame)
        intruded, alerts = self.zone_manager.check_intrusions(
          stream.config.id,
          stream.config.name,
          detections,
          frame.shape[:2],
        )
        for alert in alerts:
          self._publish_alert(alert)

        annotated = self.detector.annotate(frame, detections)
        annotated = self.zone_manager.draw_zones(annotated, stream.config.id, intruded)

        ok, buffer = cv2.imencode(".jpg", annotated, [int(cv2.IMWRITE_JPEG_QUALITY), 75])
        if not ok:
          continue

        payload = FramePayload(
          camera_id=stream.config.id,
          jpeg_base64=base64.b64encode(buffer).decode("ascii"),
          detections=[d.to_normalized(frame.shape[1], frame.shape[0]) for d in detections],
          zones=[z.model_dump() for z in self.zone_manager.get_zones(stream.config.id)],
          intruded_zone_ids=list(intruded),
          fps=stream.fps,
          recording=self.recorder.is_recording,
          ai_device=self.detector.device_name,
        )
        with self._lock:
          self._latest_frames[stream.config.id] = payload

      time.sleep(1 / 12)

  def get_latest_frame(self, camera_id: str) -> FramePayload | None:
    with self._lock:
      return self._latest_frames.get(camera_id)

  def get_latest_frames(self) -> list[FramePayload]:
    with self._lock:
      return list(self._latest_frames.values())
