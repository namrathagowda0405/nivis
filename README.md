<div align="center">

# NIVIS — Night Infrared Visibility & IRC Speed

**Offline Mobile Visibility-Bounded Safe Speed (`OHI`), Glare-Veil & `850 nm` NIR Shield, and Crowdsourced Rural Night-Audit Platform**

[![Track](https://img.shields.io/badge/Track%201-Safer%20Speeds%20on%20Rural%20Roads%20%26%20Highways-f59e0b?style=flat-square)](https://unstop.com/hackathons/road-safety-innovation-challenge-and-hackathon-2027-iit-madras-1849206)
[![Event](https://img.shields.io/badge/IIT%20Madras%20CoERS-PanIIT%20Odisha%20Summit%202027-10b981?style=flat-square)](#)
[![Runtime](https://img.shields.io/badge/Offline%20PWA-%E2%82%B90%20Bare%20Phone%20%7C%20%2B%E2%82%B91%2C500%20850nm%20NIR-38bdf8?style=flat-square)](#)
[![Python](https://img.shields.io/badge/Python-3.10%2B%20Zero--GPU-6366f1?style=flat-square)](#)

*Built for the **Road Safety Innovation Challenge & Hackathon 2027** — Centre of Excellence for Road Safety (CoERS) & RBG Labs, IIT Madras × PanIIT Odisha Summit 2027*

</div>

---

## 1. Theme and Problem

* **Theme:** **Safer Speeds on Rural Roads and Highways**
* **Road Users & Place:** Night-time vehicle occupants (passenger cars, overnight sleeper buses, heavy trucks, two-wheelers) and unlit vulnerable road users (pedestrians in dark clothing, stray cattle resting on warm asphalt, unlit agricultural tractor-trolleys) on **National Highways cutting through rural India (e.g., NH-16 Khurda–Balugaon–Rambha, Odisha)** and **untolled 2-lane rural State/District Highways (e.g., SH-13 Puri–Konark, Cuttack–Athagarh MDR)**.
* **The Exact Problem:** In India, **70.8% of road deaths occur in rural areas**, **~70% of crashes involve over-speeding**, and **National Highways carry 36.6% of fatalities** (MoRTH 2024; Odisha crash severity reached **50.7 deaths/100 accidents** in 2025). At night, blinding oncoming **6000K White LED high beams**, zero street lighting, and monsoon rain collapse real visibility to **20–45 meters** while vehicles continue at **75–90 km/h**—requiring **85–135 meters** to stop (*"overdriving your headlights"*). Fixed speed cameras cost ₹10–15 Lakh, go blind at night/rain, and do not exist on untolled rural roads; OEM ADAS costs ₹2.5L+; and bare visible-light smartphone cameras physically hit a photon wall on matte-black clothing in pitch darkness.

---

## 2. Solution Overview

**NIVIS** is a **two-tier, 100% offline rural night speed-safety platform** built around any existing **₹6,000 budget Android smartphone** clipped to a ₹150 windshield mount (zero car ECU wiring, zero GPU, zero mobile internet required while driving):

| Tier | Hardware Cost | What It Does | Who Uses It |
| :--- | :---: | :--- | :--- |
| **Tier-1: Bare-Phone Offline PWA** | **₹0** *(existing phone + ₹150 clip)* | Computes live **Overdriving-Your-Headlights Index (`OHI = d_stop / D_vis`)** under glare, darkness & wet monsoon friction; delivers spoken voice alerts on a **scotopic-safe pitch-black/red Night Cockpit HUD**; runs fast glare-veil subtraction, 3-frame stacking & wiper rejection; logs 2 KB offline glare blackspots. | Rural commuters, highway cabs, daytime/night patrols (immediate mass rollout) |
| **Tier-2: `850 nm` NIR Spectral-Split USB-C Pod** | **+₹1,500** *(plug-and-play USB-C OTG)* | Solves the physical visible-light photon wall: **(1) commercial black cotton reflects 45–80% at 850 nm NIR** (vs. ~3.5% visible), and **(2) 6000K White LED headlights emit <3% at 850 nm**—physically blocking >95% of oncoming White LED glare while lighting black-clad pedestrians/cattle invisibly up to 50–75 m. | Overnight State Transport buses (**OSRTC**), private sleeper buses, freight fleets, highway patrol jeeps |
| **Government Audit Layer (CoERS *Sanjaya*)** | **₹0 / km** *(2 KB Wi-Fi sync)* | Aggregates crowdsourced rural night-glare & high-OHI hotspots across **untolled rural highways** into a **CoERS *Sanjaya*-compatible GeoJSON** with prioritized low-cost road-fix prescriptions (median anti-glare screens, solar studs, retroreflective chevrons)—replacing ₹12L inspection vans. | **NHAI**, **State PWD**, **Odisha Transport Dept**, **CoERS IIT Madras** |

---

## 3. How It Works (Architecture & Components)

```mermaid
flowchart LR
    A["Phone Rear Cam / USB-C 850nm NoIR Cam + GPS"] --> B["Wiper Rejection + Horizon Pitch Lock\n(Cancels Pothole Bounce)"]
    B --> C["3-Frame Temporal Night-Sight Stack\n+ Fast Veiling-Glare Halo Subtraction"]
    C --> D["Ego-Lane Freespace & Backlit Eclipse\n+ Optical Looming TTC = w / (dw/dt)"]
    C --> E["IRC:73 / SP:84 Braking Physics\n+ Holladay-Stiles Visibility Engine\nOHI = d_stop / D_vis -> Live V_safe"]
    D --> F["Night-Vision Red/Black Cockpit HUD\n+ Spoken Voice Alerts (Offline)"]
    E --> F
    E --> G["2 KB Offline Telemetry Queue\n-> Wi-Fi Sync to CoERS Sanjaya GeoJSON"]
```

### Tier-2 Optical Physics & Plug-and-Play Schematic
<p align="center">
  <img src="hardware/nir_pod_schematic.svg" alt="NIVIS Tier-2 850nm NIR Spectral-Split Architecture" width="900"/>
</p>

### Repository Layout
```text
nivis/
├── app.py                              # Zero-dependency Python server (PWA host + REST APIs)
├── benchmark_failures.py               # Reproducible 6-condition honest stress-test CLI
├── requirements.txt                    # Minimal deps: numpy, scipy, pillow, matplotlib
├── engine/
│   ├── speed_physics.py                # IRC:73/SP:84 dry/wet braking, Holladay-Stiles D_vis, OHI & V_safe
│   ├── vision_physics.py               # Vectorized wiper mask, horizon lock, 3-frame stack, glare-veil subtraction
│   ├── scene_simulator.py              # Physics-calibrated 6-condition rural India optical/spectral generator
│   └── sanjaya_audit.py                # Real Odisha NH-16 & untolled rural SH corridors + Sanjaya GeoJSON exporter
├── static/                             # Installable 100% Offline Mobile PWA (zero GPU, <35 MB RAM)
│   ├── index.html                      # 4-tab live app: Split-Screen & Cockpit, Sanjaya Map, Benchmarks, Hardware
│   ├── manifest.json / sw.js / icon.svg
│   ├── css/styles.css
│   └── js/
│       ├── nivis_engine.js             # On-device JS TypedArray engine (<8 ms/frame on budget Android phones)
│       └── app_ui.js                   # Live phone/USB-C camera, .MP4 upload, voice alerts, Night HUD, Leaflet map
├── hardware/
│   ├── NIR_850nm_Pod_Spec.md           # Full ₹1,500 BOM, optical specs & IEC 62471 eye-safety notes
│   └── nir_pod_schematic.svg           # Spectral-split curve + USB-C / 12V wiring schematic
├── results/
│   ├── benchmark_report.json           # Machine-readable verified benchmark output
│   └── benchmark_charts.png            # Side-by-side detection distance & OHI V_safe charts
├── sample_data/
│   └── nivis_odisha_sanjaya.geojson    # Pre-exported CoERS Sanjaya-compatible Odisha GeoJSON
└── submission_cards/                   # Unstop Card 01 (Idea), Card 03 (2-Min Script), Card 04 (9-Slide Deck)
```

---

## 4. Setup and Run

### Prerequisites
* **Python 3.10+** (tested on Python 3.13.7)
* Minimal scientific libraries (`numpy`, `scipy`, `pillow`, `matplotlib`) — **zero GPU, zero PyTorch/CUDA, zero Docker required**.

### Run in 3 Commands
```bash
# 1. Install minimal dependencies
pip install -r requirements.txt

# 2. Run the reproducible 6-condition honest benchmark (regenerates results/ JSON & PNG charts)
python benchmark_failures.py

# 3. Start the Offline Mobile PWA & Odisha Audit Server
python app.py
```

### Opening the App
* **On Laptop / Desktop:** Open `http://localhost:8000`
  * Test all 6 built-in rural night/glare/rain conditions side-by-side (**Raw RGB Baseline** vs. **NIVIS**), toggle **Tier-1 vs. Tier-2**, upload **any real `.mp4` dashcam clip**, launch the **Night-Vision Cockpit HUD**, or download the **CoERS *Sanjaya* GeoJSON**.
* **On an Android Phone:**
  * Over USB (recommended for full `getUserMedia` camera + GPS access on Android Chrome): run `adb reverse tcp:8000 tcp:8000` and open `http://localhost:8000` on the phone, then tap **Add to Home Screen** to install offline.
  * Over local Wi-Fi (for scenarios, `.mp4` upload, HUD & map): open `http://<your-pc-local-ip>:8000`. *(Note: mobile browsers require `localhost` or HTTPS to unlock live camera permissions.)*

---

## 5. Data, Components, and Open Attribution

### Datasets, Standards & Open-Source Credits
* **MoRTH *Road Accidents in India 2024* & *2025* Reports (Government of India):** Rural fatality share (70.8%), over-speeding crash share (~70%), National Highway fatality share (36.6%), national severity (36.3), and Odisha state severity (50.7 deaths/100 accidents; 6,483 deaths in 2025).
* **Indian Roads Congress (`IRC:73` & `IRC:SP:84`):** Dry/wet rural bituminous asphalt friction ($\mu_{\text{dry}}=0.36$, $\mu_{\text{wet}}=0.22$), perception-reaction times, and stopping sight distance formulas.
* **Optical & Glare Physics References:** Holladay–Stiles disability glare veiling luminance model; GaN+YAG:Ce 6000K White LED spectral cutoff (~700 nm); commercial black textile 850 nm NIR reflectance literature.
* **GIS & Map Credits:** Real Odisha NH-16 & untolled rural SH coordinates (Khurda, Balugaon, Rambha, Puri–Konark SH-13, Cuttack–Athagarh MDR, Manguli) rendered via OpenStreetMap / CARTO Dark basemaps and Leaflet.js (BSD-2-Clause).
* **Python Libraries:** NumPy (BSD), SciPy (BSD), Pillow (HPND), Matplotlib (PSF).

### Hardware Components List (Optional Tier-2 `850 nm` Add-On — ₹1,500)
*Tier-1 requires **₹0** hardware (uses existing ₹6,000 rural Android phone + ₹150 windshield holder).*

| Component | Specification | Unit Cost (₹) |
| :--- | :--- | :---: |
| USB-C UVC NoIR Camera Module | 720p/1080p OV2710 / IMX291 without IR-cut filter (plug-and-play OTG) | ₹600 |
| `850 nm` Narrow Bandpass Filter | 850 nm ± 25 nm OD3 visible-blocking optical glass | ₹150 |
| 12V Focused `850 nm` IR Spotlight | 12W–15W 30° beam, 12V fused car accessory socket | ₹650 |
| Matte-Black Windshield Shroud + Clip | Anti-reflection lens hood | ₹100 |
| **Total Tier-2 Add-On** | *~160× cheaper than OEM ADAS; ~15× cheaper than thermal* | **₹1,500** |

---

## 6. Results & Honest Failure Analysis

All numbers and charts below are generated reproducibly by `python benchmark_failures.py` across 6 physics-calibrated rural Indian approach sweeps (82 m → 16 m at 15 FPS, 270 evaluated frames):

<p align="center">
  <img src="results/benchmark_charts.png" alt="NIVIS 6-Condition Honest Benchmark Charts" width="900"/>
</p>

| Hard Rural Condition (Speed / Vehicle / Weather) | Raw RGB Baseline First Detect (Recall / FP) | NIVIS Tier-1 ₹0 Phone (Recall / FP) | NIVIS Tier-2 850 nm NIR (Recall / FP) | Live OHI → Safe Speed `V_safe` (T1 / T2) |
| :--- | :---: | :---: | :---: | :---: |
| **1. 6000K White LED Glare + Unlit Cattle** *(78 km/h, Car, Dry)* | 41.5 m *(11.1% / 0 FP)* | **82.0 m** *(100.0% / 0 FP)* | **82.0 m** *(100.0% / 0 FP)* | **1.97× → 50.4 km/h** / **1.66× → 56.4 km/h** |
| **2. Pitch-Black + Matte-Black Clothes** *(72 km/h, Car, Dry — Photon Limit)* | **0.0 m** *(0.0% / 0 FP)* | **28.0 m** *(20.0% / 0 FP — Photon Limit)* | **82.0 m** *(100.0% / 0 FP)* | **1.67× → 51.7 km/h** / **1.46× → 56.4 km/h** |
| **3. Pitch-Black + Parked Unlit Tractor** *(75 km/h, Heavy Bus, Dry)* | **0.0 m** *(0.0% / 0 FP)* | **28.0 m** *(20.0% / 0 FP)* | **82.0 m** *(100.0% / 0 FP)* | **2.01× → 47.9 km/h** / **1.98× → 48.4 km/h** |
| **4. Heavy Monsoon Rain + Wipers + Wet Glare** *(70 km/h, Car, Rain)* | 82.0 m *(81.0% / **10 FP**)* | **73.0 m** *(85.7% / **0 FP**, 3/3 wipers)* | **80.5 m** *(97.6% / **0 FP**)* | **4.19× → 28.4 km/h** / **3.47× → 32.2 km/h** |
| **5. Older Halogen Truck (IR Glare) + Bumps** *(76 km/h, Heavy Bus, Dry)* | 64.0 m *(2.2% / 0 FP)* | **80.5 m** *(97.8% / 0 FP)* | **82.0 m** *(100.0% / 0 FP)* | **2.11× → 47.2 km/h** / **2.03× → 48.4 km/h** |
| **6. Daytime Rural Highway Village Entry** *(75 km/h, Car, Dry)* | 47.5 m *(2.2% / 0 FP)* | **40.0 m** *(37.8% / 0 FP)* | **40.0 m** *(37.8% / 0 FP)* | **0.74× → 90.6 km/h** *(Safe)* |

### Where NIVIS Fails (Stated Honestly)
1. **Visible-Light Photon Wall on Matte-Black Clothes (Tier-1 Bare Phone):** Condition 2 honestly shows Tier-1 detecting matte-black clothing at only **28.0 m (20.0% recall)**—insufficient to stop from 72 km/h. This is *why* Tier-1 enforces `V_safe = 51.7 km/h` and *why* Tier-2 (`850 nm` NIR) is designed.
2. **Older Tungsten Halogen Trucks (Tier-2 Residual Glare):** Unlike modern 6000K White LEDs (<3% at 850 nm), older Indian halogen headlights emit ~46% relative IR—narrowing Tier-2's `V_safe` advantage in Condition 5 (`48.4` vs. `47.2 km/h`).
3. **Heavy Monsoon Rain & Dense Fog:** Water droplets scatter both visible and 850 nm wavelengths; wet-asphalt friction ($\mu=0.22$) automatically forces **`OHI = 4.19× → V_safe = 28.4 km/h`** as the hard safety fallback.
4. **Field Validation Scope:** Benchmark numbers above come from our reproducible physics-calibrated rural scene simulator; multi-phone real-highway validation on NH-16 with assembled ₹1,500 NIR pods is scheduled as Phase-1 pilot (and the live PWA already accepts real phone cameras and uploaded `.mp4` dashcam videos).

---

## 7. Demo and Pitch Links

> **Pre-Submission Note:** Update these public Google Drive links (*Anyone with the link → Viewer*) before creating the final Unstop PoC `.zip`, and verify each link in an Incognito browser window.

* **Demo Video (≤2 min, Google Drive):** `[PASTE PUBLIC GOOGLE DRIVE DEMO VIDEO LINK HERE]`
* **Pitch Deck (≤10 slides PDF, Google Drive):** `[PASTE PUBLIC GOOGLE DRIVE PITCH DECK LINK HERE]`
* **Idea Submission PDF (Google Drive):** `[PASTE PUBLIC GOOGLE DRIVE IDEA SUBMISSION LINK HERE]`

---

## 8. Team

| Member | Role & Contributions |
| :--- | :--- |
| **Shivansh Sahni** | Project Lead, System Architecture, IRC Braking & Visibility Physics (`speed_physics.py`) |
| `[Team Member 2]` | Computer Vision, Glare-Veil Subtraction, Temporal Stacking & Benchmarks (`vision_physics.py`, `benchmark_failures.py`) |
| `[Team Member 3]` | Offline Mobile PWA, Night-Vision Cockpit HUD & Voice Alerts (`static/`) |
| `[Team Member 4]` | Odisha NH-16 CoERS *Sanjaya* GIS Audit Layer & Tier-2 `850 nm` Hardware Spec (`sanjaya_audit.py`, `hardware/`) |
