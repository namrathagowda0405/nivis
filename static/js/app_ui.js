import {
  OnDeviceNivisProcessor,
  evaluateSpeedPhysics,
  drawSimulatedRuralFrame,
} from "/js/nivis_engine.js";

// Register offline PWA service worker
if ("serviceWorker" in navigator) {
  navigator.serviceWorker.register("/sw.js").catch(() => {});
}

const W = 320;
const H = 180;
const processor = new OnDeviceNivisProcessor(W, H);

const srcCanvas = document.getElementById("sourceCanvas");
const srcCtx = srcCanvas.getContext("2d", { willReadFrequently: true });
const baseCanvas = document.getElementById("canvasBaseline");
const baseCtx = baseCanvas.getContext("2d");
const nivisCanvas = document.getElementById("canvasNivis");
const nivisCtx = nivisCanvas.getContext("2d");
const hiddenVideo = document.getElementById("hiddenVideo");

// State
let inputMode = "sim"; // "sim" | "camera" | "video"
let frameIdx = 0;
let simDistanceM = 80.0;
let voiceEnabled = false;
let lastSpokenAt = 0;
let liveStream = null;
let latestMetrics = null;
let sanjayaMap = null;
let sanjayaMarkers = [];
let gpsPos = { lat: 20.1825, lon: 85.6168 };

// Elements
const scenarioSelect = document.getElementById("scenarioSelect");
const tierSelect = document.getElementById("tierSelect");
const vehicleSelect = document.getElementById("vehicleSelect");
const speedSlider = document.getElementById("speedSlider");
const speedLabel = document.getElementById("speedLabel");
const cameraSelect = document.getElementById("cameraSelect");

const SCENARIO_META = {
  led_glare_backlit_cattle: { weather: "dry", lamp: "white_led", regime: "night_glare", defaultSpeed: 78 },
  pitch_black_black_clothes: { weather: "dry", lamp: "none", regime: "night_dark", defaultSpeed: 72 },
  pitch_black_parked_tractor: { weather: "dry", lamp: "none", regime: "night_dark", defaultSpeed: 75 },
  heavy_rain_wipers_glare: { weather: "heavy_rain", lamp: "white_led", regime: "night_glare", defaultSpeed: 70 },
  halogen_glare_bumpy_road: { weather: "dry", lamp: "halogen", regime: "night_glare", defaultSpeed: 76 },
  daytime_rural_village: { weather: "dry", lamp: "none", regime: "daytime", defaultSpeed: 75 },
};

// Navigation Tabs
document.querySelectorAll("nav.tabs button").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll("nav.tabs button").forEach((b) => b.classList.remove("active"));
    document.querySelectorAll(".tab-panel").forEach((p) => p.classList.remove("active"));
    btn.classList.add("active");
    document.getElementById(btn.dataset.tab).classList.add("active");
    if (btn.dataset.tab === "tab-map") {
      initOrRefreshMap();
    } else if (btn.dataset.tab === "tab-bench") {
      loadBenchmarks();
    }
  });
});

speedSlider.addEventListener("input", () => {
  speedLabel.textContent = `${speedSlider.value} km/h`;
});

scenarioSelect.addEventListener("change", () => {
  const m = SCENARIO_META[scenarioSelect.value];
  if (m) {
    speedSlider.value = m.defaultSpeed;
    speedLabel.textContent = `${m.defaultSpeed} km/h`;
  }
  simDistanceM = 80.0;
  processor.reset();
});

tierSelect.addEventListener("change", () => {
  processor.reset();
  const isNir = tierSelect.value === "tier2_nir_850nm";
  document.getElementById("nivisTitle").textContent = isNir
    ? "RIGHT: NIVIS — Tier-2 (850 nm NIR Spectral-Split)"
    : "RIGHT: NIVIS — Tier-1 (₹0 Phone Glare-Veil + Stack)";
});

// Voice alerts
const btnVoice = document.getElementById("btnVoice");
btnVoice.addEventListener("click", () => {
  voiceEnabled = !voiceEnabled;
  btnVoice.textContent = voiceEnabled ? "Voice Alerts: ON" : "Voice Alerts: OFF";
  btnVoice.classList.toggle("active-toggle", voiceEnabled);
  if (voiceEnabled && "speechSynthesis" in window) {
    speakAlert("NIVIS voice shield active.");
  }
});

function speakAlert(text) {
  if (!voiceEnabled || !("speechSynthesis" in window)) return;
  const now = Date.now();
  if (now - lastSpokenAt < 3800) return;
  lastSpokenAt = now;
  window.speechSynthesis.cancel();
  const u = new SpeechSynthesisUtterance(text);
  u.rate = 1.08;
  window.speechSynthesis.speak(u);
}

