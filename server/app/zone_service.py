from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone

import cv2
import numpy as np

from .ai_service import PersonDetection
from .config_loader import load_zones, save_zones
from .models import Alert, AlertStatus, Detection, Point, Zone

logger = logging.getLogger(__name__)


def _point_in_polygon(px: float, py: float, polygon: list[tuple[float, float]]) -> bool:
  inside = False
  j = len(polygon) - 1
  for i in range(len(polygon)):
    xi, yi = polygon[i]
    xj, yj = polygon[j]
    intersect = ((yi > py) != (yj > py)) and (
      px < (xj - xi) * (py - yi) / (yj - yi + 1e-9) + xi
    )
    if intersect:
      inside = not inside
    j = i
  return inside


class ZoneManager:
  def __init__(self):
    self._zones: dict[str, list[Zone]] = {}
    self.reload()

  def reload(self) -> None:
    raw = load_zones()
    self._zones = {
      camera_id: [Zone.model_validate(z) for z in zones]
      for camera_id, zones in raw.items()
    }

  def get_zones(self, camera_id: str) -> list[Zone]:
    return self._zones.get(camera_id, [])

  def set_zones(self, camera_id: str, zones: list[Zone]) -> None:
    self._zones[camera_id] = zones
    save_zones({cid: [z.model_dump() for z in zs] for cid, zs in self._zones.items()})

  def draw_zones(self, frame: np.ndarray, camera_id: str, intruded_zone_ids: set[str]) -> np.ndarray:
    annotated = frame.copy()
    height, width = frame.shape[:2]
    for zone in self.get_zones(camera_id):
      if not zone.enabled or len(zone.points) < 3:
        continue
      pts = np.array(
        [[int(p.x * width), int(p.y * height)] for p in zone.points],
        dtype=np.int32,
      )
      color = (0, 0, 255) if zone.id in intruded_zone_ids else (0, 255, 120)
      cv2.polylines(annotated, [pts], True, color, 2)
      overlay = annotated.copy()
      cv2.fillPoly(overlay, [pts], color)
      cv2.addWeighted(overlay, 0.15, annotated, 0.85, 0, annotated)
      cx = int(np.mean([p.x for p in zone.points]) * width)
      cy = int(np.mean([p.y for p in zone.points]) * height)
      cv2.putText(
        annotated,
        zone.name,
        (cx - 40, cy),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.6,
        color,
        2,
        cv2.LINE_AA,
      )
    return annotated

  def check_intrusions(
    self,
    camera_id: str,
    camera_name: str,
    detections: list[PersonDetection],
    frame_shape: tuple[int, int],
  ) -> tuple[set[str], list[Alert]]:
    height, width = frame_shape
    intruded: set[str] = set()
    alerts: list[Alert] = []
    now = datetime.now(timezone.utc)

    for zone in self.get_zones(camera_id):
      if not zone.enabled or len(zone.points) < 3:
        continue
      polygon = [(p.x, p.y) for p in zone.points]
      zone_hits: list[Detection] = []
      for det in detections:
        cx, cy = det.center
        nx, ny = cx / width, cy / height
        if _point_in_polygon(nx, ny, polygon):
          intruded.add(zone.id)
          zone_hits.append(Detection(**det.to_normalized(width, height)))

      if zone_hits:
        alerts.append(
          Alert(
            id=str(uuid.uuid4()),
            camera_id=camera_id,
            camera_name=camera_name,
            zone_id=zone.id,
            zone_name=zone.name,
            timestamp=now,
            status=AlertStatus.ACTIVE,
            detections=zone_hits,
            message=f"Person detected in zone '{zone.name}' on {camera_name}",
          )
        )

    return intruded, alerts
