const video = document.getElementById("video");
const overlay = document.getElementById("overlay");
const ctx = overlay.getContext("2d");
const sourceSelect = document.getElementById("sourceSelect");
const drawBtn = document.getElementById("drawBtn");
const clearZoneBtn = document.getElementById("clearZoneBtn");
const finishZoneBtn = document.getElementById("finishZoneBtn");
const startBtn = document.getElementById("startBtn");
const stopBtn = document.getElementById("stopBtn");
const previewBtn = document.getElementById("previewBtn");
const alarmBanner = document.getElementById("alarmBanner");
const alertStatus = document.getElementById("alertStatus");
const aiStatus = document.getElementById("aiStatus");
const logList = document.getElementById("logList");
const viewport = document.getElementById("viewport");

let browserModel = null;
let useServerAi = true;
let zonePoints = [];
let draftPoints = [];
let drawing = false;
let monitoring = false;
let detectTimer = null;
let webcamStream = null;
let lastAlertAt = 0;
let isAlerting = false;
let detectInFlight = false;
let lastPersonCount = 0;

const captureCanvas = document.createElement("canvas");

function log(message, isAlert = false) {
  const li = document.createElement("li");
  li.textContent = `${new Date().toLocaleTimeString()} — ${message}`;
  if (isAlert) li.classList.add("alert");
  logList.prepend(li);
  while (logList.children.length > 50) logList.lastChild.remove();
}

function pointInPolygon(px, py, polygon) {
  let inside = false;
  for (let i = 0, j = polygon.length - 1; i < polygon.length; j = i++) {
    const xi = polygon[i].x, yi = polygon[i].y;
    const xj = polygon[j].x, yj = polygon[j].y;
    const intersect = yi > py !== yj > py && px < ((xj - xi) * (py - yi)) / (yj - yi + 1e-9) + xi;
    if (intersect) inside = !inside;
  }
  return inside;
}

function getVideoRect() {
  const vw = video.videoWidth;
  const vh = video.videoHeight;
  const cw = overlay.clientWidth;
  const ch = overlay.clientHeight;
  if (!vw || !vh) return { x: 0, y: 0, w: cw, h: ch };

  const videoAspect = vw / vh;
  const containerAspect = cw / ch;
  let w, h, x, y;
  if (videoAspect > containerAspect) {
    w = cw;
    h = cw / videoAspect;
    x = 0;
    y = (ch - h) / 2;
  } else {
    h = ch;
    w = ch * videoAspect;
    x = (cw - w) / 2;
    y = 0;
  }
  return { x, y, w, h };
}

function toNormalized(clientX, clientY) {
  const rect = overlay.getBoundingClientRect();
  const vr = getVideoRect();
  const lx = clientX - rect.left - vr.x;
  const ly = clientY - rect.top - vr.y;
  return { x: lx / vr.w, y: ly / vr.h };
}

function drawOverlay(detections = [], intruding = false) {
  overlay.width = overlay.clientWidth;
  overlay.height = overlay.clientHeight;
  ctx.clearRect(0, 0, overlay.width, overlay.height);

  const vr = getVideoRect();

  const drawPoly = (pts, color, fill) => {
    if (pts.length < 2) return;
    ctx.beginPath();
    pts.forEach((p, i) => {
      const x = vr.x + p.x * vr.w;
      const y = vr.y + p.y * vr.h;
      if (i === 0) ctx.moveTo(x, y);
      else ctx.lineTo(x, y);
    });
    if (pts.length >= 3) {
      ctx.closePath();
      ctx.fillStyle = fill;
      ctx.fill();
    }
    ctx.strokeStyle = color;
    ctx.lineWidth = 3;
    ctx.stroke();
  };

  const zoneColor = intruding ? "#ef4444" : "#22c55e";
  drawPoly(zonePoints, zoneColor, intruding ? "rgba(239,68,68,0.2)" : "rgba(34,197,94,0.15)");
  drawPoly(draftPoints, "#f59e0b", "rgba(245,158,11,0.15)");

  draftPoints.forEach((p) => {
    ctx.beginPath();
    ctx.arc(vr.x + p.x * vr.w, vr.y + p.y * vr.h, 5, 0, Math.PI * 2);
    ctx.fillStyle = "#f59e0b";
    ctx.fill();
  });

  detections.forEach((d) => {
    const x = vr.x + d.x * vr.w;
    const y = vr.y + d.y * vr.h;
    const w = d.width * vr.w;
    const h = d.height * vr.h;
    ctx.strokeStyle = d.inZone ? "#ef4444" : "#38bdf8";
    ctx.lineWidth = 2;
    ctx.strokeRect(x, y, w, h);
    ctx.fillStyle = d.inZone ? "#ef4444" : "#38bdf8";
    ctx.font = "12px sans-serif";
    const pct = Math.round((d.score || d.confidence || 0) * 100);
    ctx.fillText(`Person ${pct}%`, x, Math.max(y - 4, 12));
  });
}

