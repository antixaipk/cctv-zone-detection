from __future__ import annotations

import asyncio
import json
import logging
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from pathlib import Path

from pydantic import BaseModel

from .config_loader import load_config, save_config
from .models import AppConfig, CameraConfig, Zone
from .pipeline import PipelineService
from .zone_service import ZoneManager

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger(__name__)

pipeline = PipelineService()
zone_manager = ZoneManager()

ROOT = Path(__file__).resolve().parent.parent.parent
WEB_DIR = ROOT / "web"
SAMPLES_DIR = Path(__file__).resolve().parent.parent / "samples"


@asynccontextmanager
async def lifespan(_: FastAPI):
  pipeline.start()
  logger.info("VMS server started")
  yield
  pipeline.stop()
  logger.info("VMS server stopped")


app = FastAPI(title="CCTV VMS Demo Server", version="1.0.0", lifespan=lifespan)

app.add_middleware(
  CORSMiddleware,
  allow_origins=["*"],
  allow_credentials=True,
  allow_methods=["*"],
  allow_headers=["*"],
)


@app.get("/api/health")
def health():
  return {
    "status": "ok",
    "ai_ready": pipeline.detector.ready,
    "ai_device": pipeline.detector.device_name,
    "recording": pipeline.recorder.is_recording,
  }


@app.get("/api/cameras")
def list_cameras():
  config = load_config()
  statuses = {s.id: s for s in pipeline.get_status()}
  return [
    {
      **cam.model_dump(),
      "status": statuses.get(cam.id).model_dump() if cam.id in statuses else None,
    }
    for cam in config.cameras
  ]


@app.get("/api/cameras/status")
def camera_status():
  return [s.model_dump() for s in pipeline.get_status()]


@app.put("/api/cameras")
def update_cameras(config: AppConfig):
  save_config(config)
  pipeline.reload()
  return {"ok": True}


@app.get("/api/zones/{camera_id}")
def get_zones(camera_id: str):
  return [z.model_dump() for z in zone_manager.get_zones(camera_id)]


@app.put("/api/zones/{camera_id}")
def set_zones(camera_id: str, zones: list[Zone]):
  zone_manager.set_zones(camera_id, zones)
  pipeline.zone_manager.reload()
  return {"ok": True, "count": len(zones)}


@app.get("/api/alerts")
def get_alerts(limit: int = 50):
  return [a.model_dump(mode="json") for a in pipeline.get_alerts(limit)]


@app.post("/api/alerts/{alert_id}/clear")
def clear_alert(alert_id: str):
  if not pipeline.clear_alert(alert_id):
    raise HTTPException(status_code=404, detail="Alert not found")
  return {"ok": True}


@app.post("/api/recording/start")
def start_recording():
  pipeline.recorder.start()
  return {"recording": True}


@app.post("/api/recording/stop")
def stop_recording():
  pipeline.recorder.stop()
  return {"recording": False}


class DetectFrameRequest(BaseModel):
  image: str


@app.post("/api/detect-frame")
def detect_frame(body: DetectFrameRequest):
  import base64

  import cv2
  import numpy as np

  raw = body.image
  if "," in raw:
    raw = raw.split(",", 1)[1]
  data = base64.b64decode(raw)
  arr = np.frombuffer(data, dtype=np.uint8)
  frame = cv2.imdecode(arr, cv2.IMREAD_COLOR)
  if frame is None:
    raise HTTPException(status_code=400, detail="Invalid image data")

  detections = pipeline.detector.detect(frame)
  height, width = frame.shape[:2]
  return {
    "detections": [d.to_normalized(width, height) for d in detections],
    "ai_ready": pipeline.detector.ready,
    "ai_device": pipeline.detector.device_name,
  }


@app.get("/api/frames/{camera_id}")
def get_frame(camera_id: str):
  frame = pipeline.get_latest_frame(camera_id)
  if not frame:
    raise HTTPException(status_code=404, detail="No frame available")
  return {
    "camera_id": frame.camera_id,
    "image": frame.jpeg_base64,
    "detections": frame.detections,
    "zones": frame.zones,
    "intruded_zone_ids": frame.intruded_zone_ids,
    "fps": frame.fps,
    "recording": frame.recording,
    "ai_device": frame.ai_device,
  }


@app.websocket("/ws/frames")
async def ws_frames(websocket: WebSocket):
  await websocket.accept()
  try:
    while True:
      frames = pipeline.get_latest_frames()
      payload = {
        "type": "frames",
        "frames": [
          {
            "camera_id": f.camera_id,
            "image": f.jpeg_base64,
            "detections": f.detections,
            "zones": f.zones,
            "intruded_zone_ids": f.intruded_zone_ids,
            "fps": f.fps,
            "recording": f.recording,
            "ai_device": f.ai_device,
          }
          for f in frames
        ],
      }
      await websocket.send_text(json.dumps(payload))
      await asyncio.sleep(1 / 10)
  except WebSocketDisconnect:
    pass
  except Exception as exc:
    logger.warning("Frame websocket closed: %s", exc)


@app.websocket("/ws/alerts")
async def ws_alerts(websocket: WebSocket):
  await websocket.accept()
  queue = pipeline.subscribe_alerts()
  try:
    for alert in pipeline.get_alerts(20):
      await websocket.send_text(json.dumps({"type": "alert", "alert": alert.model_dump(mode="json")}))
    while True:
      alert = await queue.get()
      await websocket.send_text(json.dumps({"type": "alert", "alert": alert.model_dump(mode="json")}))
  except WebSocketDisconnect:
    pass
  finally:
    pipeline.unsubscribe_alerts(queue)


if WEB_DIR.exists():
  app.mount("/web", StaticFiles(directory=str(WEB_DIR), html=True), name="web")

if SAMPLES_DIR.exists():
  app.mount("/samples", StaticFiles(directory=str(SAMPLES_DIR)), name="samples")


@app.get("/")
def web_app():
  index = WEB_DIR / "index.html"
  if index.exists():
    return FileResponse(index)
  return {"message": "VMS API running. Web UI not found."}
