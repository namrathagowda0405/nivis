<div align="center">

# NIVIS: Night Infrared Visibility & IRC Speed

**Offline Mobile Visibility-Bounded Safe Speed (`OHI`), Clamped Village/Highway Advisory, and CoERS Sanjaya Rural Night-Audit Platform**

[![Track](https://img.shields.io/badge/Track%201-Safer%20Speeds%20on%20Rural%20Roads%20%26%20Highways-f59e0b?style=flat-square)](https://unstop.com/hackathons/road-safety-innovation-challenge-and-hackathon-2027-iit-madras-1849206)
[![Event](https://img.shields.io/badge/IIT%20Madras%20CoERS-PanIIT%20Odisha%20Summit%202027-10b981?style=flat-square)](#)
[![Tier 1](https://img.shields.io/badge/Tier--1%20PoC-INR%200%20Offline%20PWA%20(Working%20Today)-38bdf8?style=flat-square)](#)
[![Tier 2](https://img.shields.io/badge/Tier--2%20Roadmap-INR%201%2C500%20External%20850nm%20NIR%20Pod-6366f1?style=flat-square)](#)

*Built for the **Road Safety Innovation Challenge & Hackathon 2027** (CoERS & RBG Labs, IIT Madras | PanIIT Odisha Summit 2027)*

</div>

---

## 1. Theme and Problem

* **Theme:** **Safer Speeds on Rural Roads and Highways**
* **Road Users & Place:** Night-time vehicle occupants (passenger cars, overnight sleeper buses, heavy trucks, two-wheelers) and unlit vulnerable road users (pedestrians in dark clothing, stray cattle resting on warm asphalt, unlit agricultural tractor-trolleys) on **National Highways cutting through rural India (e.g., NH-16 Khurda-Balugaon-Rambha, Odisha)** and **untolled 2-lane rural State/District Highways (e.g., SH-13 Puri-Konark, Cuttack-Athagarh MDR)**.
* **The Exact Problem:** In India, **70.8% of road deaths occur in rural areas**, **~70% of crashes involve over-speeding**, and **National Highways carry 36.6% of fatalities** (MoRTH 2024; Odisha crash severity reached **50.7 deaths/100 accidents** in 2025). At night, blinding oncoming **6000K White LED high beams**, zero street lighting, and monsoon rain collapse real visibility to **20-45 meters** while vehicles continue at **75-90 km/h**, requiring **85-135 meters** to stop (*"overdriving your headlights"*). Fixed speed cameras cost INR 10-15 Lakh, fail in night glare/rain, and do not exist on untolled rural roads; OEM ADAS costs INR 2.5L+; and bare visible-light smartphone cameras physically hit a photon wall on matte-black clothing in pitch darkness.

---

## 2. Solution Overview

**NIVIS** separates **what runs today at zero hardware cost** from its **validated optical hardware roadmap**:

| Tier | Status & Cost | What It Does | Who Uses It |
| :--- | :---: | :--- | :--- |
| **Tier-1: Offline Mobile PWA** | **Working PoC Today** *(INR 0; existing phone + INR 150 clip)* | Computes live **Overdriving-Your-Headlights Index (`OHI = d_stop / D_vis`)** under glare, darkness & wet friction, clamped strictly by `V_advisory = min(V_vis, V_curve, V_posted)` (floored to nearest 5 km/h on HUD). Runs 100% in Airplane Mode with precached Web Audio WAV alerts, `UNASSESSABLE` fail-safe gating, asymmetric human glare recovery, OHI hysteresis, and an offline Odisha corridor map. | Rural commuters, highway cabs, overnight buses & patrol vehicles |
| **Tier-2: External-Emitter `850 nm` NIR Pod** | **Validated Optical Extension / Hardware Roadmap** *(+INR 1,500)* | Solves the physical visible-light photon wall: dyed black cotton reflects **45-80% at 850 nm** while 6000K White LEDs emit **<3% at 850 nm**. Uses an **exterior IP65 bumper/grille emitter** (IEC 62471 Class 1 capped, **35 to 55 m** realistic range) to eliminate interior windshield backscatter. Works via browser `getUserMedia` on desktop/Android 14+ Camera2-UVC devices; older Android Go phones use a lightweight native `libuvc` bridge. | Overnight State Transport buses (**OSRTC**), private sleeper buses, freight fleets |
| **Government Audit Layer (CoERS *Sanjaya*)** | **Working PoC Today** *(INR 0 / km; 2 KB Wi-Fi sync)* | Aggregates crowdsourced rural night-glare and high-OHI hotspots across **untolled rural highways** into a **CoERS *Sanjaya*-compatible GeoJSON** with prioritized low-cost road-fix prescriptions (median anti-glare screens, solar studs, retroreflective chevrons). | **NHAI**, **State PWD**, **Odisha Transport Dept**, **CoERS IIT Madras** |

---

## 3. How It Works (Architecture & Components)

```mermaid
flowchart LR
    A["Phone Rear Cam / USB-C Cam + GPS"] --> B["Fail-Safe UNASSESSABLE Gate\n(Occlusion, Blur, Stale/Poor GPS)"]
    B --> C["Wiper Mask + Horizon Pitch Lock\n+ 3-Frame Temporal Stack"]
    C --> D["Fast Veiling-Glare Subtraction\n+ 1D Local-Beam Normalization (480x270)"]
    C --> E["Asymmetric Glare Recovery (alpha=0.65, tau=2.5s)\n+ IRC:73/SP:84 Braking Physics\nV_adv = min(V_vis, V_curve, V_posted)"]
    D --> F["OHI Hysteresis (>1.15s / <0.95)\n+ Offline WAV Audio + Red Night HUD"]
    E --> F
    E --> G["2 KB Offline Queue -> Wi-Fi Sync\nCoERS Sanjaya GeoJSON + Offline SVG Map"]
```

### Tier-2 Optical Roadmap & External-Emitter Schematic
<p align="center">
  <img src="hardware/nir_pod_schematic.svg" alt="NIVIS Tier-2 850nm NIR Optical Roadmap Schematic" width="900"/>
</p>

### Repository Layout
```text
nivis/
├── app.py                              # Zero-dependency Python server (PWA host + REST APIs)
├── benchmark_failures.py               # Controlled Synthetic Physics Stress-Test CLI + Fail-Safe checks
├── evaluate_real_video.py              # Real Indian night dashcam/phone .MP4 & frame-dir evaluation CLI
├── requirements.txt                    # Minimal deps: numpy, scipy, pillow, matplotlib
├── scripts/generate_audio_cues.py      # Reproducibly generates 4 offline Airplane-Mode WAV alert cues
├── engine/
│   ├── speed_physics.py                # IRC:73/SP:84 braking, posted speed clamping, UNASSESSABLE, hysteresis
│   ├── vision_physics.py               # Vectorized 1D local-beam parity, blur/occlusion gate, asymmetric glare
│   ├── scene_simulator.py              # Controlled synthetic rural optical/spectral stress-test generator
│   └── sanjaya_audit.py                # Real Odisha NH-16 & untolled rural SH corridors + Sanjaya GeoJSON
├── static/                             # 100% Airplane-Mode Offline Mobile PWA (480x270 ROI)
│   ├── index.html / manifest.json / sw.js / icon.svg
│   ├── audio/                          # 4 precached offline WAV cues (caution, slow_50, slow_30, unassessable)
│   ├── css/styles.css                  # Responsive desktop + 390x844 mobile HUD styling
│   └── js/
│       ├── nivis_engine.js             # 480x270 on-device JS engine (1D local-beam parity, <12 ms CPU)
│       └── app_ui.js                   # Horizon Y-slider, Web Audio WAV player, offline SVG map fallback
├── hardware/
│   ├── NIR_850nm_Pod_Spec.md           # External IP65 emitter spec, IEC 62471 Class 1, Android UVC/libuvc note
│   └── nir_pod_schematic.svg
├── results/
│   ├── benchmark_report.json           # Deterministic synthetic stress-test output
│   └── benchmark_charts.png
├── sample_data/
│   └── nivis_odisha_sanjaya.geojson    # Pre-exported CoERS Sanjaya-compatible Odisha GeoJSON
└── submission_cards/                   # Unstop Card 01 (Idea), Card 03 (2-Min Script), Card 04 (9-Slide Deck)
```

---

## 4. Setup and Run

### Prerequisites
* **Python 3.10+** (tested on Python 3.13.7)
* Minimal scientific libraries (`numpy`, `scipy`, `pillow`, `matplotlib`): **zero GPU, zero PyTorch/CUDA, zero Docker required**.
* Optional for MP4 decoding in `evaluate_real_video.py`: `opencv-python` (`pip install opencv-python`) or `ffmpeg` on PATH (or pass a directory of extracted JPG/PNG frames with zero extra codecs).

### Run in 3 Commands
```bash
# 1. Install minimal dependencies
pip install -r requirements.txt

# 2. Run the Controlled Synthetic Physics Stress-Test & Fail-Safe Unit Verification
python benchmark_failures.py

# 3. Start the Offline Mobile PWA & Odisha Audit Server
python app.py
```

### Evaluating Real Indian Night Dashcam Footage (CLI)
```bash
# Evaluate any real night .mp4 clip (constant speed or per-frame CSV speed trace)
python evaluate_real_video.py --input sample_data/night_highway.mp4 --speed 72 --posted-limit 80
```
Outputs median & p95 latency (ms), `OHI`, `D_vis`, `V_advisory`, glare veil score, `UNASSESSABLE` frame count, `results/real_clip_report.json`, and side-by-side annotated proof PNGs in `results/real_clip_frames/`.

### Testing Live Camera on an Android Phone Without HTTPS Friction
* Connect your Android phone via USB (USB debugging enabled) and run:
  ```bash
  adb reverse tcp:8000 tcp:8000
  ```
* Open `http://localhost:8000` in Android Chrome. Because `localhost` is a secure context, `getUserMedia` camera + GPS work immediately without self-signed HTTPS certificates. Tap **Add to Home Screen** to install for full Airplane Mode operation.

---

## 5. Data, Components, and Open Attribution

### Datasets, Standards & Open-Source Credits
* **MoRTH *Road Accidents in India 2024* & *2025* Reports (Government of India):** Rural fatality share (70.8%), over-speeding crash share (~70%), National Highway fatality share (36.6%), national severity (36.3), and Odisha state severity (50.7 deaths/100 accidents; 6,483 deaths in 2025).
* **Indian Roads Congress (`IRC:73` & `IRC:SP:84`):** Dry/wet rural bituminous asphalt friction (`mu_dry=0.36`, `mu_wet=0.22`), perception-reaction times, horizontal curve speed limits, and stopping sight distance formulas.
* **Optical & Safety Standards:** Holladay-Stiles veiling luminance model; GaN+YAG:Ce 6000K White LED spectral cutoff (<3% at 850 nm); commercial dyed cotton 850 nm reflectance literature; **IEC 62471 Class 1** retinal safety standard for 850 nm optical sources.
* **GIS & Map Credits:** Real Odisha NH-16 & untolled rural SH coordinates (Khurda, Balugaon, Rambha, Puri-Konark SH-13, Cuttack-Athagarh MDR, Manguli) via OpenStreetMap / CARTO Dark tiles & Leaflet.js (BSD-2-Clause), with an inline SVG offline vector fallback.
* **Python Libraries:** NumPy (BSD), SciPy (BSD), Pillow (HPND), Matplotlib (PSF).

### Hardware Components List (Tier-2 Validated Optical Roadmap: INR 1,500)
*Tier-1 Working PoC requires **INR 0** hardware (existing budget Android phone + INR 150 windshield clip).*

| Component | Specification & Mounting | Est. Cost (INR) |
| :--- | :--- | :---: |
| USB-C UVC NoIR Camera Module | 720p/1080p OV2710 / IMX291 without IR-cut (clean wiper zone or exterior) | 600 |
| `850 nm` Narrow Bandpass Filter | 850 nm +/- 25 nm OD3 visible-blocking glass | 150 |
| External IP65 12V `850 nm` IR Emitter | IEC 62471 Class-1 capped emitter on **exterior front bumper/grille** (35-55 m realistic reach) | 650 |
| Anti-Reflection Shroud + Bracket | Matte-black lens hood / IP65 mount | 100 |
| **Total Tier-2 Add-On** | *Desktop/Android 14+ Camera2-UVC via browser; older Android Go via lightweight `libuvc` bridge* | **INR 1,500** |

---

## 6. Results & Honest Failure Analysis

### A. Controlled Synthetic Physics Stress-Test (Deterministic Edge-Case Verification)
Generated reproducibly by `python benchmark_failures.py` across 6 deterministic rural conditions (270 evaluated frames; **Python CPU median latency: 21.68 ms, p95: 82.27 ms**; **JS 480x270 on-device latency measured via Node v26: 3.84 ms median, 6.07 ms p95**):

<p align="center">
  <img src="results/benchmark_charts.png" alt="NIVIS Controlled Synthetic Physics Stress-Test Charts" width="900"/>
</p>

| Controlled Condition (Driven Speed / Posted Limit) | Raw RGB Baseline First Detect (Recall / FP) | NIVIS Tier-1 INR 0 Phone (Recall / FP) | NIVIS Tier-2 850 nm Roadmap (Recall / FP) | Tier-1 OHI -> Clamped `V_advisory` (HUD 5 km/h Floor) |
| :--- | :---: | :---: | :---: | :---: |
| **1. 6000K White LED Glare + Unlit Cattle** *(78 / 80 km/h, Car)* | 41.5 m *(11.1% / 0 FP)* | **82.0 m** *(100.0% / 0 FP)* | **82.0 m** *(100.0% / 0 FP)* | **1.97x -> 50.4 km/h (HUD 50)** |
| **2. Pitch-Black + Matte-Black Clothes** *(72 / 80 km/h, Photon Limit)* | **0.0 m** *(0.0% / 0 FP)* | **28.0 m** *(20.0% / 0 FP, Photon Wall)* | **82.0 m** *(100.0% / 0 FP)* | **1.67x -> 51.7 km/h (HUD 50)** |
| **3. Pitch-Black + Parked Unlit Tractor** *(75 / 80 km/h, Heavy Bus)* | **0.0 m** *(0.0% / 0 FP)* | **28.0 m** *(20.0% / 0 FP)* | **82.0 m** *(100.0% / 0 FP)* | **2.01x -> 47.9 km/h (HUD 45)** |
| **4. Heavy Monsoon Rain + Wipers + Wet Glare** *(70 / 80 km/h, Rain)* | 82.0 m *(81.0% / **10 FP**)* | **73.0 m** *(85.7% / **0 FP**, 3/3 wipers)* | **80.5 m** *(97.6% / **0 FP**)* | **4.19x -> 28.4 km/h (HUD 25)** |
| **5. Older Halogen Truck (IR) + Bumps** *(76 / 80 km/h, Heavy Bus)* | 64.0 m *(2.2% / 0 FP)* | **80.5 m** *(97.8% / 0 FP)* | **82.0 m** *(100.0% / 0 FP)* | **2.12x -> 47.0 km/h (HUD 45)** |
| **6. Daytime Rural Village Entry** *(75 / **40 km/h Posted**)* | 47.5 m *(2.2% / 0 FP)* | **40.0 m** *(37.8% / 0 FP)* | **40.0 m** *(37.8% / 0 FP)* | **0.74x -> 40.0 km/h (HUD 40, CLAMPED; V_vis 90.6)** |

* **Fail-Safe & Dynamics Unit Checks (All Verified PASS):**
  * Occluded lens (`std=0.00 < 3.0`) -> `UNASSESSABLE: True`
  * Severe blur/defocus (`Laplacian var=0.14 < 6.0`) -> `UNASSESSABLE: True`
  * Stale GPS (`>3.0 s`) & poor GPS accuracy (`>25 m`) -> `UNASSESSABLE: True`
  * Asymmetric human glare recovery: fast attack `0.65` -> slow decay `0.436` after 1.0 s (holds warning during scotopic adaptation)
  * OHI hysteresis (`>1.15x` sustained >=1.0 s / clears `<0.95x`) & 8 s audio cooldown: `True`

### B. Real Night Footage Verification & Honest Failure Modes
We explicitly distinguish controlled synthetic stress-testing above from real Indian night highway video. To evaluate real `.mp4` dashcam/phone recordings reproducibly without fabricating results, the repo provides `evaluate_real_video.py` (verified end-to-end on frame sequences with latency p50/p95, `UNASSESSABLE` counting, and side-by-side proof PNG export) and live `.mp4` upload inside Tab 1.

Documented real-world night failure modes that NIVIS handles conservatively rather than hiding:
1. **Interior Dashboard Reflection on Windshields:** Light-colored items or dashboard trim reflect onto the windshield glass inside the road ROI, raising false-positive anomaly scores; mitigated by an anti-reflection lens shroud and the Tab 1 Horizon Y-offset slider.
2. **H.264 / Budget Phone Dark-Block Compression Noise:** Budget Android cameras compress near-black asphalt into 8x8 macroblocks that flicker at night; 3-frame temporal stacking reduces shot noise, while severe compression degradation triggers `UNASSESSABLE` or drops detection confidence so `OHI` Safe Speed Capping governs safety.
3. **Rain Droplets Clinging to Windshield Glass:** Standing water beads refract oncoming headlights into localized bright/dark halos between wiper passes; wet-friction `mu=0.22` lowers `V_advisory` conservatively (`~25-30 km/h`) while temporal persistence suppresses transient flickers.
4. **Phone Auto-Exposure Pumping:** Sudden oncoming high beams force smartphone auto-exposure to drop gain abruptly, temporarily crushing dark roadside shoulders; asymmetric glare decay (`tau = 2.5 s`) keeps warnings active throughout exposure and human dark-adaptation recovery.
5. **Optical & Material Limits:** Tier-1 bare phones cannot see matte-black clothing past ~28 m in zero light; Tier-2 850 nm NIR (35-55 m realistic low-cost range) reveals dyed cotton but **carbon-black targets (rubber tires, wet asphalt)** remain low-reflectance, and **older Halogen trucks** still emit ~46% relative IR.

---

## 7. Demo and Pitch Links

*Upload Demo Video, Pitch Deck PDF, and Idea Submission PDF to your shared Google Drive folder with public view access, then paste the live URLs here prior to creating the final Unstop PoC ZIP:*

* **Demo Video (<=2 min, Google Drive):** `https://drive.google.com/ (add public link before zipping)`
* **Pitch Deck (<=10 slides PDF, Google Drive):** `https://drive.google.com/ (add public link before zipping)`
* **Idea Submission PDF (Google Drive):** `https://drive.google.com/ (add public link before zipping)`

---

## 8. Team

| Member | Role & Contributions |
| :--- | :--- |
| **Shivansh Sahni** | Project Lead, System Architecture, IRC Braking & Visibility Physics (`speed_physics.py`), Vision Engine & Stress-Test Suite (`vision_physics.py`, `benchmark_failures.py`, `evaluate_real_video.py`), Offline Mobile PWA (`static/`), and Odisha CoERS *Sanjaya* Audit & Tier-2 Optical Spec (`sanjaya_audit.py`, `hardware/`). |
