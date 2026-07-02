from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Literal

from pydantic import BaseModel, Field


class Point(BaseModel):
    x: float = Field(ge=0, le=1)
    y: float = Field(ge=0, le=1)


class Zone(BaseModel):
    id: str
    name: str
    points: list[Point]
    enabled: bool = True


class CameraConfig(BaseModel):
    id: str
    name: str
    source: Literal["rtsp", "sample", "webcam"] = "sample"
    rtsp_url: str | None = None
    sample_index: int = 0
    webcam_index: int = 0
    enabled: bool = True


class ServerConfig(BaseModel):
    host: str = "127.0.0.1"
    port: int = 8765
    recordings_dir: str = "recordings"
    ai_confidence: float = 0.45
    ai_device: str = "auto"


class AppConfig(BaseModel):
    cameras: list[CameraConfig]
    server: ServerConfig


class AlertStatus(str, Enum):
    ACTIVE = "active"
    CLEARED = "cleared"


class Detection(BaseModel):
    x: float
    y: float
    width: float
    height: float
    confidence: float


class Alert(BaseModel):
    id: str
    camera_id: str
    camera_name: str
    zone_id: str
    zone_name: str
    timestamp: datetime
    status: AlertStatus
    detections: list[Detection]
    message: str


class CameraStatus(BaseModel):
    id: str
    name: str
    online: bool
    recording: bool
    fps: float
    ai_enabled: bool
    zone_count: int
    active_alerts: int