// Night Cockpit HUD
const cockpit = document.getElementById("nightCockpit");
document.getElementById("btnCockpit").addEventListener("click", () => cockpit.classList.add("open"));
document.getElementById("btnCloseCockpit").addEventListener("click", () => cockpit.classList.remove("open"));

// Switch back to built-in scenarios
document.getElementById("btnSim").addEventListener("click", () => {
  stopMedia();
  inputMode = "sim";
  simDistanceM = 80.0;
  processor.reset();
  document.getElementById("btnSim").classList.add("active-toggle");
  document.getElementById("btnCamera").classList.remove("active-toggle");
});

// Live Phone Rear Camera / USB-C NoIR Camera
async function startCamera(deviceId = null) {
  try {
    stopMedia();
    const constraints = {
      video: deviceId
        ? { deviceId: { exact: deviceId }, width: { ideal: 640 }, height: { ideal: 360 } }
        : { facingMode: { ideal: "environment" }, width: { ideal: 640 }, height: { ideal: 360 } },
      audio: false,
    };
    liveStream = await navigator.mediaDevices.getUserMedia(constraints);
    hiddenVideo.srcObject = liveStream;
    await hiddenVideo.play();
    inputMode = "camera";
    processor.reset();
    document.getElementById("btnCamera").classList.add("active-toggle");
    document.getElementById("btnSim").classList.remove("active-toggle");

    // Populate camera selector (allows selecting USB-C NoIR camera on Android!)
    const devices = await navigator.mediaDevices.enumerateDevices();
    const cams = devices.filter((d) => d.kind === "videoinput");
    if (cams.length > 1) {
      cameraSelect.innerHTML = cams
        .map((c, i) => `<option value="${c.deviceId}">${c.label || "Camera " + (i + 1)}</option>`)
        .join("");
      cameraSelect.style.display = "inline-block";
    }

    // Watch live GPS if available
    if ("geolocation" in navigator) {
      navigator.geolocation.watchPosition(
        (pos) => {
          gpsPos = { lat: pos.coords.latitude, lon: pos.coords.longitude };
          if (pos.coords.speed && pos.coords.speed > 1.0) {
            const kmh = Math.min(100, Math.round(pos.coords.speed * 3.6));
            speedSlider.value = kmh;
            speedLabel.textContent = `${kmh} km/h (GPS)`;
          }
        },
        () => {},
        { enableHighAccuracy: true }
      );
    }
  } catch (err) {
    alert("Camera unavailable or blocked by browser permissions. You can test with Built-In Scenarios or upload any .MP4 dashcam clip!");
  }
}

document.getElementById("btnCamera").addEventListener("click", () => startCamera());
cameraSelect.addEventListener("change", () => startCamera(cameraSelect.value));

// Upload custom .MP4 dashcam video
document.getElementById("videoUpload").addEventListener("change", async (e) => {
  const file = e.target.files?.[0];
  if (!file) return;
  stopMedia();
  hiddenVideo.srcObject = null;
  hiddenVideo.src = URL.createObjectURL(file);
  await hiddenVideo.play();
  inputMode = "video";
  processor.reset();
  document.getElementById("btnSim").classList.remove("active-toggle");
  document.getElementById("btnCamera").classList.remove("active-toggle");
});

function stopMedia() {
  if (liveStream) {
    liveStream.getTracks().forEach((t) => t.stop());
    liveStream = null;
  }
  hiddenVideo.pause();
}