function playBeep() {
  try {
    const audioCtx = new (window.AudioContext || window.webkitAudioContext)();
    const osc = audioCtx.createOscillator();
    const gain = audioCtx.createGain();
    osc.connect(gain);
    gain.connect(audioCtx.destination);
    osc.frequency.value = 880;
    gain.gain.value = 0.15;
    osc.start();
    setTimeout(() => { osc.stop(); audioCtx.close(); }, 250);
  } catch (_) {}
}

function setAlert(active) {
  isAlerting = active;
  alarmBanner.classList.toggle("hidden", !active);
  viewport.classList.toggle("alerting", active);
  alertStatus.textContent = active ? "INTRUSION!" : "No intrusion";
  alertStatus.className = active ? "pill pill-alert" : "pill pill-ok";
  if (active) playBeep();
}

function captureFrameDataUrl() {
  const vw = video.videoWidth;
  const vh = video.videoHeight;
  if (!vw || !vh) return null;
  captureCanvas.width = vw;
  captureCanvas.height = vh;
  captureCanvas.getContext("2d").drawImage(video, 0, 0, vw, vh);
  return captureCanvas.toDataURL("image/jpeg", 0.75);
}

async function detectWithServer() {
  const image = captureFrameDataUrl();
  if (!image) return [];

  const res = await fetch("/api/detect-frame", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ image }),
  });
  if (!res.ok) throw new Error("Server detection failed");
  const data = await res.json();
  return data.detections.map((d) => ({
    x: d.x,
    y: d.y,
    width: d.width,
    height: d.height,
    score: d.confidence,
  }));
}

async function detectWithBrowser() {
  if (!browserModel) return [];
  const predictions = await browserModel.detect(video);
  return predictions
    .filter((p) => p.class === "person" && p.score >= 0.35)
    .map((p) => {
      const [x, y, w, h] = p.bbox;
      const vw = video.videoWidth;
      const vh = video.videoHeight;
      return {
        x: x / vw,
        y: y / vh,
        width: w / vw,
        height: h / vh,
        score: p.score,
      };
    });
}

async function loadModels() {
  aiStatus.textContent = "Loading AI…";
  try {
    const health = await fetch("/api/health").then((r) => r.json());
    if (health.ai_ready) {
      useServerAi = true;
      aiStatus.textContent = `AI ready (${health.ai_device})`;
      log(`Using server AI: ${health.ai_device}`);
      return;
    }
  } catch (_) {}

  if (typeof cocoSsd !== "undefined") {
    browserModel = await cocoSsd.load();
    useServerAi = false;
    aiStatus.textContent = "AI ready (browser)";
    log("Using browser AI (COCO-SSD).");
  } else {
    aiStatus.textContent = "AI unavailable";
    log("Could not load detection model.");
  }
}

async function loadSource(value) {
  stopMonitoring();
  if (webcamStream) {
    webcamStream.getTracks().forEach((t) => t.stop());
    webcamStream = null;
  }

  if (value === "webcam") {
    webcamStream = await navigator.mediaDevices.getUserMedia({
      video: { facingMode: "user", width: { ideal: 1280 }, height: { ideal: 720 } },
      audio: false,
    });
    video.srcObject = webcamStream;
    await video.play();
    log("Webcam started.");
    return;
  }

  video.srcObject = null;
  video.src = value;
  video.crossOrigin = "anonymous";
  video.load();
  await video.play().catch(() => {});
  log(`Video loaded: ${value.split("/").pop()}`);
}

