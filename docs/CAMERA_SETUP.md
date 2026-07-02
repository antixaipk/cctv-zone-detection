# Camera Configuration Guide

## Overview

Cameras are configured in `server/config/cameras.json`. The server can ingest up to 4 streams for recording and AI detection.

## Configuration File

```json
{
  "cameras": [
    {
      "id": "cam1",
      "name": "Front Entrance",
      "source": "rtsp",
      "rtsp_url": "rtsp://admin:password@192.168.1.101:554/Streaming/Channels/101",
      "enabled": true
    }
  ],
  "server": {
    "host": "127.0.0.1",
    "port": 8765,
    "recordings_dir": "recordings",
    "ai_confidence": 0.45,
    "ai_device": "auto"
  }
}
```

## Field Reference

### Camera fields

| Field | Required | Description |
|-------|----------|-------------|
| `id` | Yes | Unique camera identifier (e.g. `cam1`) |
| `name` | Yes | Display name for the camera |
| `source` | Yes | `rtsp`, `sample`, or `webcam` |
| `rtsp_url` | For RTSP | Full RTSP stream URL |
| `sample_index` | For sample | Index into `server/samples/` videos (0-based) |
| `webcam_index` | For webcam | Device index, usually `0` |
| `enabled` | Yes | `true` to include the camera |

### Server fields

| Field | Description |
|-------|-------------|
| `ai_confidence` | Detection threshold (0.0–1.0). Default `0.45` |
| `ai_device` | `auto` (CUDA if available), `0` for first GPU, or `cpu` |
| `recordings_dir` | Relative path for saved recordings |

## RTSP Camera Examples

### Hikvision
```
rtsp://admin:password@192.168.1.64:554/Streaming/Channels/101
```

### Dahua
```
rtsp://admin:password@192.168.1.108:554/cam/realmonitor?channel=1&subtype=0
```

### Generic ONVIF
```
rtsp://user:pass@camera-ip:554/stream1
```

## Testing Without Hardware

Leave the default `sample` source. The server auto-generates synthetic MP4 streams with a moving figure for each camera on first run.

You can also place your own test videos in `server/samples/`:
- `camera_1.mp4`, `camera_2.mp4`, etc.
- Or any `*.mp4` files (indexed by `sample_index`)

## Verifying Streams

1. Test RTSP in VLC: Media → Open Network Stream
2. Start the VMS server
3. Open `http://127.0.0.1:8765/api/health` — should return `"status": "ok"`
4. Open `http://127.0.0.1:8765/` for the web UI

## Zone Configuration

Zones can be drawn in the web UI and are also persisted to `server/config/zones.json` via the API.

## GPU Requirements

For real-time person detection on 4 streams:

- NVIDIA GPU with 4+ GB VRAM recommended
- Install CUDA toolkit matching your PyTorch build
- Set `"ai_device": "0"` to force GPU

Check GPU usage in server logs on startup:
```
YOLO model loaded on device: 0
```

The web UI status bar shows the AI device when detection is active.