// Log current high-OHI / glare frame to Sanjaya backend
document.getElementById("btnLogSanjaya").addEventListener("click", async () => {
  if (!latestMetrics) return;
  const sc = scenarioSelect.options[scenarioSelect.selectedIndex].text;
  const payload = {
    name: `Live Log: ${sc.slice(0, 38)}`,
    lat: +(gpsPos.lat + (Math.random() - 0.5) * 0.04).toFixed(4),
    lon: +(gpsPos.lon + (Math.random() - 0.5) * 0.04).toFixed(4),
    speed_kmh: Number(speedSlider.value),
    d_vis_m: latestMetrics.physics.dVis,
    ohi: latestMetrics.physics.ohi,
    hazard: `${latestMetrics.physics.riskLevel} logged in ${tierSelect.value}`,
  };
  try {
    const res = await fetch("/api/sanjaya/log", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const out = await res.json();
    const btn = document.getElementById("btnLogSanjaya");
    btn.textContent = `Logged #${out.total_live_logs} → Sanjaya!`;
    setTimeout(() => (btn.textContent = "Log Glare Spot → Sanjaya"), 2200);
  } catch {}
});

function drawBox(ctx, box, color, labelText) {
  if (!box) return;
  ctx.strokeStyle = color;
  ctx.lineWidth = 2;
  ctx.strokeRect(box.x, box.y, box.w, box.h);
  ctx.fillStyle = color;
  ctx.font = "bold 9px monospace";
  const tw = ctx.measureText(labelText).width + 6;
  const ty = Math.max(11, box.y - 2);
  ctx.fillRect(box.x, ty - 10, tw, 11);
  ctx.fillStyle = "#05070c";
  ctx.fillText(labelText, box.x + 3, ty - 2);
}

function drawEnhancedToCanvas(ctx, luma, isNir) {
  const imgData = ctx.createImageData(W, H);
  const d = imgData.data;
  for (let i = 0, p = 0; i < luma.length; i++, p += 4) {
    // Contrast boost for visualization of recovered dark road corridor
    const v = Math.min(255, Math.round(luma[i] * 1.45));
    if (isNir) {
      d[p] = Math.round(v * 0.72);
      d[p + 1] = Math.min(255, Math.round(v * 1.05));
      d[p + 2] = Math.round(v * 0.85);
    } else {
      d[p] = v;
      d[p + 1] = v;
      d[p + 2] = Math.min(255, Math.round(v * 1.06));
    }
    d[p + 3] = 255;
  }
  ctx.putImageData(imgData, 0, 0);
}

// Main 15 FPS deterministic loop (leaves plenty of headroom on ₹6,000 budget phones)
function tick() {
  const scId = scenarioSelect.value;
  const meta = SCENARIO_META[scId] || SCENARIO_META.led_glare_backlit_cattle;
  const tier = tierSelect.value;
  const speedKmh = Number(speedSlider.value);
  const vehicleClass = vehicleSelect.value;

  if (inputMode === "sim") {
    const vMs = speedKmh / 3.6;
    simDistanceM -= vMs / 15.0;
    if (simDistanceM < 15.0) {
      simDistanceM = 80.0;
      processor.reset();
    }
    drawSimulatedRuralFrame(srcCtx, W, H, {
      scenario: scId,
      distanceM: simDistanceM,
      frameIdx,
      sensorTier: tier,
    });
  } else if (hiddenVideo.readyState >= 2) {
    srcCtx.drawImage(hiddenVideo, 0, 0, W, H);
  }
  frameIdx++;

  const rawFrame = srcCtx.getImageData(0, 0, W, H);
  const out = processor.processFrame(rawFrame.data, {
    sensorTier: tier,
    weather: inputMode === "sim" ? meta.weather : "dry",
    fps: 15,
  });

  const physics = evaluateSpeedPhysics({
    speedKmh,
    glareIndex: out.glareIndex,
    roadContrast: out.roadContrast,
    vehicleClass,
    weather: inputMode === "sim" ? meta.weather : "dry",
    sensorTier: tier,
    lightingRegime: inputMode === "sim" ? meta.regime : (out.glareIndex > 0.12 ? "night_glare" : "night_dark"),
    oncomingLamp: inputMode === "sim" ? meta.lamp : "white_led",
  });

  latestMetrics = { out, physics };

  // Render Left (Baseline)
  baseCtx.putImageData(rawFrame, 0, 0);
  if (out.baseline.detected) {
    drawBox(baseCtx, out.baseline.bbox, "#f59e0b", `RAW ~${out.baseline.distanceM}m`);
    document.getElementById("baseStatus").textContent = `Detected ~${out.baseline.distanceM}m`;
    document.getElementById("baseStatus").className = "pill warn";
  } else {
    document.getElementById("baseStatus").textContent =
      out.glareIndex > 0.3 ? "BLIND IN GLARE" : "No Detection";
    document.getElementById("baseStatus").className = "pill danger";
  }

  // Render Right (NIVIS enhanced + ego-lane corridor + foveated box + detection)
  drawEnhancedToCanvas(nivisCtx, out.enhancedLuma, tier === "tier2_nir_850nm");
  // Draw ego-lane trapezoid & foveated horizon box
  nivisCtx.strokeStyle = "rgba(56,189,248,0.45)";
  nivisCtx.lineWidth = 1;
  nivisCtx.beginPath();
  nivisCtx.moveTo(W * 0.46, H * 0.43);
  nivisCtx.lineTo(W * 0.59, H * 0.43);
  nivisCtx.lineTo(W * 0.89, H * 0.94);
  nivisCtx.lineTo(W * 0.34, H * 0.94);
  nivisCtx.closePath();
  nivisCtx.stroke();

  if (out.wiperRejected) {
    nivisCtx.fillStyle = "rgba(245,158,11,0.85)";
    nivisCtx.font = "bold 11px monospace";
    nivisCtx.fillText("WIPER SWEEP MASKED", 88, 22);
  }
  if (inputMode === "sim") {
    nivisCtx.fillStyle = "rgba(15,23,42,0.75)";
    nivisCtx.fillRect(6, 6, 108, 16);
    nivisCtx.fillStyle = "#e2e8f0";
    nivisCtx.font = "bold 10px monospace";
    nivisCtx.fillText(`TRUE DIST: ${simDistanceM.toFixed(0)}m`, 10, 17);
  }

  if (out.nivis.detected) {
    const ttcTxt = out.nivis.ttcSec ? ` TTC ${out.nivis.ttcSec}s` : "";
    drawBox(nivisCtx, out.nivis.bbox, "#10b981", `HAZARD ~${out.nivis.distanceM}m${ttcTxt}`);
    document.getElementById("nivisStatus").textContent = `LOCKED ~${out.nivis.distanceM}m`;
    document.getElementById("nivisStatus").className = "pill safe";
    document.getElementById("kpiObs").textContent = `HAZARD ~${out.nivis.distanceM}m`;
    document.getElementById("kpiObs").style.color = "#ef4444";
    document.getElementById("kpiTtc").textContent = out.nivis.ttcSec
      ? `Looming TTC: ${out.nivis.ttcSec}s`
      : `Mode: ${out.nivis.modeUsed}`;
    if (out.nivis.distanceM <= 48) {
      speakAlert(`Unlit obstacle ahead, ${Math.round(out.nivis.distanceM)} meters. Brake now!`);
    }
  } else {
    document.getElementById("nivisStatus").textContent = out.wiperRejected
      ? "Wiper Masked"
      : physics.visionStatus === "DEGRADED_BLACKOUT"
        ? "GLARE BLACKOUT → V_SAFE"
        : "Scanning Corridor";
    document.getElementById("nivisStatus").className =
      physics.visionStatus === "DEGRADED_BLACKOUT" ? "pill danger" : "pill safe";
    document.getElementById("kpiObs").textContent =
      physics.visionStatus === "DEGRADED_BLACKOUT" ? "DEGRADED" : "Clear";
    document.getElementById("kpiObs").style.color =
      physics.visionStatus === "DEGRADED_BLACKOUT" ? "#f59e0b" : "#34d399";
    document.getElementById("kpiTtc").textContent = `Mode: ${out.nivis.modeUsed}`;
  }

  // Update KPI Cards & Banner
  const banner = document.getElementById("advisoryBanner");
  banner.className = `advisory-banner ${physics.riskLevel}`;
  document.getElementById("advisoryText").textContent = physics.advisory;
  document.getElementById("visionModePill").textContent = `${out.nivis.modeUsed} • ${physics.visionStatus}`;

  document.getElementById("kpiOhi").textContent = `${physics.ohi.toFixed(2)}×`;
  document.getElementById("kpiOhi").style.color =
    physics.ohi > 1.25 ? "#ef4444" : physics.ohi > 1.0 ? "#f59e0b" : "#10b981";
  document.getElementById("kpiVsafe").textContent = `${physics.vSafeKmh} km/h`;
  document.getElementById("kpiDvis").textContent = `${physics.dVis} m`;
  document.getElementById("kpiGlareSub").textContent = `Glare: ${(out.glareIndex * 100).toFixed(0)}% • Lv ${physics.veilingLv} cd/m²`;
  document.getElementById("kpiDstop").textContent = `${physics.dStop} m`;
  document.getElementById("kpiGapSub").textContent = `Blind Gap: ${physics.blindGapM} m`;
  document.getElementById("kpiMs").textContent = `${out.processingMs} ms`;
  document.getElementById("perfPill").textContent = `Live: ${out.processingMs} ms/frame (~${Math.min(60, Math.round(1000 / Math.max(1, out.processingMs)))} FPS cap)`;

  if (physics.ohi > 1.35 && !out.nivis.detected) {
    speakAlert(`Visibility ${Math.round(physics.dVis)} meters. Slow down to ${physics.vSafeKmh}.`);
  }

  // Update Night Cockpit HUD
  document.getElementById("hudSpeed").textContent = `${speedKmh}`;
  document.getElementById("hudSafe").textContent = `SAFE LIMIT: ${physics.vSafeKmh} KM/H`;
  document.getElementById("hudAlert").textContent = out.nivis.detected
    ? `UNLIT OBSTACLE ~${out.nivis.distanceM}m AHEAD — BRAKE!`
    : physics.advisory;
  document.getElementById("hudDvis").textContent = `${physics.dVis} m`;
  document.getElementById("hudDstop").textContent = `${physics.dStop} m`;
  document.getElementById("hudOhi").textContent = `${physics.ohi.toFixed(2)}×`;
}

setInterval(tick, 67); // 15 FPS smooth on-device loop

// TAB 2: Sanjaya Map
async function initOrRefreshMap() {
  const res = await fetch("/api/corridors");
  const { corridors } = await res.json();

  if (!sanjayaMap && window.L) {
    sanjayaMap = L.map("sanjayaMap").setView([20.08, 85.55], 8);
    L.tileLayer("https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png", {
      attribution: "&copy; OpenStreetMap &copy; CARTO | NIVIS Sanjaya Layer",
      maxZoom: 18,
    }).addTo(sanjayaMap);
  }
  if (sanjayaMap) {
    setTimeout(() => sanjayaMap.invalidateSize(), 150);
    sanjayaMarkers.forEach((m) => sanjayaMap.removeLayer(m));
    sanjayaMarkers = [];
    corridors.forEach((c) => {
      const col = c.severity === "CRITICAL" ? "#ef4444" : c.severity === "HIGH" ? "#f59e0b" : "#38bdf8";
      const marker = L.circleMarker([c.lat, c.lon], {
        radius: 10,
        fillColor: col,
        color: "#fff",
        weight: 1.5,
        fillOpacity: 0.85,
      })
        .addTo(sanjayaMap)
        .bindPopup(
          `<strong>${c.name}</strong><br/>` +
            `<b>Peak OHI:</b> ${c.peak_ohi}× | <b>D_vis:</b> ${c.measured_d_vis_m}m @ ${c.avg_night_speed_kmh} km/h<br/>` +
            `<b>Hazard:</b> ${c.dominant_hazard}<br/>` +
            `<b>Fix:</b> ${c.recommended_fix} (₹${c.est_fix_cost_inr.toLocaleString("en-IN")})`
        );
      sanjayaMarkers.push(marker);
    });
  }

  const tbody = document.querySelector("#corridorTable tbody");
  tbody.innerHTML = corridors
    .map(
      (c) => `
      <tr>
        <td><strong>${c.name}</strong><br/><span style="color:var(--muted);font-size:11px;">${c.district}</span></td>
        <td>${c.road_type}</td>
        <td>${c.avg_night_speed_kmh} km/h / <strong>${c.measured_d_vis_m}m</strong></td>
        <td><span class="pill ${c.peak_ohi >= 2.0 ? "danger" : "warn"}">${c.peak_ohi}×</span></td>
        <td>${c.recommended_fix}</td>
        <td><strong>₹${c.est_fix_cost_inr.toLocaleString("en-IN")}</strong></td>
      </tr>`
    )
    .join("");
}

// TAB 3: Honest Benchmark Loader
async function loadBenchmarks() {
  const res = await fetch("/api/benchmark");
  const data = await res.json();
  document.getElementById("benchCpuPill").textContent =
    `Measured Python Engine: ${data.summary.avg_cpu_ms_per_frame} ms/frame (${data.summary.estimated_fps_cpu} FPS)`;

  const tbody = document.querySelector("#benchTable tbody");
  tbody.innerHTML = data.scenarios
    .map(
      (r) => `
      <tr>
        <td><strong>${r.label}</strong></td>
        <td>${r.baseline_first_detect_m} m</td>
        <td><strong>${r.tier1_first_detect_m} m</strong> <span style="color:#fbbf24;font-size:11px;">(${r.tier1_gain_m >= 0 ? "+" : ""}${r.tier1_gain_m}m)</span></td>
        <td><strong style="color:#34d399;">${r.tier2_nir_first_detect_m} m</strong> <span style="color:#34d399;font-size:11px;">(${r.tier2_gain_m >= 0 ? "+" : ""}${r.tier2_gain_m}m)</span></td>
        <td>${r.baseline_recall_pct}% / ${r.tier1_recall_pct}% / ${r.tier2_recall_pct}%</td>
        <td>${r.baseline_fp_frames} / ${r.tier1_fp_frames} / ${r.tier2_fp_frames}</td>
        <td>OHI <strong>${r.tier1_median_ohi}×</strong> → <strong>${r.tier1_safe_speed_kmh} km/h</strong></td>
      </tr>`
    )
    .join("");

  document.getElementById("honestLimitsList").innerHTML = data.summary.honest_limitations
    .map((x) => `<li>${x}</li>`)
    .join("");
}