function processDetections(rawDetections) {
  let intruding = false;
  const detections = rawDetections.map((d) => {
    const cx = d.x + d.width / 2;
    const cy = d.y + d.height / 2;
    const inZone = zonePoints.length >= 3 && pointInPolygon(cx, cy, zonePoints);
    if (inZone) intruding = true;
    return { ...d, inZone };
  });

  lastPersonCount = detections.length;
  aiStatus.textContent = aiStatus.textContent.replace(/ · \d+ person.*/, "");
  aiStatus.textContent += detections.length ? ` · ${detections.length} person(s)` : " · 0 persons";

  drawOverlay(detections, intruding);

  if (intruding && zonePoints.length >= 3) {
    const now = Date.now();
    if (!isAlerting || now - lastAlertAt > 3000) {
      lastAlertAt = now;
      log("Person crossed the boundary!", true);
    }
    setAlert(true);
  } else {
    setAlert(false);
  }
}

async function detectFrame() {
  if (!monitoring || video.readyState < 2 || detectInFlight) return;
  detectInFlight = true;
  try {
    let raw = [];
    if (useServerAi) {
      try {
        raw = await detectWithServer();
      } catch (_) {
        useServerAi = false;
        if (!browserModel && typeof cocoSsd !== "undefined") {
          browserModel = await cocoSsd.load();
        }
        raw = await detectWithBrowser();
      }
    } else {
      raw = await detectWithBrowser();
    }
    processDetections(raw);
  } catch (err) {
    console.error(err);
  } finally {
    detectInFlight = false;
  }
}

function startPreview() {
  monitoring = true;
  previewBtn.disabled = true;
  startBtn.disabled = true;
  stopBtn.disabled = false;
  log("Preview detection — draw a zone, then Start Monitoring for alarms.");
  detectFrame();
  detectTimer = setInterval(detectFrame, 500);
}

function startMonitoring() {
  if (zonePoints.length < 3) {
    alert("Draw a boundary first (at least 3 points).");
    return;
  }
  if (!monitoring) {
    monitoring = true;
    detectFrame();
    detectTimer = setInterval(detectFrame, 500);
  }
  startBtn.disabled = true;
  previewBtn.disabled = true;
  stopBtn.disabled = false;
  drawBtn.disabled = true;
  log("Monitoring started — alarm active when person enters zone.");
}

function stopMonitoring() {
  monitoring = false;
  startBtn.disabled = false;
  previewBtn.disabled = false;
  stopBtn.disabled = true;
  drawBtn.disabled = false;
  if (detectTimer) clearInterval(detectTimer);
  detectTimer = null;
  setAlert(false);
  drawOverlay();
}

overlay.addEventListener("click", (e) => {
  if (!drawing) return;
  const p = toNormalized(e.clientX, e.clientY);
  if (p.x < 0 || p.y < 0 || p.x > 1 || p.y > 1) return;
  draftPoints.push(p);
  drawOverlay();
});

overlay.addEventListener("dblclick", (e) => {
  e.preventDefault();
  if (!drawing || draftPoints.length < 3) return;
  zonePoints = [...draftPoints];
  draftPoints = [];
  drawing = false;
  drawBtn.classList.remove("active");
  overlay.classList.remove("drawing");
  log(`Boundary saved (${zonePoints.length} points).`);
  drawOverlay();
});

drawBtn.addEventListener("click", () => {
  drawing = !drawing;
  drawBtn.classList.toggle("active", drawing);
  overlay.classList.toggle("drawing", drawing);
  if (drawing) {
    draftPoints = [];
    log("Click on video to place boundary points. Double-click to finish.");
  }
});

finishZoneBtn.addEventListener("click", () => {
  if (draftPoints.length < 3) return;
  zonePoints = [...draftPoints];
  draftPoints = [];
  drawing = false;
  drawBtn.classList.remove("active");
  overlay.classList.remove("drawing");
  log(`Boundary saved (${zonePoints.length} points).`);
  drawOverlay();
});

clearZoneBtn.addEventListener("click", () => {
  zonePoints = [];
  draftPoints = [];
  drawing = false;
  drawBtn.classList.remove("active");
  overlay.classList.remove("drawing");
  setAlert(false);
  drawOverlay();
  log("Boundary cleared.");
});

startBtn.addEventListener("click", startMonitoring);
previewBtn.addEventListener("click", startPreview);
stopBtn.addEventListener("click", stopMonitoring);
sourceSelect.addEventListener("change", () => loadSource(sourceSelect.value));
window.addEventListener("resize", () => drawOverlay());

(async function init() {
  await loadModels();
  await loadSource(sourceSelect.value);
  video.addEventListener("loadeddata", () => drawOverlay());
})();
