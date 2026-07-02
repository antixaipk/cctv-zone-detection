from __future__ import annotations

import logging
import threading
import time
from dataclasses import dataclass

import cv2
import numpy as np

logger = logging.getLogger(__name__)


@dataclass
class PersonDetection:
  x1: int
  y1: int
  x2: int
  y2: int
  confidence: float

  @property
  def center(self) -> tuple[float, float]:
    return ((self.x1 + self.x2) / 2, (self.y1 + self.y2) / 2)

  def to_normalized(self, width: int, height: int) -> dict:
    return {
      "x": self.x1 / width,
      "y": self.y1 / height,
      "width": (self.x2 - self.x1) / width,
      "height": (self.y2 - self.y1) / height,
      "confidence": self.confidence,
    }


class PersonDetector:
  PERSON_CLASS_ID = 0

  def __init__(self, confidence: float = 0.45, device: str = "auto"):
    self.confidence = confidence
    self.device = self._resolve_device(device)
    self._model = None
    self._lock = threading.Lock()
    self._ready = False
    self._init_thread = threading.Thread(target=self._load_model, daemon=True)
    self._init_thread.start()

  def _resolve_device(self, device: str) -> str:
    if device != "auto":
      return device
    try:
      import torch

      if torch.cuda.is_available():
        return "0"
    except Exception:
      pass
    return "cpu"

  def _load_model(self) -> None:
    try:
      from ultralytics import YOLO

      with self._lock:
        self._model = YOLO("yolov8n.pt")
        self._ready = True
      logger.info("YOLO model loaded on device: %s", self.device)
    except Exception as exc:
      logger.error("Failed to load YOLO model: %s", exc)

  @property
  def ready(self) -> bool:
    return self._ready

  @property
  def device_name(self) -> str:
    return "GPU (CUDA)" if self.device not in ("cpu", "") else "CPU"

  def detect(self, frame: np.ndarray) -> list[PersonDetection]:
    if not self._ready or self._model is None:
      return []

    with self._lock:
      results = self._model.predict(
        frame,
        conf=self.confidence,
        classes=[self.PERSON_CLASS_ID],
        device=self.device,
        verbose=False,
      )

    detections: list[PersonDetection] = []
    for result in results:
      if result.boxes is None:
        continue
      for box in result.boxes:
        x1, y1, x2, y2 = map(int, box.xyxy[0].tolist())
        conf = float(box.conf[0])
        detections.append(PersonDetection(x1, y1, x2, y2, conf))
    return detections

  def annotate(self, frame: np.ndarray, detections: list[PersonDetection]) -> np.ndarray:
    annotated = frame.copy()
    for det in detections:
      cv2.rectangle(annotated, (det.x1, det.y1), (det.x2, det.y2), (0, 220, 255), 2)
      label = f"Person {det.confidence:.0%}"
      cv2.putText(
        annotated,
        label,
        (det.x1, max(det.y1 - 8, 20)),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.6,
        (0, 220, 255),
        2,
        cv2.LINE_AA,
      )
    return annotated
