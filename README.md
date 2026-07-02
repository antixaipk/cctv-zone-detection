# CCTV VMS Demo

A **web-based zone intrusion monitor** with a Python backend for person detection (YOLOv8), camera streaming, and local recording.

Open the app in your browser — no desktop app or Node.js required.

---

## What you get

| Feature | Description |
|---------|-------------|
| Web UI | Draw zones, live person detection, intrusion alarms |
| AI detection | YOLOv8 on GPU (CUDA) with CPU fallback |
| Camera sources | Sample videos, RTSP IP cameras, or webcam |
| Recording | Saves MP4 files per camera, organized by date |
| REST / WebSocket API | Health, cameras, zones, alerts, live frames |

---

## Architecture

```
┌─────────────────────┐         REST / WebSocket         ┌──────────────────────────┐
│  Browser Web UI     │ ◄────────────────────────────► │  Python VMS Server       │
│  (web/)             │         port 8765                │  FastAPI + OpenCV + YOLO │
│  - Zone drawing     │                                  │  - RTSP / sample / webcam│
│  - Person detection │                                  │  - Local MP4 recording   │
│  - Live alarm       │                                  │  - GPU person detection  │
└─────────────────────┘                                  └──────────────────────────┘
```

---

## Requirements

| Requirement | Notes |
|-------------|-------|
| Windows 10/11 (64-bit) | Recommended |
| Python 3.10+ | Required |
| NVIDIA GPU | Optional — faster AI; works on CPU too |
| Internet | Only needed on first run (downloads AI model) |

---

## Quick start (new machine)

### 1. Install Python

Install **Python 3.10+** and check **"Add Python to PATH"** during setup.

Verify:

```powershell
python --version
```

### 2. Set up the server (one time)

From the project root:

```powershell
.\scripts\setup-server.bat
```

This creates a virtual environment and installs Python packages. First run may take a few minutes.

### 3. Start the app

```powershell
.\scripts\start-web.bat
```

Open in your browser:

**http://127.0.0.1:8765/**

---

## How to use the web UI

1. Pick a **video source** (local sample, internet MP4, or webcam).
2. Click **Draw Boundary** and click points on the video (minimum 3).
3. Click **Finish Zone** to close the polygon.
4. Click **Start Monitoring** — an alarm triggers when a person enters the zone.

> YouTube streams cannot be analyzed in the browser. Use the bundled MP4 samples or webcam.

---

## Project structure

```
CCTV-TEST-APP/
├── server/           # Python FastAPI backend
│   ├── app/          # Pipeline, AI, zones, recording
│   ├── config/       # cameras.json, zones.json
│   ├── samples/      # Demo MP4 videos
│   └── run_server.py # Entry point
├── web/              # Browser UI (HTML/CSS/JS)
├── scripts/          # Setup and launch scripts
└── docs/             # Camera configuration guide
```

---

## Manual setup (alternative)

```powershell
cd server
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python run_server.py
```

Then open **http://127.0.0.1:8765/**

---

## Optional: GPU acceleration

Default install uses CPU-compatible PyTorch. For NVIDIA GPU:

```powershell
cd server
.\.venv\Scripts\Activate.ps1
pip install torch torchvision --index-url https://download.pytorch.org/whl/cu121
```

On startup, server logs should show `YOLO model loaded on device: 0`.

---

## Camera configuration

Edit `server/config/cameras.json` to use real cameras:

```json
{
  "id": "cam1",
  "name": "Front Entrance",
  "source": "rtsp",
  "rtsp_url": "rtsp://user:pass@192.168.1.100:554/stream1",
  "enabled": true
}
```

| `source` | Description |
|----------|-------------|
| `sample` | Loops MP4 from `server/samples/` |
| `rtsp` | IP camera RTSP URL |
| `webcam` | Local USB camera |

Restart the server after changes. See [docs/CAMERA_SETUP.md](docs/CAMERA_SETUP.md) for RTSP examples.

---

## Testing

### Health check

With the server running:

```powershell
Invoke-RestMethod http://127.0.0.1:8765/api/health
```

Expected: `"status": "ok"` and `"ai_ready": true`.

### Web UI checklist

| Step | Expected |
|------|----------|
| Open `http://127.0.0.1:8765/` | Page loads |
| Select sample video | Video plays |
| Click **Preview Detection** | Person boxes appear |
| Draw zone + **Start Monitoring** | Alarm when person enters zone |

### API endpoints

| Endpoint | Description |
|----------|-------------|
| `GET /api/health` | Server and AI status |
| `GET /api/cameras` | Camera list |
| `GET /api/alerts` | Recent alerts |
| `GET /api/frames/{camera_id}` | Latest frame |
| `WS /ws/frames` | Live frames stream |
| `WS /ws/alerts` | Real-time alerts |

---

## Recordings

Saved automatically while the server runs:

```
server/recordings/
  cam1/
    2026-06-26/
      14-30-00.mp4
```

---

## Building a standalone server .exe

```powershell
cd server
.\.venv\Scripts\Activate.ps1
pip install pyinstaller
python build_server.py
```

Output: `server/dist/vms-server.exe`

---

## Troubleshooting

| Issue | Fix |
|-------|-----|
| `Python not found` | Install Python 3.10+ with PATH enabled |
| Server won't start | Run `.\scripts\setup-server.bat` first |
| No video | Check `server/config/cameras.json`; test RTSP in VLC |
| AI on CPU (slow) | Install CUDA PyTorch (see above) |
| Port 8765 in use | Change `port` in `cameras.json` or stop conflicting app |
| Page won't load | Confirm server is running; check firewall for port 8765 |

---

## License

Demo/evaluation use only.
